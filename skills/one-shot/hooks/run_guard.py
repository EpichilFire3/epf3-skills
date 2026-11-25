#!/usr/bin/env python3
"""The one-shot run guard: while a /one-shot run is going, this session does not stop and does not
ask the user anything.

Wired from the one-shot skill's frontmatter, so Claude Code registers it only in a session where
the user typed /one-shot, and it stays registered for the rest of that session. Everything it does
is gated on the run marker, .epf3/oneshot/active.json in the main checkout, naming this session, and on
the run ledger .epf3/oneshot/<slug>.md reading `Status: running`. No marker, another session's marker,
or a ledger that says anything else: it prints nothing and the session behaves as it always does.

Hook mode (hook JSON on stdin):

  PreToolUse    AskUserQuestion is denied: the user is away, so the decision goes in the ledger.
                A short floor of credential and destructive actions is denied (FLOOR_PATHS,
                FLOOR_COMMANDS). Every other call is run past guard-git and guard-dispatch, and
                a subagent's call past the guards its own frontmatter wires (implementer,
                test-author); these only print a decision; a denial from either is passed on as this hook's
                answer, so their "no" never depends on how Claude Code ranks two hooks that
                disagree. Otherwise the call is approved, which skips the permission prompt. Deny
                and ask rules in settings still apply, and so do the actions no mode auto-approves.
                guard-quarantine writes its audit log when it acts, so it is asked through its
                write-free judge() instead of being run: a denial is passed on, and its marker
                commands get no decision from this hook, so its own hook records them once.
                While the session is paused, dispatches are left to the journal's refusal.
  Stop          While the ledger reads running, the stop is blocked and Claude gets the next
                instruction. It lets the session idle while background tasks are in flight
                (their results wake it) and while /pause is on. Claude Code's own cap ends the
                turn after 8 continuations in a row without a tool call, which is the stall stop.

Command mode, called by the one-shot skill:

  run_guard.py start <slug> [--take-over]   bind the run to this session (refuses another live one)
  run_guard.py end                          remove the marker: the session is ordinary again
  run_guard.py status                       the marker and the ledger's status

A hook failure prints nothing and exits 0: the session falls back to its normal permission flow
and is allowed to stop.
"""
import importlib.util
import json
import os
import re
import subprocess
import sys
import time

MARKER = "active.json"
HERE = os.path.dirname(os.path.abspath(__file__))
SKILLS = os.path.normpath(os.path.join(HERE, "..", ".."))
JOURNAL = os.path.join(SKILLS, "recover", "hooks", "journal.py")
PATHS = os.path.join(SKILLS, "setup-skills", "hooks", "paths.py")
QUARANTINE_GUARD = os.path.join(SKILLS, "clean-room", "hooks", "guard-quarantine.py")
QUARANTINE_TOOLS = {"Read", "Grep", "Glob", "Bash", "Edit", "Write", "NotebookEdit", "WebFetch",
                    "WebSearch"}
DISPATCH_TOOLS = {"Agent", "Task"}

# The guards that only print a decision, and the tools each is wired for (setup-skills/setup.py).
GUARDS = [
    ({"Bash"}, os.path.join(SKILLS, "ship", "hooks", "guard-git.py")),
    (DISPATCH_TOOLS, os.path.join(SKILLS, "setup-skills", "hooks", "guard-dispatch.py")),
]
# Guards an agent's own frontmatter wires for its calls (agents/implementer.md, test-author.md).
AGENT_GUARDS = {
    "implementer": [({"Edit", "Write", "NotebookEdit"},
                     os.path.join(SKILLS, "implement-tests", "hooks", "guard-implementer-tests.py"))],
    "test-author": [({"Read", "Grep", "Glob", "Edit", "Write", "NotebookEdit", "Bash"},
                     os.path.join(SKILLS, "implement-tests", "hooks", "guard-test-author.py"))],
}

HOME = os.path.expanduser("~")
# Files a run never writes, whatever the task: credentials, identity, Claude Code's own settings.
FLOOR_PATHS = [os.path.join(HOME, p) for p in (".ssh", ".gitconfig", ".config/gh", ".aws",
                                               ".claude/settings.json",
                                               ".claude/settings.local.json")]
# Shell commands a run never runs. A floor, not a sandbox: it catches the plain spellings. Force
# pushes are guard-git's, which runs on every Bash call above.
FLOOR_COMMANDS = [
    (re.compile(r"(^|[\s;&|(])git\s+config\s+(--global|--system)\b(?![^;&|]*\s--(get|list)\b)"),
     "changes the machine's git identity or config"),
    (re.compile(r"(^|[\s;&|(])gh\s+auth\s+(login|logout|refresh|setup-git|switch)\b"),
     "changes the GitHub login"),
    (re.compile(r"(^|[\s;&|(])gh\s+repo\s+(delete|archive|rename|edit)\b"),
     "changes or deletes a repository"),
    (re.compile(r"(^|[\s;&|(])gh\s+(secret|variable)\s+(set|delete)\b"),
     "changes repository secrets"),
    (re.compile(r"(^|[\s;&|(])rm\s+(-[a-zA-Z]*\s+)*(/|~|\$HOME|/mnt/[a-z])/?(\s|$|;|&|\|)"),
     "deletes a root, home or mounted drive"),
    (re.compile(r"(>|\btee\b|\bcp\b|\bmv\b|\brm\b|\bchmod\b)[^;&|]*(~|\$HOME|" + re.escape(HOME)
                + r")/(\.ssh|\.gitconfig|\.config/gh|\.aws)\b"),
     "writes credentials or identity files"),
]


