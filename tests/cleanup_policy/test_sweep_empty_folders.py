"""After removing worktrees, the sweep leaves no empty folder under the worktree root.

Expected values come from spec epf3-root, Behaviour 25 ("After removing worktrees, the sweep
removes empty folders left under the worktree root.") and ticket #178 criterion 7. A worktree on a
slash-named branch (`fix/x`) sits at .worktrees/fix/x, so its removal leaves .worktrees/fix behind.
Seam: sweep.sweep(start, proc_root=..., main_only=True) on a temporary repo.
"""


def test_sweep_leaves_no_empty_folder_under_the_worktree_root(repo, run_sweep):
    path = repo.worktree("fix/x", merged=True)

    run_sweep()

    assert (path.exists(), repo.empty_folders_under_worktree_root()) == (False, [])
