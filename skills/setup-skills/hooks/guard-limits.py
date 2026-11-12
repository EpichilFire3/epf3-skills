#!/usr/bin/env python3
"""PreToolUse guard on Agent, Task and Workflow: no new dispatch or workflow run once a usage
window is down to the budget its running agents need to wind down.

Stop budget, as the share of the window still left, with n the session's running subagents
(each running workflow run counts as one):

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

EPF3_LIMITS_FILE points the guard at a reading ({"t", "windows": {name: {used, resets_at}}})
instead of the cache, for tests. Installed by setup-skills.
"""
import json
import os
import shutil
import subprocess
import sys
import time
from datetime import datetime

TRIGGER = {"five_hour": 0.90, "seven_day": 0.98}   # past this, refreshes come fastest
NEAR = {"five_hour": 0.70, "seven_day": 0.95}      # past this, refreshes come sooner
EVERY_CALM, EVERY_NEAR, EVERY_ARMED = 7200, 1200, 120   # seconds a reading lasts
PROBE_TIMEOUT = 45
WINDOWS = {"five_hour": "5-hour", "seven_day": "weekly"}
GUARDED = {"Agent", "Task", "Workflow"}


def budget(window, n):
    return (2 + 0.5 * n) / 100 if window == "five_hour" else (0.5 + 0.1 * n) / 100


def state_dir():
    base = os.environ.get("XDG_STATE_HOME") or os.path.join(os.path.expanduser("~"), ".local", "state")
    return os.path.join(base, "epf3")


def attempt_file():
    """Touched by every refresh attempt, held while one runs; its error, if any, inside."""
    return os.path.join(state_dir(), "usage-refresh.json")


def cli_cache():
    test = os.environ.get("EPF3_LIMITS_FILE")
    path = test or os.path.join(os.environ.get("CLAUDE_CONFIG_DIR") or os.path.expanduser("~"),
                                ".claude.json")
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        if test:
            return data if isinstance(data, dict) else None
        cached = data.get("cachedUsageUtilization") or {}
        windows = {}
        for name in WINDOWS:
            w = (cached.get("utilization") or {}).get(name)
            if isinstance(w, dict) and w.get("utilization") is not None:
                reset = w.get("resets_at")
                windows[name] = {"used": float(w["utilization"]) / 100,
                                 "resets_at": datetime.fromisoformat(reset).timestamp() if reset else None}
        return {"t": cached["fetchedAtMs"] / 1000, "windows": windows} if windows else None
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return None


def used(windows, now):
    """{window: used fraction}, with a window past its reset time counted as empty."""
    out = {}
    for name, w in (windows or {}).items():
        try:
            u, reset = float(w.get("used", 0)), float(w.get("resets_at") or 0)
        except (AttributeError, TypeError, ValueError):
            continue
        out[name] = 0.0 if reset and reset <= now else u
    return out


def lifetime(reading, now):
    u = used((reading or {}).get("windows"), now)
    if any(u.get(k, 0) > v for k, v in TRIGGER.items()):
        return EVERY_ARMED
    if any(u.get(k, 0) > v for k, v in NEAR.items()):
        return EVERY_NEAR
    return EVERY_CALM


def maybe_refresh(reading, now):
    """Start one background refresh when the reading and the last attempt are both older than
    the reading's lifetime. Creating the attempt file is the claim, so sessions never race."""
    life = lifetime(reading, now)
    if reading and now - float(reading.get("t") or 0) < life:
        return
    path = attempt_file()
    try:
        if now - os.path.getmtime(path) < life:
            return  # tried recently, ok or not: no faster than the reading would be
        os.remove(path)
    except OSError:
        pass
    try:
        os.makedirs(state_dir(), exist_ok=True)
        os.close(os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o644))
        subprocess.Popen([sys.executable, os.path.abspath(__file__), "--probe"],
                         stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                         stderr=subprocess.DEVNULL, start_new_session=True)
    except OSError:
        pass  # another session claimed it first, or the refresh could not start


def probe():
    """Run `claude -p /usage` once; Claude Code refreshes its own cache. Records the outcome."""
    before = (cli_cache() or {}).get("t")
    error = None
    claude = shutil.which("claude")
    try:
        if not claude:
            raise RuntimeError("claude not on PATH")
        # A Claude Code session's variables make the child think it is nested inside it.
        env = {k: v for k, v in os.environ.items()
               if not k.startswith(("CLAUDECODE", "CLAUDE_CODE_", "CLAUDE_PID", "CLAUDE_PROJECT_DIR"))}
        env["EPF3_HOOKS"] = "off"
        os.makedirs(state_dir(), exist_ok=True)
        subprocess.run([claude, "-p", "/usage", "--no-session-persistence"], cwd=state_dir(), env=env,
                       stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                       timeout=PROBE_TIMEOUT, start_new_session=True)
        if (cli_cache() or {}).get("t") == before:
            error = "claude -p /usage ran but the usage cache did not change"
    except (OSError, RuntimeError, subprocess.SubprocessError) as exc:
        error = str(exc)
    try:
        with open(attempt_file(), "w", encoding="utf-8") as f:  # also refreshes its mtime
            json.dump({"t": time.time(), **({"error": error} if error else {})}, f)
    except OSError:
        pass
    return 0 if not error else 1


def running(data):
    """This session's running subagents and workflow runs, from the dispatch journal; 0 if unknown."""
    try:
        here = os.path.dirname(os.path.abspath(__file__))
        sys.path.insert(0, os.path.join(here, "..", "..", "recover", "hooks"))
        sys.dont_write_bytecode = True  # no __pycache__ in a repo's skills folder
        import journal  # pyright: ignore[reportMissingImports] - on sys.path only at run time
        session = journal.safe(data.get("session_id"))
        if not session:
            return 0
        path = os.path.join(journal.journal_dir(data.get("cwd")), session + ".jsonl")
        if not os.path.exists(path):
            return 0
        s = journal.summary(path, journal.claude_process())
        return (sum(1 for a in s["unfinished"] if a["status"] == "running")
                + len(s["running_workflows"]))
    except Exception:
        return 0


def hook(data):
    if data.get("hook_event_name") != "PreToolUse" or data.get("tool_name") not in GUARDED:
        return
    now = time.time()
    reading = cli_cache()
    maybe_refresh(reading, now)
    if not reading:
        return
    n = running(data)
    left = {name: 1 - u for name, u in used(reading.get("windows"), now).items()}
    over = {name: l for name, l in left.items()
            if name in WINDOWS and l <= budget(name, n) + 1e-9}  # 1 - 0.98 is 0.0200...02
    if not over:
        return
    name = min(over, key=lambda k: over[k] - budget(k, n))
    reset = (reading["windows"][name] or {}).get("resets_at")
    when = time.strftime("%a %H:%M", time.localtime(float(reset))) if reset else "an unknown time"
    agents = f"{n} subagent{'s' if n != 1 else ''} running"
    print(json.dumps({"hookSpecificOutput": {
        "hookEventName": "PreToolUse",
        "permissionDecision": "deny",
        "permissionDecisionReason":
            f"The {WINDOWS[name]} usage limit has {over[name]:.1%} left (resets {when}), within the "
            f"{budget(name, n):.1%} kept back to wind down with {agents}. No new subagents or "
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
