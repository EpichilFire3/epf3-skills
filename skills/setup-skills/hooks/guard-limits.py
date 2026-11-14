#!/usr/bin/env python3
"""PreToolUse guard on Agent, Task and Workflow: no new dispatch or workflow run once a usage
window is down to the budget its running agents need to wind down.

Stop budget, as the share of the window still left, with n every live Claude session on this
machine plus the subagents they are running (the agents inside a workflow run each counted):

  5-hour window    2 + 0.5n %    (no ceiling)
  weekly window    0.5 + 0.1n %

Where the numbers come from. Claude Code fetches the account's usage (the numbers the /usage
panel shows) and caches them in ~/.claude.json as cachedUsageUtilization. A headless
`claude -p "/usage"` runs that same fetch: it is a local command, so no model request is sent,
and Claude Code handles the login itself. This guard reads the cache and, when it is too old,
runs that command in the background to refresh it. It never reads a credential.

When it refreshes. Never on a timer, only when a dispatch is attempted, and only as often as the
distance to the limit needs: every 2 hours while the 5-hour window is at or under 70% used and
the weekly at or under 95%; every 20 minutes above that; every 2 minutes past the trigger (5-hour
over 90%, weekly over 98%). A failed refresh is not retried sooner than that either, because the
usage endpoint answers fast polling with lasting 429s. The dispatch never waits; it is decided on
the reading already held. With no reading nothing is refused. A window whose reset time has
passed counts as empty, so the refusal lifts by itself. Every other tool call, and the
conversation, carry on.

  hook mode (hook JSON on stdin)   decide; start a refresh when the reading is old
  --probe                          run `claude -p /usage` once, record the attempt, exit

Installed by setup-skills.
"""
import contextlib
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import time
from datetime import datetime
from typing import NamedTuple, Optional

TRIGGER = {"five_hour": 0.90, "seven_day": 0.98}   # past this, refreshes come fastest
NEAR = {"five_hour": 0.70, "seven_day": 0.95}      # past this, refreshes come sooner
EVERY_CALM, EVERY_NEAR, EVERY_ARMED = 7200, 1200, 120   # seconds a reading lasts
PROBE_TIMEOUT = 45
CLAIM_STALE = 30        # seconds; a claim lives for one check and one spawn, milliseconds
WINDOWS = {"five_hour": "5-hour", "seven_day": "weekly"}
GUARDED = {"Agent", "Task", "Workflow"}


class Window(NamedTuple):
    used: float                 # fraction, 0 to 1
    resets_at: Optional[float]  # epoch seconds


class Reading(NamedTuple):
    t: float                    # when Claude Code fetched it, epoch seconds
    windows: dict[str, Window]  # keyed by the WINDOWS names


def get_budget(window, n):
    return (2 + 0.5 * n) / 100 if window == "five_hour" else (0.5 + 0.1 * n) / 100


def get_state_dir():
    base = os.environ.get("XDG_STATE_HOME") or os.path.join(os.path.expanduser("~"), ".local", "state")
    return os.path.join(base, "epf3")


def get_attempt_path():
    """Written by every refresh attempt: its mtime is the backoff, its error, if any, inside."""
    return os.path.join(get_state_dir(), "usage-refresh.json")


def load_module(path, name):
    """A sibling hook script as a module; the skills are linked, so no __pycache__ is written."""
    sys.dont_write_bytecode = True
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise ImportError(path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def get_config_path():
    """Claude Code's config file, by guard-dispatch.py's get_config_path, the one copy."""
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "guard-dispatch.py")
    return load_module(path, "guard_dispatch").get_config_path()


