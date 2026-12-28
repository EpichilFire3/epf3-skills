#!/usr/bin/env python3
"""PreToolUse guard for the implementer subagent: no writes to test files, and none outside its
worktree but its own ledger, worker sidecar and visual folder.

Run by setup-skills/hooks/guards.py for the implementer's calls only. Makes two of the implementer's invariants mechanical for Edit,
Write and NotebookEdit: "never edit, skip or delete a test", and "write only inside your
worktree". What it may write outside the worktree is its ledger, that ticket's worker sidecar
(the ledger's stem and `.workers`) and that ticket's visual folder (the ledger's stem and
`.visual`, where the visual audit writes), all in the working folder of the main checkout.
The Agent tool starts a subagent without isolation in its parent's directory, the main checkout,
and every agent of a session shares the shell's folder, so the hook never takes a worktree from the
cwd. It takes the dispatch's: the ledger the prompt handed over, whose header names a branch, and the
worktree is the one holding it. It looks the ledger up in order, and the first source naming one
wins: a binding the journal already holds for the agent id; the journal's detail line for the
agent id, which a dispatch made by the main thread has written before the agent's first write and a
dispatch made by a subagent writes only when the child ends; the agent's own transcript
(<transcript dir>/<session>/subagents/agent-<agent id>.jsonl), its dispatch prompt's entry
searched as raw text for the ledger, whose hit is recorded in the journal as a `binding` line so
later writes are decided from the journal. An agent with no binding has every write denied. Every
deny names the path and says it is final.
Bash writes (redirects, sed -i) are not caught here; a deny being final is the defence.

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
LEDGER_BRANCH = re.compile(r"^Branch:[ \t]*(\S+)", re.M)
HEADER_BYTES = 4000  # the ledger header sits at the top, as the session brief reads it
FINAL = ("This deny is final: report blocked, and never write {target} another way, through the "
         "shell or any other tool.")
NO_DISPATCH = ("no dispatch is on record for this implementer (its dispatch prompt names no ledger); "
               "dispatch it through /implement, or run setup-skills")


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


def read_transcript_ledger(event, session, journal):
    """The ledger the dispatch prompt names, searched as raw text in the prompt's entry of the agent's
    own transcript (one JSON entry per line), with the pattern the journal records a returned
    dispatch's ledger by. The prompt is the first user entry that is not meta: the harness may write
    attachments ahead of it. No later entry is searched, so a ledger the agent later reads or quotes
    never binds it. None when the transcript is missing or unreadable, or the prompt names none."""
    transcript = event.get("transcript_path")
    if not transcript:
        return None
    name = f"agent-{journal.safe(event['agent_id'])}.jsonl"
    try:
        with open(os.path.join(os.path.dirname(transcript), session, "subagents", name),
                  encoding="utf-8", errors="replace") as f:
            for line in f:
                entry = json.loads(line)
                if entry.get("type") == "user" and not entry.get("isMeta"):
                    return journal.ledger_of(line)[0]
    except (OSError, ValueError):
        # A line that does not parse may be the prompt's, so nothing after it is trusted.
        pass
    return None


def find_handed_ledger(event, work, paths):
    """The implement ledger this agent's dispatch handed it, from the first source that names one:
    the binding the journal holds for the agent's id, the journal's detail line for it, the agent's
    transcript, whose hit is then recorded as the binding. None when none names an implement ledger."""
    journal = load_module(JOURNAL, "journal")
    session = journal.safe(event.get("session_id"))
    if not (session and event.get("agent_id")):
        return None
    log = os.path.join(journal.journal_dir(work), session + ".jsonl")
    events, _ = journal.read(log)
    named = next((e.get("ledger") for e in events
                  if e.get("ev") == "binding" and e.get("agent") == event["agent_id"]), None)
    named = named or (journal.state(events)[0].get(event["agent_id"]) or {}).get("ledger")
    if not named:
        named = read_transcript_ledger(event, session, journal)
        if named:
            journal.append(log, {"ev": "binding", "agent": event["agent_id"], "ledger": named})
    folder, key = os.path.split(named or "")
    if folder != paths.FOLDERS["implement"]:
        return None
    return os.path.realpath(os.path.join(paths.get_work_dir(work, "implement"), key + ".md"))


def get_handed_scope(ledger, held):
    """(worktrees, files, visual folder) of a handed ledger: the worktree on the branch its header
    names, the ledger and its sidecar, and its visual folder. `held` maps each linked worktree's
    path to its branch."""
    try:
        with open(ledger, encoding="utf-8", errors="replace") as f:
            branch = LEDGER_BRANCH.search(f.read(HEADER_BYTES))
    except OSError:
        branch = None
    trees = [path for path, held_branch in held.items() if branch and held_branch == branch.group(1)]
    stem = os.path.splitext(ledger)[0]
    return trees, [ledger, stem + ".workers"], stem + ".visual"


def find_stray_write(target, event, cwd):
    """The deny reason for a path outside the implementer's worktree that is not its ledger,
    worker sidecar or visual folder, else None. An agent whose dispatch is not on record gets every path denied."""
    # The session's project decides which repo is read; the shell's folder only when it is unset.
    project = os.path.realpath(os.environ.get("CLAUDE_PROJECT_DIR") or cwd)
    work = find_checkout_root(project) or project
    paths = load_module(PATHS, "paths")
    ledger = find_handed_ledger(event, work, paths)
    if not ledger:
        return NO_DISPATCH
    listed = paths.list_worktrees(work)
    if listed is None:
        return "git cannot list the worktrees"
    held = {os.path.realpath(path): branch.removeprefix("refs/heads/") for path, branch in listed}
    trees, files, visual = get_handed_scope(ledger, held)
    full = os.path.realpath(os.path.join(cwd, target))
    if full in files or any((full + os.sep).startswith(folder + os.sep) for folder in [*trees, visual]):
        return None
    return (f"the implementer writes only inside its worktree ({', '.join(trees) or 'no worktree was found'}), "
            f"its ledger and its worker sidecar ({', '.join(files)}) and its visual folder ({visual}); {target} is outside them. "
            "Scratch goes to the session scratchpad, through the shell")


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
        reason = f"{reason.rstrip('.')}. {FINAL.format(target=target)}"
        print(json.dumps({
            "hookSpecificOutput": {
                "hookEventName": "PreToolUse",
                "permissionDecision": "deny",
                "permissionDecisionReason": reason,
            }
        }))


if __name__ == "__main__":
    main()
