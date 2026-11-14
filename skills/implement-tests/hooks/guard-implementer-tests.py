#!/usr/bin/env python3
"""PreToolUse guard for the implementer subagent: no writes to test files.

Wired from agents/implementer.md. Makes the implementer's invariant "never
edit, skip or delete a test" mechanical for Edit, Write and NotebookEdit.
Bash writes (redirects, sed -i) are not caught here; the run-tests hash check
catches those after the fact and fails the round.

Reads the hook JSON on stdin; prints a deny decision or nothing.

The test directory names, the test file pattern and the checkout-root rule live here, the one
copy; guard-test-author.py loads them from this file.
"""
from __future__ import annotations

import json
import os
import re
import sys

TEST_DIRS = {"tests", "test", "__tests__"}
TEST_BASENAME = re.compile(
    r"^(test_.*\.py|.*_test\.py|conftest\.py|.*\.(test|spec|e2e-spec)\.(ts|tsx|js|jsx|mts|cts))$"
)


def find_checkout_root(path: str) -> str | None:
    """The nearest directory at or above path holding .git (a worktree's is a file)."""
    while not os.path.exists(os.path.join(path, ".git")):
        if os.path.dirname(path) == path:
            return None
        path = os.path.dirname(path)
    return path


def split_below_root(full: str, cwd: str) -> list[str] | None:
    """The components of full below the checkout the agent works in, so a checkout under
    a folder named test is not all test path. Inside the cwd's checkout, below it, which
    keeps a submodule under tests/ a test path; elsewhere, below the checkout holding
    full, as for a worktree kept outside. Empty for a directory holding the cwd's
    checkout, which a Grep would recurse into. None outside every checkout, where each
    guard decides for itself."""
    work = find_checkout_root(os.path.realpath(cwd))
    if work and (full + os.sep).startswith(work + os.sep):
        return os.path.relpath(full, work).split(os.sep)
    if work and (work + os.sep).startswith(full + os.sep):
        return []
    root = find_checkout_root(full)
    return os.path.relpath(full, root).split(os.sep) if root else None


def is_test_path(path: str, cwd: str) -> bool:
    full = os.path.realpath(os.path.join(cwd, path))
    parts = split_below_root(full, cwd)
    if parts is None:
        # Outside every checkout, every component: this guard keeps tests locked when it
        # cannot tell, where the test author's guard treats nothing there as a test.
        parts = full.split(os.sep)
    if not parts:
        return False
    return any(p in TEST_DIRS for p in parts[:-1]) or bool(TEST_BASENAME.match(parts[-1]))


def main() -> None:
    try:
        event = json.load(sys.stdin)
    except json.JSONDecodeError:
        return
    tool = event.get("tool_name", "")
    if tool not in ("Edit", "Write", "NotebookEdit"):
        return
    tool_input = event.get("tool_input") or {}
    target = tool_input.get("file_path") or tool_input.get("notebook_path")
    if not target:
        return
    cwd = event.get("cwd") or os.getcwd()
    if is_test_path(target, cwd):
        print(json.dumps({
            "hookSpecificOutput": {
                "hookEventName": "PreToolUse",
                "permissionDecision": "deny",
                "permissionDecisionReason": (
                    f"{tool} on {target}: the implementer never edits a test. A test that "
                    "is wrong is a divergence; a fixture you need is a blocked report."
                ),
            }
        }))


if __name__ == "__main__":
    main()