class GuardUnanswered(Exception):
    """A guard could not give a verdict: the call gets no approval from this hook."""


def load_module(path, name):
    """A sibling hook script as a module; the skills are linked, so no __pycache__ is written."""
    sys.dont_write_bytecode = True
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise ImportError(path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


WORK_PATHS = load_module(PATHS, "paths")
RUN_FOLDER = WORK_PATHS.FOLDERS["oneshot"]  # relative to the main checkout, for messages


def find_run_dir(start=None):
    """The one-shot working folder in the main checkout, the same rule the dispatch journal uses."""
    return WORK_PATHS.get_work_dir(start or os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd(), "oneshot")


def read_json(path):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def write_json(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=1)
    os.replace(tmp, path)


def read_ledger_status(directory, slug):
    """The ledger's Status line, lower-cased first word, or None when there is no ledger."""
    try:
        with open(os.path.join(directory, slug + ".md"), encoding="utf-8", errors="replace") as f:
            for line in f.read(8000).splitlines():
                if line.lower().startswith("status:"):
                    words = line.split(":", 1)[1].split()
                    return words[0].lower() if words else ""
    except OSError:
        return None
    return ""


def find_active_run(data):
    """(directory, marker) when this session has a running one-shot run, else (None, None)."""
    session = data.get("session_id")
    directory = find_run_dir(data.get("cwd"))
    marker = read_json(os.path.join(directory, MARKER))
    if not session or not marker or marker.get("session") != session:
        return None, None
    if read_ledger_status(directory, marker.get("slug", "")) != "running":
        return None, None
    return directory, marker


def is_paused(data):
    """True or False from the dispatch journal; None when the journal cannot say."""
    try:
        journal = load_module(JOURNAL, "journal")
        session = journal.safe(data.get("session_id"))
        if not session:
            return None
        path = os.path.join(journal.journal_dir(data.get("cwd")), session + ".jsonl")
        return bool(journal.state(journal.read(path)[0])[2])
    except Exception:
        return None


def ask_quarantine(data):
    """guard-quarantine's Verdict for this call, written nowhere; None when it lets it through."""
    if not os.path.exists(QUARANTINE_GUARD):
        return None  # not installed: nothing guards those tools
    try:
        guard = load_module(QUARANTINE_GUARD, "guard_quarantine")
        return guard.judge(data) if os.path.isdir(guard.ROOT) else None
    except Exception as exc:
        raise GuardUnanswered(str(exc)) from exc


def decide(event, decision, reason):
    print(json.dumps({"hookSpecificOutput": {"hookEventName": event, "permissionDecision": decision,
                                             "permissionDecisionReason": reason}}))


def check_floor(tool, tin):
    if tool in ("Edit", "Write", "NotebookEdit"):
        path = os.path.realpath(os.path.expanduser(str(tin.get("file_path")
                                                       or tin.get("notebook_path") or "")))
        for p in FLOOR_PATHS:
            if path == p or path.startswith(p + os.sep):
                return f"writes {p}, which a one-shot run never touches"
    if tool == "Bash":
        command = str(tin.get("command") or "")
        for pattern, why in FLOOR_COMMANDS:
            if pattern.search(command):
                return f"{why}, which a one-shot run never does"
    return None


def find_guard_denial(raw, tool, agent):
    """The first denial reason a guard gives this call, or None. Raises GuardUnanswered."""
    for tools, path in GUARDS + AGENT_GUARDS.get(agent, []):
        if tool not in tools or not os.path.exists(path):
            continue
        try:
            out = subprocess.run([sys.executable, path], input=raw, capture_output=True, text=True,
                                 timeout=15).stdout
        except (OSError, subprocess.SubprocessError) as exc:
            raise GuardUnanswered(str(exc)) from exc
        for line in out.splitlines():
            try:
                parsed = json.loads(line)
            except ValueError:
                continue
            hso = (parsed.get("hookSpecificOutput") if isinstance(parsed, dict) else None) or {}
            if hso.get("permissionDecision") == "deny":
                return hso.get("permissionDecisionReason") or f"denied by {os.path.basename(path)}"
    return None


def pre_tool_use(data, raw):
    directory, marker = find_active_run(data)
    if not directory or not marker:
        return
    slug = marker.get("slug")
    tool = data.get("tool_name") or ""
    tin = data.get("tool_input") or {}
    if tool == "AskUserQuestion":
        decide("PreToolUse", "deny",
               f"One-shot run {slug} is going and the user is away. Do not ask: take your "
               f"recommendation, record it under Decisions in {RUN_FOLDER}/{slug}.md with the options "
               "that lost, and carry on.")
        return
    why = check_floor(tool, tin)
    if why:
        decide("PreToolUse", "deny", f"One-shot run {slug}: this {why}. Record it in the ledger as "
                                     "blocked and carry on with what does not need it.")
        return
    if tool in DISPATCH_TOOLS and is_paused(data) is not False:
        return  # the journal's own hook refuses dispatches while paused
    try:
        verdict = ask_quarantine(data) if tool in QUARANTINE_TOOLS else None
        denial = find_guard_denial(raw, tool, (data.get("agent_type") or "").split(":")[-1])
    except GuardUnanswered:
        return  # no approval: the normal permission flow decides
    if verdict and verdict.kind == "marker":
        return  # the quarantine guard's own hook records the marker
    if verdict and verdict.kind == "deny":
        decide("PreToolUse", "deny", verdict.message)
        return
    if denial:
        decide("PreToolUse", "deny", denial)
        return
    decide("PreToolUse", "allow", f"one-shot run {slug}")


def stop(data):
    session = data.get("session_id")
    directory = find_run_dir(data.get("cwd"))
    path = os.path.join(directory, MARKER)
    marker = read_json(path)
    if not session or not marker or marker.get("session") != session:
        return
    slug = marker.get("slug", "")
    if read_ledger_status(directory, slug) != "running":
        os.remove(path)  # the run is over (or its ledger is gone): the session is ordinary again
        return
    if any(t.get("status") in (None, "running", "pending") for t in data.get("background_tasks") or []):
        return  # agents or shells are in flight; their results start the next turn
    if is_paused(data) is not False:
        return  # paused, or the journal cannot say: let the session stop
    print(json.dumps({"decision": "block", "reason": (
        f"One-shot run {slug} is not finished: {RUN_FOLDER}/{slug}.md reads Status: running. Re-read "
        "the ledger and the one-shot skill, then take the next step. Do not ask the user anything "
        "and do not summarise for them: they are away. Decide with your recommendation and log it. "
        "When every ticket is done or blocked, write the report into the ledger, set Status: done, "
        "and run the skill's end command.")}))


def hook():
    raw = sys.stdin.read()
    try:
        data = json.loads(raw)
    except ValueError:
        return
    event = data.get("hook_event_name")
    if event == "PreToolUse":
        pre_tool_use(data, raw)
    elif event == "Stop":
        stop(data)


def find_current_session():
    session = os.environ.get("CLAUDE_CODE_SESSION_ID")
    if session:
        return session
    try:
        journal = load_module(JOURNAL, "journal")
        return journal.current(journal.journal_dir())
    except Exception:
        return None


def command(argv):
    directory = find_run_dir()
    path = os.path.join(directory, MARKER)
    marker = read_json(path)
    verb = argv[0]
    if verb == "status":
        if not marker:
            print("no run marker")
            return 0
        print(f"marker: run {marker.get('slug')} bound to session {marker.get('session')}, "
              f"started {marker.get('started')}")
        print(f"ledger: {RUN_FOLDER}/{marker.get('slug')}.md, Status: "
              f"{read_ledger_status(directory, marker.get('slug', ''))}")
        return 0
    if verb == "end":
        try:
            os.remove(path)
            print("run marker removed: this session is ordinary again")
        except FileNotFoundError:
            print("no run marker")
        return 0
    if verb == "start":
        if len(argv) < 2 or not re.fullmatch(r"[a-z0-9][a-z0-9-]*", argv[1]):
            print("usage: run_guard.py start <slug> [--take-over]  (slug: lower-case, digits, -)",
                  file=sys.stderr)
            return 2
        slug = argv[1]
        session = find_current_session()
        if not session:
            print("cannot tell which session this is (no CLAUDE_CODE_SESSION_ID, no journal entry)",
                  file=sys.stderr)
            return 1
        if marker and marker.get("session") != session and "--take-over" not in argv:
            print(f"run {marker.get('slug')} is bound to session {marker.get('session')}. If that "
                  "session is gone, start again with --take-over.", file=sys.stderr)
            return 1
        if read_ledger_status(directory, slug) != "running":
            print(f"{RUN_FOLDER}/{slug}.md must exist and read Status: running first", file=sys.stderr)
            return 1
        write_json(path, {"session": session, "slug": slug,
                          "started": time.strftime("%Y-%m-%dT%H:%M:%S")})
        print(f"run {slug} bound to session {session}: no prompts and no stopping until its ledger "
              "leaves Status: running")
        return 0
    print(__doc__, file=sys.stderr)
    return 2


def main():
    if len(sys.argv) > 1:
        return command(sys.argv[1:])
    try:
        hook()
    except Exception:
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
