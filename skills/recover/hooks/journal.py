#!/usr/bin/env python3
"""The dispatch journal: what subagents and workflow runs a session started, and which of them
finished, so /recover can pick up what a VS Code restart killed.

Hook mode (no arguments, hook JSON on stdin), one line appended per event to
.epf3/dispatch/<session-id>.jsonl in the main checkout:

  SessionStart                process   the session's Claude process, when a journal exists
  SubagentStart               start     agent ID and type, and the process running it
  PostToolUse Agent           detail    description, the pipeline ledger the prompt names and the
                                        parent (the agent that dispatched it, none from the main
                                        thread); then checks the start line landed, and says so if not
  PreToolUse SubagentHandback report    the agent's hand-back message
  SubagentStop                stop      the agent ended its turn: finished, or waiting on
                                        background work it started since its last report
  PostToolUse Workflow        workflow  run ID and task ID
  (written by the implementer write guard, not by a hook here)
                              binding   an implementer's dispatch ledger, found in its transcript
  PostToolUse Bash            shell     task ID of a main-thread background shell
                              background  task ID of a subagent's background shell: the agent's
                                        stops count as waits until its next report
  PreToolUse Agent            (none)    refuses the dispatch while the session is paused
  UserPromptSubmit            (none)    tells the user, one line per agent, of a report an old process
                                        finished that /recover has not delivered; never the report

Command mode, called by the pause and recover skills:

  journal.py status [--json]          the current session and every other one with unfinished work
  journal.py pause                    paused line; prints what to stop (agents, workflows, shells)
  journal.py stopped <key>...         stopped-by-pause lines (key: an agent ID, a wf_ run ID or a shell task ID)
  journal.py delivered <agent>...     marks an old process's report as handed to the session
  journal.py handled <key> <why>      handled line (key: an agent ID or a wf_ run ID)
  journal.py drop                     handled line for everything unfinished in this session, and
                                      Status: stopped on a one-shot or epic run ledger reading
                                      running when no other live session works in the repo
  journal.py kill                     kills this session's orphan processes (ID and start time checked)
  journal.py recovered                recovered line

Nothing here reads a transcript. A hook never blocks a dispatch except the paused refusal, and
every failure exits 0. Installed by setup-skills.
"""
import functools
import importlib.util
import json
import os
import re
import signal
import subprocess
import sys
import time
from typing import NamedTuple

RETENTION_DAYS = 30
REPORT_CAP = 20000


