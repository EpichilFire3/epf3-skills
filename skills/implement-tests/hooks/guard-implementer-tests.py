#!/usr/bin/env python3
"""PreToolUse guard for the implementer subagent: no writes to test files, and none outside its
worktree but its own ledger and worker sidecar.

Wired from agents/implementer.md. Makes two of the implementer's invariants mechanical for Edit,
Write and NotebookEdit: "never edit, skip or delete a test", and "write only inside your
worktree". The two files it may write outside the worktree are its ledger and that ticket's
worker sidecar (the ledger's stem and `.workers`), both in the working folder of the main checkout.
The Agent tool starts a subagent without isolation in its parent's directory, the main checkout,
so the hook cannot take its worktree from the cwd. It takes the dispatch's instead: the dispatch
journal records, under the agent id, the ledger the prompt handed over, and the worktree is the one
holding the branch that ledger's header names. A dispatch returns, and the journal writes that line,
before the agent's first write when it runs in the background, which the implementer always does.
Where no line exists (a foreground dispatch writes it only once the agent has ended), the cwd
decides: from the main checkout "its worktree" is every worktree under the worktree root and its
ledgers and sidecars are those of the tickets they hold (the number after the type in the branch,
`fix/100-x` is ticket 100); from inside a linked worktree it is that worktree alone.
Bash writes (redirects, sed -i) are not caught here; the run-tests hash check
catches those after the fact and fails the round.

Reads the hook JSON on stdin; prints a deny decision or nothing.

The test directory names, the test file pattern and the checkout-root rule live here, the one
copy; guard-test-author.py loads them from this file.
"""
from __future__ import annotations

import importlib.util
import json
import os
import re
import sys

TEST_DIRS = {"tests", "test", "__tests__"}
TEST_BASENAME = re.compile(
    r"^(test_.*\.py|.*_test\.py|conftest\.py|.*\.(test|spec|e2e-spec)\.(ts|tsx|js|jsx|mts|cts))$"
)
HERE = os.path.dirname(os.path.abspath(__file__))
PATHS = os.path.join(HERE, "..", "..", "setup-skills", "hooks", "paths.py")
JOURNAL = os.path.join(HERE, "..", "..", "recover", "hooks", "journal.py")
TICKET_IN_BRANCH = re.compile(r"/(\d+)-")
LEDGER_BRANCH = re.compile(r"^Branch:[ \t]*(\S+)", re.M)
HEADER_BYTES = 4000  # the ledger header sits at the top, as the session brief reads it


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


def load_module(path, name):
    """A sibling skill's script as a module; the skills are linked, so no __pycache__ is written."""
    sys.dont_write_bytecode = True
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise ImportError(path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def find_handed_ledger(event, cwd, paths):
    """The implement ledger this agent's dispatch handed it, as the dispatch journal recorded it
    under the agent's id; None when no line names one."""
    journal = load_module(JOURNAL, "journal")
    session = journal.safe(event.get("session_id"))
    if not (session and event.get("agent_id")):
        return None
    events, _ = journal.read(os.path.join(journal.journal_dir(cwd), session + ".jsonl"))
    named = (journal.state(events)[0].get(event["agent_id"]) or {}).get("ledger") or ""
    folder, key = os.path.split(named)
    if folder != paths.FOLDERS["implement"]:
        return None
    return os.path.realpath(os.path.join(paths.get_work_dir(cwd, "implement"), key + ".md"))


def get_handed_scope(ledger, held):
    """(worktrees, files) of a handed ledger: the worktree on the branch its header names, the
    ledger and its sidecar. `held` maps each linked worktree's path to its branch."""
    try:
        with open(ledger, encoding="utf-8", errors="replace") as f:
            branch = LEDGER_BRANCH.search(f.read(HEADER_BYTES))
    except OSError:
        branch = None
    trees = [path for path, held_branch in held.items() if branch and held_branch == branch.group(1)]
    return trees, [ledger, os.path.splitext(ledger)[0] + ".workers"]


def get_cwd_scope(work, main_dir, held, paths):
    """(worktrees, files) when no dispatch is on record: the worktree the cwd is in, or from the
    main checkout every worktree under the worktree root, with the ledgers and sidecars of the
    tickets they hold."""
    root = os.path.join(main_dir, paths.WORKTREE_ROOT) + os.sep
    trees = [path for path in held if (path.startswith(root) if work == main_dir else path == work)]
    folder = paths.get_work_dir(work, "implement")
    tickets = [m.group(1) for path in trees if (m := TICKET_IN_BRANCH.search(held[path]))]
    return trees, [os.path.realpath(os.path.join(folder, t + ext)) for t in tickets
                   for ext in (".md", ".workers")]


def find_stray_write(target, event, cwd):
    """The deny reason for a path outside the implementer's worktree that is not its ledger or
    worker sidecar, else None. Nothing is denied when the cwd is in no checkout or git cannot list
    the worktrees."""
    work = find_checkout_root(os.path.realpath(cwd))
    if not work:
        return None
    paths = load_module(PATHS, "paths")
    main_dir = os.path.realpath(paths.find_main_checkout(work))
    listed = paths.list_worktrees(work)
    if listed is None:
        return None
    held = {os.path.realpath(path): branch.removeprefix("refs/heads/") for path, branch in listed}
    ledger = find_handed_ledger(event, work, paths)
    trees, files = (get_handed_scope(ledger, held) if ledger
                    else get_cwd_scope(work, main_dir, held, paths))
    full = os.path.realpath(os.path.join(cwd, target))
    if full in files or any((full + os.sep).startswith(tree + os.sep) for tree in trees):
        return None
    return (f"the implementer writes only inside its worktree ({', '.join(trees) or 'none found'}), "
            "its ledger and its worker sidecar" + (f" ({', '.join(files)})" if files else "")
            + f"; {target} is outside them. Scratch goes through the shell, never a file tool.")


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
        reason = (f"{tool} on {target}: the implementer never edits a test. A test that "
                  "is wrong is a divergence; a fixture you need is a blocked report.")
    else:
        # The rules come from other files, so a missing file must deny here: a traceback exits 1,
        # which Claude Code treats as non-blocking and lets the call through.
        try:
            stray = find_stray_write(target, event, cwd)
        except Exception as exc:
            stray = f"the hook could not load the paths or the journal ({exc!r}); call refused"
        reason = f"{tool} on {target}: {stray}" if stray else None
    if reason:
        print(json.dumps({
            "hookSpecificOutput": {
                "hookEventName": "PreToolUse",
                "permissionDecision": "deny",
                "permissionDecisionReason": reason,
            }
        }))


if __name__ == "__main__":
    main()
