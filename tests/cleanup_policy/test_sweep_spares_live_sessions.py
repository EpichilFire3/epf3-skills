"""The session-start sweep never removes a worktree a live session works in.

Expected values come from spec epf3-root, Failure 40 ("A worktree with a live session inside it is
never removed, whatever its age or merge state."), Behaviour 21 and 22 ("no live session's working
directory is inside it"), the vocabulary entry Live session ("A Claude process running on the
machine right now, found in `/proc`"), and ticket #178 criteria 2 and 3.

Seam: sweep.sweep(start, proc_root=..., main_only=True) on a temporary repo; outcomes read from git.
The process table is the directory the `proc_root` fixture passes, holding one process entry as the
ledger's Bundle round 1, N5, describes it: `<pid>/cmdline` (NUL-separated argv; argv[0] named
`claude` counts as Claude) and `<pid>/cwd` (a link to the working directory).
"""

import os

import pytest

PID = "4242"

# (merged into main, idle since 2001, the session's folder below the worktree's top)
LIVE_INSIDE = [
    pytest.param(True, False, (), id="merged_session_at_the_worktree_top"),
    pytest.param(True, False, ("src",), id="merged_session_in_a_subfolder"),
    pytest.param(False, True, (), id="idle_unmerged_session_at_the_worktree_top"),
]


@pytest.fixture
def process_entry(proc_root):
    """Add one process to the stand-in process table: its argv and its working directory."""

    def add(argv, cwd):
        entry = proc_root / PID
        entry.mkdir()
        (entry / "cmdline").write_bytes(b"\0".join(arg.encode("utf-8") for arg in argv) + b"\0")
        os.symlink(str(cwd), str(entry / "cwd"))

    return add


@pytest.mark.parametrize("merged, idle, below", LIVE_INSIDE)
def test_sweep_keeps_a_worktree_a_live_session_works_in(repo, run_sweep, process_entry, merged, idle, below):
    path = repo.worktree("wt-live", merged=merged, idle=idle)
    cwd = path.joinpath(*below)
    cwd.mkdir(exist_ok=True)
    process_entry(["claude"], cwd)

    run_sweep()

    assert (path.exists(), path in repo.registered()) == (True, True)


def test_sweep_removes_a_merged_worktree_while_a_live_session_works_in_the_main_checkout(
    repo, run_sweep, process_entry
):
    path = repo.worktree("wt-merged", merged=True)
    process_entry(["claude"], repo.root)

    run_sweep()

    assert (path.exists(), path in repo.registered()) == (False, False)


def test_sweep_removes_a_merged_worktree_a_process_that_is_not_claude_works_in(repo, run_sweep, process_entry):
    path = repo.worktree("wt-merged", merged=True)
    process_entry(["bash"], path)

    run_sweep()

    assert (path.exists(), path in repo.registered()) == (False, False)
