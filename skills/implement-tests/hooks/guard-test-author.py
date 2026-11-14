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

The test directory names, the test file pattern and the checkout-root rule are loaded from
guard-implementer-tests.py, the one copy, so the author and the implementer agree on what a
test is.
"""
from __future__ import annotations

import importlib.util
import json
import os
import re
import sys
from types import ModuleType

TEST_PATHS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "guard-implementer-tests.py")
LEDGER_DIR = ".implement-tests"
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


def load_module(path, name):
    """A sibling hook script as a module; the skills are linked, so no __pycache__ is written."""
    sys.dont_write_bytecode = True
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise ImportError(path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def allowed(path: str, cwd: str, rules: ModuleType) -> bool:
    full = os.path.realpath(os.path.join(cwd, path))
    # None outside every checkout: nothing there is a test path for the author.
    parts = rules.split_below_root(full, cwd)
    if not parts:
        return False
    allowed_dirs = rules.TEST_DIRS | {LEDGER_DIR}
    if os.path.isdir(full) and parts[-1] in allowed_dirs:
        # isdir gate: a file named "tests" or "test" (src/tests) must stay
        # denied for Read and Write. Do not widen to `parts` without it.
        return True
    if any(p in allowed_dirs for p in parts[:-1]):
        return True
    return bool(rules.TEST_BASENAME.match(parts[-1]))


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

    # The rules come from another file, so a missing file or a renamed rule must deny here:
    # a traceback exits 1, which Claude Code treats as non-blocking and lets the call through.
    try:
        ok = allowed(target, cwd, load_module(TEST_PATHS, "guard_implementer_tests"))
    except Exception as exc:
        deny(f"hook could not apply the test-path rules from guard-implementer-tests.py "
             f"({exc!r}); call refused")
        return
    if not ok:
        deny(f"{tool} on {target} is outside the test paths. The test-author "
             "reads only test files, conftest and .implement-tests/: pass the Test "
             "dir or the Ledger path your payload names. A symbol you need is a "
             "'needs surface' line in your report, not a read.")


if __name__ == "__main__":
    main()
