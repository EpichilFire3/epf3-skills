#!/usr/bin/env python3
"""PreToolUse guard for the test-author subagent.

Denies every tool call whose target is outside the test paths. Wired from the
agent's own frontmatter (agents/test-author.md), so it fires only inside that
agent. Reads the hook JSON on stdin; prints a deny decision or nothing.

Allowed: a path with a directory component named tests, test, __tests__ or
.implement-tests below its checkout root, one of those directories itself (a
Grep or Glob path), or a basename that is a test file or conftest; and reads
(never writes) inside this skill's own directory, where the author's profiles
and checklist live. Everything
else, any Grep or Glob without a path inside those, and any Glob pattern
that could match outside its path, is denied with a reason that tells the
agent what to do instead. Bash is denied outright; the
agent has no Bash tool, this is the second lock.
"""
from __future__ import annotations

import json
import os
import re
import sys

ALLOWED_DIRS = {"tests", "test", "__tests__", ".implement-tests"}
TEST_BASENAME = re.compile(
    r"^(test_.*\.py|.*_test\.py|conftest\.py|.*\.(test|spec|e2e-spec)\.(ts|tsx|js|jsx|mts|cts))$"
)
PATH_FIELDS = ("file_path", "notebook_path", "path")
# This skill's own directory: the author reads SKILL.md, the profiles and edge-cases.md
# from it. Reads only; it holds no application code.
SKILL_DIR = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))
READ_TOOLS = ("Read", "Grep", "Glob")
# A .. segment in a Glob pattern climbs out of its path. Either slash, a brace or a comma
# bounds a segment: ..\src and {..,x}/src climb out too. Absolute patterns, ~ included,
# are caught by os.path.isabs, as in the clean-room guard.
PARENT_SEGMENT = re.compile(r"(^|[/\\{,])\.\.($|[/\\},])")


def deny(reason: str) -> None:
    print(json.dumps({
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "deny",
            "permissionDecisionReason": reason,
        }
    }))
    sys.exit(0)


def find_checkout_root(path: str) -> str | None:
    """The nearest directory at or above path holding .git (a worktree's is a file)."""
    while not os.path.exists(os.path.join(path, ".git")):
        if os.path.dirname(path) == path:
            return None
        path = os.path.dirname(path)
    return path


def split_below_root(full: str, cwd: str) -> list[str]:
    """The components of full below the checkout the agent works in, so a checkout under
    a folder named test is not all test path. Inside the cwd's checkout, below it, which
    keeps a submodule under tests/ a test path; elsewhere, below the checkout holding
    full, as for a worktree kept outside. Empty for a directory holding the cwd's
    checkout, which a Grep would recurse into, and for a path outside every checkout."""
    work = find_checkout_root(os.path.realpath(cwd))
    if work and (full + os.sep).startswith(work + os.sep):
        return os.path.relpath(full, work).split(os.sep)
    if work and (work + os.sep).startswith(full + os.sep):
        return []
    root = find_checkout_root(full)
    return os.path.relpath(full, root).split(os.sep) if root else []


def allowed(path: str, cwd: str) -> bool:
    full = os.path.realpath(os.path.join(cwd, path))
    parts = split_below_root(full, cwd)
    if not parts:
        return False
    if os.path.isdir(full) and parts[-1] in ALLOWED_DIRS:
        # isdir gate: a file named "tests" or "test" (src/tests) must stay
        # denied for Read and Write. Do not widen to `parts` without it.
        return True
    if any(p in ALLOWED_DIRS for p in parts[:-1]):
        return True
    return bool(TEST_BASENAME.match(parts[-1]))


def main() -> None:
    try:
        event = json.load(sys.stdin)
    except json.JSONDecodeError:
        deny("hook could not parse its input; call refused")
        return
    tool = event.get("tool_name", "")
    tool_input = event.get("tool_input") or {}
    cwd = event.get("cwd") or os.getcwd()

    if tool == "Bash":
        deny("test-author has no shell. Read test files with Read; everything "
             "else comes from the surface bundle in .implement-tests/.")

    target = next((tool_input.get(f) for f in PATH_FIELDS if tool_input.get(f)), None)

    if tool in ("Grep", "Glob") and not target:
        deny(f"{tool} needs a path inside the test directory. Pass "
             f"path: <tests dir> or read the surface bundle instead.")

    pattern = tool_input.get("pattern") or ""
    if tool == "Glob" and (os.path.isabs(os.path.expanduser(pattern))
                           or PARENT_SEGMENT.search(pattern)):
        deny(f"Glob pattern {pattern} reaches outside its path. Keep the pattern "
             "relative to the test directory: no '..' segment, not absolute, not "
             "starting at '~'.")

    if target is None:
        return  # a tool with no path argument; nothing to scope

    full = os.path.realpath(os.path.join(cwd, target))
    if tool in READ_TOOLS and (full == SKILL_DIR or full.startswith(SKILL_DIR + os.sep)):
        return

    if not allowed(target, cwd):
        deny(f"{tool} on {target} is outside the test paths. The test-author "
             "reads only test files, conftest and .implement-tests/. A symbol "
             "you need is a 'needs surface' line in your report, not a read.")


if __name__ == "__main__":
    main()