def load_paths():
    """paths.py, the one definition of the working folders, in the setup-skills hooks."""
    sys.dont_write_bytecode = True  # the skills are linked: no __pycache__ in this checkout
    spec = importlib.util.spec_from_file_location(
        "paths", os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..",
                              "setup-skills", "hooks", "paths.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


PATHS = load_paths()
QUARANTINE = re.compile(r"\.cleanroom/([A-Za-z0-9_-]+)")
RUN_ID = re.compile(r"\bwf_[a-z0-9-]{6,}")
ORCHESTRATOR = "ticket-orchestrator"
COMMANDS = {
    "implement": "/implement {k}",
    "implement-tests": "/implement-tests {k}",
    "run-tests": "/run-tests {k}",
    "ship": "/ship {k}",
    "diagnose": f"/diagnose {PATHS.FOLDERS['diagnose']}/{{k}}.md",
    "experiment": f"the experiment skill on card {PATHS.FOLDERS['experiment']}/{{k}}",
    "cleanroom": "/clean-room {k}",
}
LEDGER_KINDS = {PATHS.FOLDERS[name]: name for name in COMMANDS if name != "cleanroom"}
LEDGER = re.compile(r"(?<![\w.])(" + "|".join(map(re.escape, LEDGER_KINDS)) + r")/([A-Za-z0-9_-]+)")


# ---------------------------------------------------------------- processes

class Stat(NamedTuple):
    ppid: int
    flags: int    # the kernel's process flags
    ticks: int    # CPU time used so far (user + system), in clock ticks
    start: int    # start time, in clock ticks since boot


def read_stat(pid, proc_root="/proc"):
    """The fields of /proc/<pid>/stat this code needs, the one parser of its layout, or None when
    the process is gone or the line cannot be parsed."""
    try:
        with open(f"{proc_root}/{pid}/stat") as f:
            rest = f.read().rsplit(")", 1)[1].split()
        return Stat(int(rest[1]), int(rest[6]), int(rest[11]) + int(rest[12]), int(rest[19]))
    except (OSError, IndexError, ValueError):
        return None


def proc_start(pid, proc_root="/proc"):
    """A process's start time as the kernel counts it, or None when it is gone. Under a
    process-table root other than /proc there is no ps fallback: the root is the whole machine."""
    stat = read_stat(pid, proc_root)
    if stat:
        return str(stat.start)
    if proc_root != "/proc":
        return None
    try:  # no /proc: ps gives a start time good enough to tell a reused ID apart
        out = subprocess.run(["ps", "-o", "lstart=", "-p", str(pid)], capture_output=True,
                             text=True, timeout=5).stdout.strip()
        return out or None
    except (OSError, subprocess.SubprocessError):
        return None


def parent(pid):
    stat = read_stat(pid)
    return stat.ppid if stat else None


def is_claude(pid, proc_root="/proc"):
    try:
        with open(f"{proc_root}/{pid}/cmdline", "rb") as f:
            argv = [a.decode(errors="replace") for a in f.read().split(b"\0") if a]
    except OSError:
        return False
    names = [os.path.basename(a) for a in argv[:2]]
    return "claude" in names or any("claude-code" in a and a.endswith("cli.js") for a in argv[:2])


def claude_process():
    """(pid, start) of the Claude process this program runs under, or (None, None)."""
    env = os.environ.get("CLAUDE_PID", "")
    if env.isdigit():
        start = proc_start(int(env))
        if start:
            return int(env), start
    pid = os.getpid()
    for _ in range(12):
        pid = parent(pid)
        if not pid or pid <= 1:
            break
        if is_claude(pid):
            return pid, proc_start(pid)
    return None, None


def alive(pid, start, proc_root="/proc"):
    return bool(pid) and start is not None and proc_start(pid, proc_root) == start


# ---------------------------------------------------------------- the journal

def journal_dir(start=None):
    """The journal folder in the main checkout, so a worktree's agents write to the same journal."""
    return PATHS.get_work_dir(start or os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd(), "dispatch")


def safe(session):
    return re.sub(r"[^A-Za-z0-9_-]", "", session or "")


def append(path, event):
    event = {"t": time.strftime("%Y-%m-%dT%H:%M:%S"), **event}
    os.makedirs(os.path.dirname(path), exist_ok=True)
    data = (json.dumps(event, ensure_ascii=True) + "\n").encode()
    fd = os.open(path, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o644)
    try:
        os.write(fd, data)  # one write per line: parallel hooks never interleave
    finally:
        os.close(fd)


def read(path):
    """(events, skipped): a line cut short by a killed process is skipped, not fatal."""
    events, skipped = [], 0
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            for line in f:
                if not line.strip():
                    continue
                try:
                    events.append(json.loads(line))
                except ValueError:
                    skipped += 1
    except OSError:
        pass
    return events, skipped


def prune(directory):
    cutoff = time.time() - RETENTION_DAYS * 86400
    try:
        names = os.listdir(directory)
    except OSError:
        return
    for name in names:
        path = os.path.join(directory, name)
        try:
            if name.endswith(".jsonl") and os.path.getmtime(path) < cutoff:
                os.remove(path)
        except OSError:
            pass


def ledger_of(prompt):
    """(ledger path, command to retype) for the first pipeline ledger the prompt names."""
    hits = [(m.start(), LEDGER_KINDS[m.group(1)], m.group(2), m.group(0))
            for m in LEDGER.finditer(prompt or "")]
    hits += [(m.start(), "cleanroom", m.group(1), m.group(0)) for m in QUARANTINE.finditer(prompt or "")]
    if not hits:
        return None, None
    _, kind, key, path = min(hits)
    return path, COMMANDS[kind].format(k=key)


def state(events, me=(None, None)):
    """Fold a session's events into its dispatches, workflow runs and pause state."""
    agents, runs, shells = {}, {}, {}
    paused = False
    proc = (None, None)
    marker = None  # index of the first line the current process wrote: where it took over
    for i, e in enumerate(events):
        ev, key = e.get("ev"), e.get("agent")
        if e.get("pid"):
            proc = (e.get("pid"), e.get("pstart"))
            if marker is None and me[0] and proc == tuple(me) and ev != "stop":
                marker = i
        if ev == "start" and key:
            a = agents.setdefault(key, {"agent": key, "description": None, "ledger": None,
                                        "cmd": None, "report": None})
            a.update(type=e.get("type"), pid=e.get("pid"), pstart=e.get("pstart"),
                     open=True, paused=False, handled=None, stopped_at=None, stopped_by=None,
                     delivered=False, waiting=False)
        elif key in agents:
            a = agents[key]
            if ev == "detail":
                a.update(description=e.get("description"), ledger=e.get("ledger"), cmd=e.get("cmd"),
                         parent=e.get("parent"))
            elif ev == "background":
                a["pending"] = True
            elif ev == "report":
                a.update(report=e.get("text"), pending=False)
            elif ev == "stop" and a.get("pending") and a.get("type") != "fork":
                # SubagentStop fires at every turn end; the shell's completion starts it again.
                # A fork has no hand-back tool, so nothing would ever clear its pending: its stop finishes it.
                a["waiting"] = True
            elif ev == "stop":
                a.update(open=False, stopped_at=i, stopped_by=(e.get("pid"), e.get("pstart")))
                a["report"] = a["report"] or e.get("text")
            elif ev == "delivered":
                a["delivered"] = True
            elif ev == "stopped-by-pause":
                a["paused"] = True
            elif ev == "handled":
                a.update(open=False, handled=e.get("why"))
        elif ev == "detail" and key:  # detail before start: keep it for the start to pick up
            agents[key] = {"agent": key, "type": None, "pid": None, "pstart": None, "open": False,
                           "paused": False, "handled": None, "description": e.get("description"),
                           "ledger": e.get("ledger"), "cmd": e.get("cmd"), "report": None,
                           "parent": e.get("parent")}
        if ev == "workflow" and e.get("run"):
            runs[e["run"]] = {"run": e["run"], "task": e.get("task"), "pid": e.get("pid"),
                              "pstart": e.get("pstart"), "open": True, "paused": False}
        elif ev == "handled" and e.get("run") in runs:
            runs[e["run"]]["open"] = False
        elif ev == "stopped-by-pause" and e.get("run") in runs:
            runs[e["run"]]["paused"] = True
        elif ev == "paused":
            paused = True
        elif ev == "recovered":
            paused = False
        if ev == "shell" and e.get("task"):
            shells[e["task"]] = {"task": e["task"], "command": e.get("command"), "open": True}
        elif ev == "stopped-by-pause" and e.get("task") in shells:
            shells[e["task"]]["open"] = False
        elif ev == "handled" and e.get("task") in shells:
            shells[e["task"]]["open"] = False
    return agents, runs, paused, proc, marker, shells


def classify(item, me):
    """running (this process), paused (stopped by /pause), orphan (another live process) or dead."""
    here = item.get("pid") == me[0] and item.get("pstart") == me[1]
    if item.get("paused"):
        return "paused"  # stopped by /pause: not running anywhere, whatever its process does
    if here:
        return "running"
    return "orphan" if alive(item.get("pid"), item.get("pstart")) else "dead"


@functools.lru_cache(maxsize=None)
def pipeline_roles():
    """The pipeline roles, from guard-dispatch.py's PIPELINE, the one copy. Empty when it
    cannot be loaded: every cut-off agent is then offered as ad hoc, never lost."""
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "setup-skills",
                        "hooks", "guard-dispatch.py")
    try:
        sys.dont_write_bytecode = True  # the skills are linked: no __pycache__ in this checkout
        spec = importlib.util.spec_from_file_location("guard_dispatch", path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return frozenset(module.PIPELINE)
    except Exception:
        return frozenset()


def fold_trees(unfinished, agents):
    """(topmost, folded): an unfinished agent that is cut off (dead or paused) under a cut-off ticket
    orchestrator is folded into it, which is what gets re-dispatched. Children of any other cut-off
    ancestor stay listed (an ad hoc parent is continued with SendMessage), and a running agent stays
    listed, so pause still reaches every live one."""
    cut = {a["agent"] for a in unfinished if a["status"] in ("dead", "paused")}
    top, folded = [], []
    for a in unfinished:
        up, seen, is_under = agents.get(a.get("parent")), {a["agent"]}, False
        while up and up["agent"] not in seen and not is_under:
            seen.add(up["agent"])
            is_under = up["agent"] in cut and up.get("type") == ORCHESTRATOR
            up = agents.get(up.get("parent"))
        (folded if is_under and a["agent"] in cut else top).append(a)
    return top, folded


def summary(path, me):
    events, skipped = read(path)
    agents, runs, paused, proc, marker, shells = state(events, me)
    unfinished = []
    for a in agents.values():
        if a.get("open"):
            role = ("orchestrator" if a.get("type") == ORCHESTRATOR else
                    "pipeline" if a.get("type") in pipeline_roles() else "ad hoc")
            unfinished.append({**a, "role": role, "status": classify(a, me)})
    unfinished, folded = fold_trees(unfinished, agents)
    workflows = []
    for r in runs.values():
        if r["open"]:
            status = classify(r, me)
            if status != "running":
                workflows.append({**r, "status": status})
    # Reports an old process wrote after this process took over never reached any conversation.
    undelivered = [a for a in agents.values()
                   if not a.get("open") and a.get("report") and not a.get("delivered")
                   and marker is not None and (a.get("stopped_at") or -1) > marker
                   and a.get("stopped_by") != tuple(me)]
    last = events[-1]["t"] if events else None
    return {"session": os.path.basename(path)[:-len(".jsonl")], "last": last, "paused": paused,
            "folded": folded,
            "process_alive": alive(*proc), "process": proc[0], "skipped": skipped,
            "unfinished": unfinished, "workflows": workflows, "undelivered": undelivered,
            "open_shells": [x for x in shells.values() if x["open"]],
            "running_workflows": [r for r in runs.values() if r["open"] and classify(r, me) == "running"]}


def sessions(directory, me):
    prune(directory)
    out = []
    try:
        names = sorted(n for n in os.listdir(directory) if n.endswith(".jsonl"))
    except OSError:
        return out
    for name in names:
        out.append(summary(os.path.join(directory, name), me))
    return out


# ---------------------------------------------------------------- hook mode

def context(event, text):
    print(json.dumps({"hookSpecificOutput": {"hookEventName": event, "additionalContext": text}}))


def find_agent_id(response):
    if isinstance(response, dict):
        for k in ("agentId", "agent_id"):
            if isinstance(response.get(k), str):
                return response[k]
        for v in response.values():
            found = find_agent_id(v)
            if found:
                return found
    elif isinstance(response, list):
        for v in response:
            found = find_agent_id(v)
            if found:
                return found
    elif isinstance(response, str):
        m = re.search(r"agentId:\s*([A-Za-z0-9]+)", response)
        return m.group(1) if m else None
    return None


def find_task_id(response):
    if isinstance(response, dict):
        for k in ("taskId", "task_id"):
            if isinstance(response.get(k), str):
                return response[k]
    m = re.search(r"task[_ ]?[Ii][Dd]\W+([A-Za-z0-9_-]+)", json.dumps(response))
    return m.group(1) if m else None


def shell_task(response):
    """The task ID of a Bash call that ran in the background, or None."""
    if isinstance(response, dict):
        for k in ("backgroundTaskId", "background_task_id", "taskId", "task_id"):
            if isinstance(response.get(k), str) and response[k]:
                return response[k]
    if isinstance(response, dict):
        text = "\n".join(v for k, v in response.items()
                         if k in ("output", "stdout", "content", "text") and isinstance(v, str))
    else:
        text = response if isinstance(response, str) else ""
    m = re.search(r"^(?:Command )?running in background with ID:\s*([A-Za-z0-9_-]+)", text, re.M)
    return m.group(1) if m else None


def hook(data):
    event = data.get("hook_event_name")
    session = safe(data.get("session_id"))
    if not session:
        return
    path = os.path.join(journal_dir(data.get("cwd")), session + ".jsonl")
    tool = data.get("tool_name")
    if event == "SessionStart":
        if os.path.exists(path):
            pid, start = claude_process()
            append(path, {"ev": "process", "pid": pid, "pstart": start})
    elif event == "SubagentStart":
        if data.get("agent_type"):
            pid, start = claude_process()
            append(path, {"ev": "start", "agent": data.get("agent_id"), "type": data["agent_type"],
                          "pid": pid, "pstart": start})
    elif event == "SubagentStop":
        if data.get("agent_type"):
            text = data.get("last_assistant_message")
            pid, start = claude_process()
            append(path, {"ev": "stop", "agent": data.get("agent_id"), "pid": pid, "pstart": start,
                          **({"text": text[:REPORT_CAP]} if isinstance(text, str) and text else {})})
    elif event == "PreToolUse" and tool == "SubagentHandback":
        message = (data.get("tool_input") or {}).get("message")
        if data.get("agent_id") and isinstance(message, str):
            append(path, {"ev": "report", "agent": data["agent_id"], "text": message[:REPORT_CAP]})
    elif event == "UserPromptSubmit":
        # The user's turn is the only moment an old process's report can be pointed out: nothing
        # in this conversation starts on its own when an agent in another process finishes.
        unseen = summary(path, claude_process())["undelivered"]
        if unseen:
            print(json.dumps({"systemMessage": "\n".join(
                f"undelivered report from {a['agent']}, type /recover" for a in unseen)}))
    elif event == "PreToolUse" and tool in ("Agent", "Task"):
        if state(read(path)[0])[2]:
            print(json.dumps({"hookSpecificOutput": {
                "hookEventName": "PreToolUse", "permissionDecision": "deny",
                "permissionDecisionReason": "This session is paused (/pause): no new subagents until "
                                            "the user types /recover, which lifts the pause."}}))
    elif event == "PostToolUse" and tool in ("Agent", "Task"):
        agent = find_agent_id(data.get("tool_response"))
        if not agent:
            return
        tin = data.get("tool_input") or {}
        ledger, cmd = ledger_of(tin.get("prompt"))
        try:
            append(path, {"ev": "detail", "agent": agent, "description": tin.get("description"),
                          "ledger": ledger, "cmd": cmd, "parent": data.get("agent_id")})
            started = False
            for _ in range(10):  # the start event normally lands first; give it a moment
                started = any(e.get("ev") == "start" and e.get("agent") == agent
                              for e in read(path)[0])
                if started:
                    break
                time.sleep(0.1)
            error = None if started else "no start line was written for it"
        except OSError as exc:
            error = str(exc)
        if error:
            context("PostToolUse", f"Dispatch journal: agent {agent} is not in {PATHS.FOLDERS['dispatch']}/ "
                                   f"({error}). It runs, but /recover cannot pick it up after a "
                                   "VS Code restart. Tell the user.")
    elif event == "PostToolUse" and tool == "Bash":
        tool_input = data.get("tool_input") or {}
        task = shell_task(data.get("tool_response")) if tool_input.get("run_in_background") is True else None
        if task and data.get("agent_id"):
            append(path, {"ev": "background", "agent": data["agent_id"], "task": task})
        elif task:  # a main-thread shell, for /pause to stop; a subagent's shells die with it
            command = tool_input.get("command")
            pid, start = claude_process()
            append(path, {"ev": "shell", "task": task, "pid": pid, "pstart": start,
                          "command": command[:200] if isinstance(command, str) else None})
    elif event == "PostToolUse" and tool == "Workflow":
        text = json.dumps(data.get("tool_response"))
        pid, start = claude_process()
        for run in dict.fromkeys(RUN_ID.findall(text)):
            append(path, {"ev": "workflow", "run": run, "task": find_task_id(data.get("tool_response")),
                          "pid": pid, "pstart": start})


# ---------------------------------------------------------------- command mode

def current(directory):
    session = safe(os.environ.get("CLAUDE_CODE_SESSION_ID"))
    if session:
        return session
    me = claude_process()
    for s in sessions(directory, me):
        if s["process"] == me[0] and me[0]:
            return s["session"]
    return None


def describe(a):
    label = f"{a.get('type') or 'agent'} {a['agent']}"
    return label + (f" ({a['description']})" if a.get("description") else "")


def command(argv):
    directory = journal_dir()
    me = claude_process()
    mine = current(directory)
    path = os.path.join(directory, f"{mine}.jsonl") if mine else None
    verb, rest = argv[0], argv[1:]
    stamp = {"pid": me[0], "pstart": me[1]}

    if verb == "status":
        all_ = sessions(directory, me)
        own = next((s for s in all_ if s["session"] == mine), None)
        others = [s for s in all_ if s["session"] != mine and (s["unfinished"] or s["workflows"])]
        if "--json" in rest:
            print(json.dumps({"session": mine, "process": me, "current": own, "others": others},
                             indent=2))
        else:
            print_status(mine, own, others)
        return 0
    if not path:
        print("No session ID: run this from inside a Claude Code session.", file=sys.stderr)
        return 1
    if verb == "pause":
        append(path, {"ev": "paused", **stamp})
        own = summary(path, me)
        stop = [a for a in own["unfinished"] if a["status"] == "running"]
        print(json.dumps({"stop_agents": [{"agent": a["agent"], "label": describe(a), "role": a["role"]}
                                          for a in stop],
                          "stop_workflows": [{"run": r["run"], "task": r["task"]}
                                             for r in own["running_workflows"]],
                          "stop_shells": [{"task": x["task"], "command": x["command"]}
                                          for x in own["open_shells"]]}, indent=2))
        return 0
    if verb == "stopped":
        for key in rest:
            known = {x["task"] for x in summary(path, me)["open_shells"]}
            field = "task" if key in known else "run" if key.startswith("wf_") else "agent"
            append(path, {"ev": "stopped-by-pause", field: key})
        return 0
    if verb == "delivered":
        for agent in rest:
            append(path, {"ev": "delivered", "agent": agent})
        return 0
    if verb == "handled":
        key, why = rest[0], " ".join(rest[1:]) or "handled"
        known = {x["task"] for x in summary(path, me)["open_shells"]}
        field = "task" if key in known else "run" if key.startswith("wf_") else "agent"
        append(path, {"ev": "handled", field: key, "why": why})
        return 0
    if verb == "drop":
        root = PATHS.find_main_checkout(os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd())
        old = get_old_folders("dispatch").get("dispatch")
        for target in [path] + ([os.path.join(root, old, f"{mine}.jsonl")] if old else []):
            own = summary(target, me)
            for a in own["unfinished"] + own["folded"]:
                if a["status"] != "running":
                    append(target, {"ev": "handled", "agent": a["agent"], "why": "dropped"})
            for r in own["workflows"]:
                append(target, {"ev": "handled", "run": r["run"], "why": "dropped"})
        for line in stop_runs(root, me):
            print(line)
        return 0
    if verb == "kill":
        killed = set()
        own = summary(path, me)
        for a in own["unfinished"] + own["workflows"]:
            pid, start = a.get("pid"), a.get("pstart")
            if a["status"] == "orphan" and pid not in killed and alive(pid, start) and pid != me[0]:
                try:
                    os.kill(pid, signal.SIGTERM)
                    killed.add(pid)
                except OSError as exc:
                    print(f"could not kill {pid}: {exc}")
        print("killed " + " ".join(map(str, sorted(killed))) if killed else "no orphan process")
        return 0
    if verb == "recovered":
        append(path, {"ev": "recovered", **stamp})
        return 0
    print(__doc__, file=sys.stderr)
    return 2


@functools.lru_cache(maxsize=None)
def run_guard():
    """one-shot's run_guard.py, the one copy of what binds a run to a session and of how a
    ledger's Status reads. None when it cannot be loaded."""
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "one-shot",
                        "hooks", "run_guard.py")
    try:
        sys.dont_write_bytecode = True  # the skills are linked: no __pycache__ in this checkout
        spec = importlib.util.spec_from_file_location("run_guard", path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module
    except Exception:
        return None


def run_command(session):
    """The command that restarts the epic run a dead ticket orchestrator belonged to. Its prompt
    carries only the ticket number, so the command is read from disk through run_guard: the
    one-shot run bound to this session (marker names it and its ledger reads running), else the
    one running epic ledger, else both forms. Both forms too when run_guard cannot be loaded."""
    both = "/implement epic <e> or /one-shot <slug>"
    guard = run_guard()
    if guard is None:
        return both
    root = PATHS.find_main_checkout(os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd())
    try:
        _, marker = guard.find_active_run({"session_id": session, "cwd": root})
    except Exception:
        marker = None  # no bound one-shot run; the epic lookup still runs
    if isinstance(marker, dict) and marker.get("slug"):
        return f"/one-shot {marker['slug']}"
    try:
        running = [name for kind, name, _ in list_running_runs(root) if kind == "epic"]
    except Exception:
        return both
    return f"/implement epic {running[0]}" if len(running) == 1 else both


def load_script(*parts):
    """A sibling skill's script as a module, loaded by path from the linked skills."""
    sys.dont_write_bytecode = True  # the skills are linked: no __pycache__ in this checkout
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", *parts)
    spec = importlib.util.spec_from_file_location("epf3_" + parts[-1][:-3].replace("-", "_"), path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def get_old_folders(*names):
    """{skill: its old top-level folder} from the migration's table. A run ledger or a journal a
    crash left there cannot be seen by any reader of the working root, and the migration refuses
    while one is there, so drop (and only drop) reaches them until the migration has moved them.
    {} when the table cannot be loaded."""
    try:
        migrate = load_script("sync-skills", "migrate.py")
        return {name: migrate.find_old_folder(name) for name in names}
    except Exception:
        return {}


def list_running_runs(root, folders=None):
    """(kind, name, path) of each one-shot run ledger and each epic run ledger that reads
    `Status: running`, in the main checkout `root`; `folders` maps "oneshot" and "implement" to
    their folders, the working folders by default."""
    guard, folders = run_guard(), folders or PATHS.FOLDERS
    found = []
    if guard is None:
        return found
    for kind, folder, prefix in (("one-shot", "oneshot", ""), ("epic", "implement", "epic-")):
        directory = os.path.join(root, folders[folder])
        for name in sorted(os.listdir(directory)) if os.path.isdir(directory) else []:
            stem = name[len(prefix):-len(".md")]
            if name.startswith(prefix) and name.endswith(".md") and \
                    guard.read_ledger_status(directory, name[:-len(".md")]) == "running":
                found.append((kind, stem, os.path.join(directory, name)))
    return found


def list_live_sessions(root, me, proc_root="/proc"):
    """The live Claude sessions, other than the process `me`, whose working directory is in the
    repo whose main checkout is `root`, by machine.py's get_sessions, the one definition of a live
    session. Raises OSError when the process table cannot be read."""
    machine = load_script("setup-skills", "hooks", "machine.py")
    return [s for s in machine.get_sessions(proc_root)
            if s.repo and os.path.realpath(s.repo) == os.path.realpath(root) and s.pid != me[0]]


def stop_runs(root, me):
    """Drop the run ledgers a crash left reading running: set each one's Status to stopped, and
    remove the one-shot marker that names it, unless another live session works in the repo (it
    may be that session's run). Returns report lines."""
    runs = list_running_runs(root) + list_running_runs(root, get_old_folders("oneshot", "implement"))
    if not runs:
        return []
    try:
        others = list_live_sessions(root, me)
    except OSError as exc:
        return [f"left run ledger {path}: live sessions could not be read ({exc})" for _, _, path in runs]
    if others:
        return [f"left run ledger {path}: session {others[0].pid} is live in this repo" for _, _, path in runs]
    guard, lines = run_guard(), []
    for kind, name, path in runs:
        with open(path, "rb") as f:
            rows = f.read().splitlines(keepends=True)
        first = next(i for i, row in enumerate(rows) if row.lower().startswith(b"status:"))
        rows[first] = b"Status: stopped" + rows[first][len(rows[first].rstrip(b"\r\n")):]
        with open(path, "wb") as f:
            f.write(b"".join(rows))
        marker = os.path.join(os.path.dirname(path), guard.MARKER)
        if kind == "one-shot" and (guard.read_json(marker) or {}).get("slug") == name:
            os.remove(marker)
        lines.append(f"stopped {kind} run {name} ({path})")
    return lines


def rerun_hint(session):
    return (f" -> run {run_command(session)} again; it re-dispatches this orchestrator, "
            "which resumes from the stage ledgers")


def print_status(mine, own, others):
    print(f"SESSION {mine or '(none)'}")
    if own:
        print(f"  paused: {'yes' if own['paused'] else 'no'}"
              + (f"; {own['skipped']} damaged journal line(s) skipped" if own["skipped"] else ""))
        for a in own["unfinished"]:
            line = f"  [{a['status']}] {a['role']}: {describe(a)}"
            if a["status"] == "orphan":  # still running there: a rerun or retype would race it
                line += f" {'waiting' if a.get('waiting') else 'running'} (old process {a['pid']})"
            elif a["role"] == "orchestrator":
                line += rerun_hint(mine)
            elif a["role"] == "pipeline":
                line += f" -> retype: {a['cmd']}" if a.get("cmd") else " -> rerun the step in the skill that sent it"
            print(line)
        for r in own["workflows"]:
            print(f"  [{r['status']}] workflow run {r['run']}")
        for a in own["undelivered"]:
            print(f"  [finished in an old process] {describe(a)}; report:")
            print("      " + a["report"].replace("\n", "\n      "))
        if not own["unfinished"] and not own["workflows"] and not own["undelivered"]:
            print("  nothing unfinished")
    else:
        print("  no journal for this session")
    for s in others:
        state_ = f"process {s['process']} alive" if s["process_alive"] else "process gone"
        print(f"OTHER SESSION {s['session']} (last active {s['last']}, {state_})")
        for a in s["unfinished"]:
            line = f"  {a['role']}: {describe(a)}"
            if a["role"] == "orchestrator" and not s["process_alive"]:
                line += rerun_hint(s["session"])
            elif a["role"] == "pipeline" and not s["process_alive"]:
                line += f" -> retype: {a['cmd']}" if a.get("cmd") else " -> rerun the step in the skill that sent it"
            print(line)
        for r in s["workflows"]:
            print(f"  workflow run {r['run']}")


def brief_lines(start):
    """For the session brief: one line per session with unfinished work, newest first."""
    directory = journal_dir(start)
    if not os.path.isdir(directory):
        return []
    me = claude_process()
    out = []
    for s in sorted(sessions(directory, me), key=lambda s: str(s["last"] or ""), reverse=True):
        n = len(s["unfinished"]) + len(s["workflows"])
        n -= sum(1 for a in s["unfinished"] if a["status"] == "running")
        if n <= 0:
            continue
        state_ = "its process is still alive" if s["process_alive"] else "its process is gone"
        out.append(f"  session {s['session']}: {n} unfinished, {state_} (last active {s['last']})")
    return out


def main():
    if len(sys.argv) > 1:
        try:
            return command(sys.argv[1:])
        except IndexError:
            print(__doc__, file=sys.stderr)
            return 2
        except OSError as exc:  # the skill reports it; /pause must not claim a block it lacks
            print(f"journal write failed: {exc}", file=sys.stderr)
            return 1
    try:
        hook(json.load(sys.stdin))
    except Exception:  # a hook never breaks the session; PostToolUse Agent reports a lost start
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