def read_usage():
    """Claude Code's cached /usage numbers as a Reading, or None when there are none."""
    try:
        with open(get_config_path(), encoding="utf-8") as f:
            cached = json.load(f).get("cachedUsageUtilization") or {}
        windows = {}
        for name in WINDOWS:
            w = (cached.get("utilization") or {}).get(name)
            if isinstance(w, dict) and w.get("utilization") is not None:
                reset = w.get("resets_at")
                windows[name] = Window(float(w["utilization"]) / 100,
                                       datetime.fromisoformat(reset).timestamp() if reset else None)
        return Reading(cached["fetchedAtMs"] / 1000, windows) if windows else None
    except (OSError, ImportError, ValueError, KeyError, TypeError, AttributeError):
        return None


def get_used(reading, now):
    """{window: used fraction}, with a window past its reset time counted as empty."""
    return {name: 0.0 if w.resets_at and w.resets_at <= now else w.used
            for name, w in reading.windows.items()}


def get_lifetime(reading, now):
    used = get_used(reading, now) if reading else {}
    if any(used.get(k, 0) > v for k, v in TRIGGER.items()):
        return EVERY_ARMED
    if any(used.get(k, 0) > v for k, v in NEAR.items()):
        return EVERY_NEAR
    return EVERY_CALM


def write_attempt(error=None):
    with open(get_attempt_path(), "w", encoding="utf-8") as f:
        json.dump({"t": time.time(), **({"error": error} if error else {})}, f)


@contextlib.contextmanager
def hold_claim(path):
    """Yield whether this hook holds the refresh claim: an flock where fcntl exists, and
    elsewhere (Windows) a file only one hook can create, removed when the claim ends. A claim
    file older than CLAIM_STALE was left by a hook that died holding it."""
    try:
        import fcntl
    except ImportError:
        fcntl = None
    if fcntl:
        with open(path + ".lock", "a") as lock:
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                yield False
                return
            yield True
        return
    claim = path + ".claim"
    if os.path.exists(claim) and time.time() - os.path.getmtime(claim) > CLAIM_STALE:
        with contextlib.suppress(FileNotFoundError):
            os.remove(claim)
    try:
        os.close(os.open(claim, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o644))
    except FileExistsError:
        yield False
        return
    try:
        yield True
    finally:
        os.remove(claim)


def maybe_refresh(reading, now):
    """Start one background refresh when the reading and the last attempt are both older than
    the reading's lifetime. The check and the claim happen under one claim, so two hooks firing
    together, in this session or another, start one refresh between them."""
    life = get_lifetime(reading, now)
    if reading and now - reading.t < life:
        return
    os.makedirs(get_state_dir(), exist_ok=True)
    path = get_attempt_path()
    with hold_claim(path) as held:
        if not held:
            return  # another hook holds the claim right now
        if os.path.exists(path) and now - os.path.getmtime(path) < life:
            return  # tried recently, ok or not: no faster than the reading would be
        write_attempt()
        try:
            subprocess.Popen([sys.executable, os.path.abspath(__file__), "--probe"],
                             stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                             stderr=subprocess.DEVNULL, start_new_session=True)
        except OSError as exc:
            write_attempt(f"could not start the refresh: {exc}")


def probe():
    """Run `claude -p /usage` once; Claude Code refreshes its own cache. Records the outcome."""
    before = read_usage()
    error = None
    claude = shutil.which("claude")
    try:
        if not claude:
            raise RuntimeError("claude not on PATH")
        # A Claude Code session's variables make the child think it is nested inside it.
        env = {k: v for k, v in os.environ.items()
               if not k.startswith(("CLAUDECODE", "CLAUDE_CODE_", "CLAUDE_PID", "CLAUDE_PROJECT_DIR"))}
        env["EPF3_HOOKS"] = "off"
        os.makedirs(get_state_dir(), exist_ok=True)
        subprocess.run([claude, "-p", "/usage", "--no-session-persistence"], cwd=get_state_dir(),
                       env=env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                       stderr=subprocess.DEVNULL, timeout=PROBE_TIMEOUT, start_new_session=True)
        after = read_usage()
        if not after or (before and after.t == before.t):
            error = "claude -p /usage ran but the usage cache did not change"
    except (OSError, RuntimeError, subprocess.SubprocessError) as exc:
        error = str(exc)
    write_attempt(error)
    return 0 if not error else 1


