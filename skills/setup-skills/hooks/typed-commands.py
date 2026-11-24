#!/usr/bin/env python3
"""UserPromptSubmit hook: names the slash commands the user typed after the first line of a message.

Claude Code starts a command only when the message begins with it. A command typed on a later
line reaches the model as plain text, which the lanes header would have it answer with "type it
yourself". This hook finds each later line that starts with /<name> where <name> is a skill
installed under .claude/skills/, and adds context listing them in the order typed, as the user's
own commands to run. A line inside a fenced code block, a /<name> that is not an installed skill,
and a /<name> that is mid-sentence are not listed. Nothing is printed when no line qualifies.

Every failure exits 0 with no output. Installed by setup-skills.
"""
import json
import os
import re
import sys

COMMAND = re.compile(r"/([A-Za-z0-9_-]+)(?:\s.*)?$")
# A backtick fence's info string holds no backtick, so "```x```" opens nothing (CommonMark).
FENCE = re.compile(r"^ {0,3}(`{3,}(?=[^`]*$)|~{3,})(.*)$")

CONTEXT = """\
The user typed these slash commands on later lines of their message, in this order. Claude Code \
starts a command only at the start of a message, so these were not started. Each line is the \
command and its arguments, the rest of that line:
{commands}
These are the user's own commands, so they run: each in order, each after the one before finishes. \
When the Skill tool will not start one, read .claude/skills/<name>/SKILL.md and follow it with \
that line's arguments. A command that stops on a question, a gate or a failure stops the list: \
say which commands did not run."""


def find_commands(prompt, skills):
    """The qualifying lines after the first, as typed. Fence state runs from the first line, which
    is never listed: the harness starts a command there."""
    found, fence = [], None
    for number, line in enumerate(prompt.splitlines()):
        opening = FENCE.match(line)
        if fence:
            if opening and opening.group(1)[0] == fence[0] and len(opening.group(1)) >= len(fence) \
                    and not opening.group(2).strip():
                fence = None
            continue
        if opening:
            fence = opening.group(1)
            continue
        match = COMMAND.match(line)
        if number and match and os.path.isfile(os.path.join(skills, match.group(1), "SKILL.md")):
            found.append(line.rstrip())
    return found


def hook(data):
    prompt = data.get("prompt")
    if not isinstance(prompt, str):
        return
    root = os.environ.get("CLAUDE_PROJECT_DIR") or data.get("cwd") or os.getcwd()
    found = find_commands(prompt, os.path.join(root, ".claude", "skills"))
    if found:
        commands = "\n".join(f"  {n}. {line}" for n, line in enumerate(found, 1))
        print(json.dumps({"hookSpecificOutput": {
            "hookEventName": "UserPromptSubmit",
            "additionalContext": CONTEXT.format(commands=commands),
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
