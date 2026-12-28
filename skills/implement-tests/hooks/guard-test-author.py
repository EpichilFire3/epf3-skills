#!/usr/bin/env python3
"""PreToolUse guard for the test-author subagent.

Denies every tool call whose target is outside the test paths. Run by
setup-skills/hooks/guards.py for the test-author's calls only, by their agent_type. Reads the hook JSON on stdin; prints a deny decision or nothing.

Allowed: a path with a directory component named tests, test or __tests__ below its
checkout root, one of those directories itself (a Grep or Glob path), a basename that is a
test file or conftest, or the implement-tests working folder of the main checkout, which holds
the author's ledger (paths.py names it); and reads (never writes) inside this skill's own
directory, where the author's profiles and checklist live. Everything
else, any Grep or Glob without a path inside those, and any Glob pattern
with a .. segment (a Glob is judged by the literal directories of its pattern, joined to its
path), except a Glob or Grep over a folder of a checkout whose glob can match only test file
names, is denied with a reason that tells the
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

HERE = os.path.dirname(os.path.abspath(__file__))
TEST_PATHS = os.path.join(HERE, "guard-implementer-tests.py")
PATHS = os.path.join(HERE, "..", "..", "setup-skills", "hooks", "paths.py")
PATH_FIELDS = ("file_path", "notebook_path", "path")
# This skill's own directory: the author reads the profiles and edge-cases.md from it. Reads only; it holds no application code.
SKILL_DIR = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))
READ_TOOLS = ("Read", "Grep", "Glob")
# A .. segment in a Glob pattern climbs out of its path. Either slash, a brace or a comma
# bounds a segment: ..\src and {..,x}/src climb out too. An absolute or '~' pattern is judged by
# its literal directories, like any other.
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


def literal_folders(pattern: str) -> str:
    """The directories of a Glob pattern before its first wildcard."""
    parts = pattern.split("/")
    at = next((i for i, p in enumerate(parts[:-1]) if set(p) & set("*?[{")), len(parts) - 1)
    head = "/".join(parts[:at])
    if at and not head:
        head = "/"  # an absolute pattern with its wildcard in the first component
    return head


def expand_braces(pattern: str) -> list[str]:
    group = re.search(r"\{([^{}]*)\}", pattern)
    if not group:
        return [pattern]
    return [full for choice in group[1].split(",")
            for full in expand_braces(pattern[:group.start()] + choice + pattern[group.end():])]


def matches_only_test_files(glob: str, rules: ModuleType) -> bool:
    """Whether every file name the glob can match is a test file's. When in doubt, no."""
    # An escape; a character class, which may hold a / that is no path separator; or too many braces
    # to expand.
    if "\\" in glob or "[" in glob or glob.count("{") > 4:
        return False
    for choice in expand_braces(glob):
        name = choice.rsplit("/", 1)[-1]
        literal = re.split(r"[*?{}]", name)
        # \0 stands for what the wildcards match. No fixed part of TEST_BASENAME holds it, so a
        # match rests on the literal start and end of the name alone.
        probe = name if len(literal) == 1 else literal[0] + "\0" + literal[-1]
        if choice.startswith("!") or not rules.TEST_BASENAME.match(probe):
            return False
    return True


def searches_test_files_only(tool: str, tool_input: dict, folder: str, rules: ModuleType) -> bool:
    """A Glob or Grep over a folder of a checkout whose glob can match nothing but test files,
    which may sit beside the source."""
    if tool == "Glob":
        globs = [os.path.expanduser(tool_input.get("pattern") or "")]
    elif tool == "Grep":
        # Grep takes several globs, split at blanks and at commas outside braces.
        globs = re.split(r"\s+|,(?![^{}]*\})", tool_input.get("glob") or "")
    else:
        return False
    globs = [g for g in globs if g]
    # A folder only: ripgrep searches a file it is given whatever the glob says.
    return (bool(globs) and os.path.isdir(folder) and rules.find_checkout_root(folder) is not None
            and all(matches_only_test_files(g, rules) for g in globs))


def allowed(path: str, cwd: str, rules: ModuleType, ledger_dir: str) -> bool:
    full = os.path.realpath(os.path.join(cwd, path))
    if full == ledger_dir or full.startswith(ledger_dir + os.sep):
        return True
    # None outside every checkout: nothing there is a test path for the author.
    parts = rules.split_below_root(full, cwd)
    if not parts:
        return False
    if os.path.isdir(full) and parts[-1] in rules.TEST_DIRS:
        # isdir gate: a file named "tests" or "test" (src/tests) must stay
        # denied for Read and Write. Do not widen to `parts` without it.
        return True
    if any(p in rules.TEST_DIRS for p in parts[:-1]):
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

    # The rules come from other files, so a missing file or a renamed rule must deny here:
    # a traceback exits 1, which Claude Code treats as non-blocking and lets the call through.
    try:
        paths = load_module(PATHS, "paths")
        ledger_folder = paths.FOLDERS["implement-tests"]
        ledger_dir = os.path.realpath(paths.get_work_dir(cwd, "implement-tests"))
        rules = load_module(TEST_PATHS, "guard_implementer_tests")
    except Exception as exc:
        deny(f"hook could not load the paths or the test-path rules ({exc!r}); call refused")
        return

    if tool == "Bash":
        deny("test-author has no shell. Read test files with Read; everything "
             f"else comes from the surface bundle in {ledger_folder}/.")

    target = next((tool_input.get(f) for f in PATH_FIELDS if tool_input.get(f)), None)
    pattern = tool_input.get("pattern") or ""
    if tool == "Glob":
        if PARENT_SEGMENT.search(pattern):
            deny(f"Glob pattern {pattern} has a '..' segment, which climbs out of its path. Name "
                 "the test directory in path or at the start of the pattern.")
        # A Glob stays under its pattern's literal directories, so they are what it searches.
        base = literal_folders(os.path.expanduser(pattern))
        if base:
            target = os.path.join(target or cwd, base)

    if searches_test_files_only(tool, tool_input, os.path.realpath(os.path.join(cwd, target or ".")),
                                rules):
        return

    if tool in ("Grep", "Glob") and not target:
        deny(f"{tool} needs a path inside the test directory. Pass "
             f"path: <tests dir> or read the surface bundle instead.")

    if target is None:
        return  # a tool with no path argument; nothing to scope

    full = os.path.realpath(os.path.join(cwd, target))
    if tool in READ_TOOLS and (full == SKILL_DIR or full.startswith(SKILL_DIR + os.sep)):
        return

    if not allowed(target, cwd, rules, ledger_dir):
        deny(f"{tool} on {target} is outside the test paths. The test-author "
             f"reads only test files, conftest and {ledger_folder}/: pass the Test "
             "dir or the Ledger path your payload names. A symbol you need is a "
             "'needs surface' line in your report, not a read.")


if __name__ == "__main__":
    main()