def load_journal():
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "recover",
                        "hooks", "journal.py")
    return load_module(path, "journal")


def read_argv(pid):
    try:
        with open(f"/proc/{pid}/cmdline", "rb") as f:
            return [a.decode(errors="replace") for a in f.read().split(b"\0") if a]
    except OSError:
        return []


def count_agents():
    """Every live Claude session on this machine plus the running subagents its repo's dispatch
    journal shows: the usage windows are the account's, so every agent draws on one budget.

    A session is a live Claude process, headless `claude -p` runs included, except the helpers
    that do no model work: an MCP server mode, and `claude -p /usage`, this guard's refresh. A
    subagent is an open, unpaused journal entry whose
    process is still alive; the agents inside a workflow run have their own start and stop lines,
    so they count one by one, while a run itself has no end line and is not counted. A session in
    a repo without the journal adds itself only. With no /proc to read, 1: this session."""
    try:
        journal = load_journal()
        repos, mains = set(), 0
        for pid in (int(p) for p in os.listdir("/proc") if p.isdigit()):
            argv = read_argv(pid)
            if (not journal.is_claude(pid) or "/usage" in argv
                    or any(a == "mcp" or a.endswith("-mcp") for a in argv[1:])):
                continue
            mains += 1
            try:
                repos.add(journal.repo_root(os.readlink(f"/proc/{pid}/cwd")))
            except OSError:
                pass  # its cwd is unreadable: the session still counts, its subagents cannot
        subagents = 0
        for repo in repos:
            directory = os.path.join(repo, journal.JOURNAL_DIR)
            names = os.listdir(directory) if os.path.isdir(directory) else []
            for name in (n for n in names if n.endswith(".jsonl")):
                agents = journal.state(journal.read(os.path.join(directory, name))[0])[0]
                subagents += sum(1 for a in agents.values()
                                 if a.get("open") and not a.get("paused")
                                 and journal.alive(a.get("pid"), a.get("pstart")))
        return max(mains, 1) + subagents
    except Exception:
        return 1


def hook(data):
    if data.get("hook_event_name") != "PreToolUse" or data.get("tool_name") not in GUARDED:
        return
    now = time.time()
    reading = read_usage()
    try:
        refuse_if_over(reading, now)
    finally:
        maybe_refresh(reading, now)  # after the decision: a refresh that fails never decides it


def refuse_if_over(reading, now):
    if not reading:
        return
    n = count_agents()
    left = {name: 1 - u for name, u in get_used(reading, now).items()}
    over = {name: l for name, l in left.items()
            if l <= get_budget(name, n) + 1e-9}  # 1 - 0.98 is 0.0200...02
    if not over:
        return
    name = min(over, key=lambda k: over[k] - get_budget(k, n))
    reset = reading.windows[name].resets_at
    when = time.strftime("%a %H:%M", time.localtime(reset)) if reset else "an unknown time"
    agents = f"{n} session{'s' if n != 1 else ''} and subagents running on this machine"
    print(json.dumps({"hookSpecificOutput": {
        "hookEventName": "PreToolUse",
        "permissionDecision": "deny",
        "permissionDecisionReason":
            f"The {WINDOWS[name]} usage limit has {over[name]:.1%} left (resets {when}), within the "
            f"{get_budget(name, n):.1%} kept back to wind down with {agents}. No new subagents or "
            "workflow runs until it resets; the conversation itself is not blocked. Let the "
            "running agents finish, finish the step in this thread, and tell the user.",
    }}))


def main():
    if os.environ.get("EPF3_HOOKS") == "off":
        return 0
    if sys.argv[1:] == ["--probe"]:
        return probe()
    try:
        hook(json.load(sys.stdin))
    except Exception:  # a guard that breaks never blocks a dispatch
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
