"""The sweep never removes a worktree that would need force: a dirty one, or a locked one.

Expected values come from spec epf3-root, Behaviour 20 ("A worktree is dirty when it has tracked
changes or untracked files that are not ignored."), 23 ("A dirty worktree is never removed
automatically."), Failure 38 ("A worktree that cleanup selects by branch but cannot remove without
force (dirty, or locked) is left in place ...; automatic cleanup never forces a removal."), the
Technical constraint ruling out "a dirty worktree by age", and ticket #178 criteria 4 and 5.
Seam: sweep.sweep(start, proc_root=..., main_only=True) on a temporary repo; outcomes read from git.
"""

import pytest

# (merged into main, idle since 2001, the change that makes it dirty)
DIRTY = [
    pytest.param(True, False, "tracked", id="merged_tracked_change"),
    pytest.param(True, False, "untracked", id="merged_untracked_file"),
    pytest.param(False, True, "tracked", id="idle_unmerged_tracked_change"),
    pytest.param(False, True, "untracked", id="idle_unmerged_untracked_file"),
]


@pytest.mark.parametrize("merged, idle, change", DIRTY)
def test_sweep_keeps_a_dirty_worktree(repo, run_sweep, merged, idle, change):
    path = repo.worktree("wt-dirty", merged=merged, idle=idle, change=change)

    run_sweep()

    assert (path.exists(), path in repo.registered()) == (True, True)


def test_sweep_keeps_a_locked_merged_worktree(repo, run_sweep):
    path = repo.worktree("wt-locked", merged=True, locked=True)

    run_sweep()

    assert (path.exists(), path in repo.registered()) == (True, True)
