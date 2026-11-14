#!/usr/bin/env python3
"""Advisory edit counter: tells the main thread when it has made 8 file edits inline since its
last dispatch or the user's last message, so it hands the rest to an implementer. It never denies.

  UserPromptSubmit, PreToolUse Agent|Task|Workflow   reset this session's count to zero
  PostToolUse Edit|Write|NotebookEdit                count; on the 8th, add context for the model

Not counted: a call carrying an agent_type (the harness sets it inside a subagent and leaves it off
the main thread), and edits to the ledgers, the glossary, ADRs and memory, which are the main
thread's own bookkeeping. Reads are never counted. State is one file per session under the epf3
state directory. Every failure exits 0 with no output. Installed by setup-skills.
"""
import json
import os
import re
import sys

LIMIT = 8
LEDGERS = {".implement", ".implement-tests", ".run-tests", ".ship", ".diagnose", ".brainstorm",
           ".oneshot", ".dispatch", ".recon", ".spec"}
EDITS = {"Edit", "Write", "NotebookEdit"}
RESETS = {"Agent", "Task", "Workflow"}


def get_state_path(session):
    base = os.environ.get("XDG_STATE_HOME") or os.path.join(os.path.expanduser("~"), ".local", "state")
    return os.path.join(base, "epf3", f"edit-count-{re.sub(r'[^A-Za-z0-9_-]', '', session)}.json")


def is_bookkeeping(path):
    parts = path.replace("\\", "/").split("/")
    return (bool(LEDGERS & set(parts))
            or "docs" in parts and (parts[-1] == "CONTEXT.md" or "adr" in parts[:-1])
            or ".claude" in parts and "memory" in parts[:-1])


def read_count(path):
    try:
        with open(path, encoding="utf-8") as f:
            return int(json.load(f)["count"])
    except (OSError, ValueError, KeyError, TypeError):
        return 0


def write_count(path, count):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump({"count": count}, f)


def hook(data):
    event, tool = data.get("hook_event_name"), data.get("tool_name")
    path = get_state_path(data["session_id"])
    if event == "UserPromptSubmit" or (event == "PreToolUse" and tool in RESETS):
        if os.path.exists(path):
            write_count(path, 0)
        return
    if event != "PostToolUse" or tool not in EDITS or data.get("agent_type"):
        return
    given = data.get("tool_input") or {}
    if is_bookkeeping(given.get("file_path") or given.get("notebook_path") or ""):
        return
    count = read_count(path) + 1
    write_count(path, count)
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
