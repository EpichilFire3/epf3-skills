#!/usr/bin/env python3
"""Advisory PreToolUse hook on Bash: when a suite or build command that skips `epf3-slot` is about
to run on a busy or strained machine, adds one line of context with the busy line and the advice to
route the command through the wrapper. It never rewrites or denies the call, says nothing when the
machine is calm, and ignores a command that already starts with `epf3-slot`. Every failure exits 0
with no output, so the call runs unchanged. Installed by setup-skills.
"""
import json
import os
import re
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# A suite or build runner at the start of a command or of a part after ; & | ( or a newline.
SUITE = re.compile(
    r"(?:^|[;&|(\n])\s*(?:\w+=\S*\s+)*"
    r"(?:pytest|py\.test|python3?\s+-m\s+pytest|jest|vitest|mocha|tox|"
    r"(?:npm|yarn|pnpm)\s+(?:run\s+)?(?:test|build)|npx\s+(?:jest|vitest|mocha)|"
    r"go\s+(?:test|build)|cargo\s+(?:test|build)|make\s+(?:test|build)|"
    r"(?:\./)?gradlew?\s+(?:test|build)|mvn\s+(?:test|package|verify))\b")


def is_unwrapped_suite(command):
    return not command.lstrip().startswith("epf3-slot") and bool(SUITE.search(command))


def main():
    if os.environ.get("EPF3_HOOKS") == "off":
        return 0
    try:
        command = json.load(sys.stdin)["tool_input"]["command"]
        if not is_unwrapped_suite(command):
            return 0
        import machine
        me, _ = machine.load_journal().claude_process()
        busy = machine.read_busy_line(me)
        if busy:
            print(json.dumps({"hookSpecificOutput": {
                "hookEventName": "PreToolUse",
                "additionalContext": f"{busy}. Run this through the wrapper: "
                                     "epf3-slot -- <command>",
            }}))
    except Exception:  # an advisory that breaks stays silent
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
