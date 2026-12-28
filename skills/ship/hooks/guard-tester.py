#!/usr/bin/env python3
"""PreToolUse guard for the ui-tester subagent: its shell runs the tester script's actions and nothing
else, and it reads only the screenshots. A tester that could read the source would stop being a user of
the app, and one that could run any command could act on text found in a page.

Run by setup-skills' guards.py for agent_type ui-tester. Reads the hook JSON on stdin; prints a deny decision or nothing.
"""
import importlib.util
import json
import os
import re
import shlex
import sys

TESTER = os.path.join(os.path.dirname(os.path.realpath(__file__)), "..", "tester.py")
# Plain words and single-quoted strings only: the shell expands and runs nothing inside either, so no
# chaining, redirect, substitution or variable gets through. A newline counts only inside quotes.
# Each character matches one way only, so a refused command cannot make the match backtrack for minutes.
COMMAND = re.compile(r"(?:[A-Za-z0-9_./:=@%+, \t-]|'[^']*')+\n?")


def get_actions():
    sys.dont_write_bytecode = True  # the skills are linked: no __pycache__ in this checkout
    spec = importlib.util.spec_from_file_location("tester", TESTER)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.ACTIONS


def is_allowed_command(command):
    if not COMMAND.fullmatch(command):
        return False
    words = shlex.split(command)
    return (len(words) > 2 and words[0] == "python3" and os.path.realpath(words[1]) == os.path.realpath(TESTER)
            and words[2] in get_actions())


def is_screenshot(path):
    folder, name = os.path.split(os.path.realpath(path))
    return folder.endswith(".testers") and name.endswith(".png")


def main():
    try:
        event = json.load(sys.stdin)
    except ValueError:
        return
    tool, ti = event.get("tool_name"), event.get("tool_input") or {}
    if tool == "Bash" and not is_allowed_command(ti.get("command") or ""):
        reason = ("A tester's shell runs only `python3 <tester script> <action> ...`, one command a call, with "
                  "any argument that holds a space or a symbol in single quotes. Actions: " + ", ".join(get_actions()) + ".")
    elif tool == "Read" and not is_screenshot(ti.get("file_path") or ""):
        reason = "A tester reads only its screenshots (.png in the .testers folder), never the source."
    else:
        return
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny", "permissionDecisionReason": reason}}))


if __name__ == "__main__":
    main()
