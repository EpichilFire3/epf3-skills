#!/usr/bin/env python3
"""Advisory edit counter: tells the main thread when it has made 8 file edits inline since its
last dispatch or the user's last message, so it hands the rest to an implementer. It never denies.

  UserPromptSubmit, PostToolUse Agent|Task|Workflow  reset this session's count to zero (after the
                                                     call ran, so a denied dispatch resets nothing)
  PostToolUse Edit|Write|NotebookEdit                count; on the 8th, add context for the model

Nothing happens for a call carrying an agent_type (the harness sets it inside a subagent and leaves
it off the main thread). Not counted: edits to the ledgers, the glossary, ADRs and memory, which are the main
thread's own bookkeeping. Reads are never counted. State is one file per session under the epf3
state directory, pruned after 30 days. Every failure exits 0 with no output. Installed by setup-skills.
"""
import glob
import importlib.util
import json
import os
import re
import sys
import time

LIMIT = 8
RETENTION_DAYS = 30
LEDGERS = {".implement", ".implement-tests", ".run-tests", ".ship", ".diagnose", ".brainstorm",
           ".oneshot", ".dispatch", ".recon", ".spec"}
EDITS = {"Edit", "Write", "NotebookEdit"}
RESETS = {"Agent", "Task", "Workflow"}


def get_state_dir():
    """The epf3 state directory, by guard-limits.py's get_state_dir, the one copy."""
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "guard-limits.py")
    sys.dont_write_bytecode = True
    spec = importlib.util.spec_from_file_location("guard_limits", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.get_state_dir()


def is_bookkeeping(path, cwd):
    """Under the repo root: a ledger, the glossary, an ADR. Under ~/.claude: memory."""
    path = os.path.abspath(os.path.join(cwd or "", path))
    home_claude = os.path.join(os.path.expanduser("~"), ".claude") + os.sep
    if path.startswith(home_claude):
        return "memory" in path[len(home_claude):].split(os.sep)[:-1]
    parts = os.path.relpath(path, cwd or "").replace("\\", "/").split("/")
    return (parts[0] in LEDGERS
            or parts[:1] == ["docs"] and (parts[1:] == ["CONTEXT.md"] or parts[1:2] == ["adr"]))


def prune(directory):
    cutoff = time.time() - RETENTION_DAYS * 86400
    for name in glob.glob(os.path.join(directory, "edit-count-*.json")):
        try:
            if os.path.getmtime(name) < cutoff:
                os.remove(name)
        except OSError:
            pass


def read_count(path):
    try:
        with open(path, encoding="utf-8") as f:
            return int(json.load(f)["count"])
    except (OSError, ValueError, KeyError, TypeError):
        return 0


def hook(data):
    event, tool = data.get("hook_event_name"), data.get("tool_name")
    session = re.sub(r"[^A-Za-z0-9_-]", "", data.get("session_id") or "")
    if not session or data.get("agent_type"):
        return
    state_dir = get_state_dir()
    path = os.path.join(state_dir, f"edit-count-{session}.json")
    if event == "UserPromptSubmit":
        prune(state_dir)
    if event == "UserPromptSubmit" or (event == "PostToolUse" and tool in RESETS):
        if os.path.exists(path):
            with open(path, "w", encoding="utf-8") as f:
                json.dump({"count": 0}, f)
        return
    if event != "PostToolUse" or tool not in EDITS:
        return
    given = data.get("tool_input") or {}
    if is_bookkeeping(given.get("file_path") or given.get("notebook_path") or "", data.get("cwd")):
        return
    count = read_count(path) + 1
    os.makedirs(state_dir, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump({"count": count}, f)
    if count == LIMIT:
        print(json.dumps({"hookSpecificOutput": {
            "hookEventName": "PostToolUse",
            "additionalContext":
                f"{count} edits inline since your last dispatch or the user's last message. The "
                "boundary says hand the rest of the edits to an implementer.",
        }}))


def main():
    if os.environ.get("EPF3_HOOKS") == "off":
        return 0
    try:
        hook(json.load(sys.stdin))
    except Exception:  # an advisory that breaks stays silent
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
