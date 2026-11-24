"""The session-start sweep removes clean worktrees unasked: merged ones, and unmerged ones idle 30 days.

Expected values come from spec epf3-root, Behaviour 20 ("Ignored files never make a worktree dirty
and never block its removal."), 21 ("A worktree whose branch is merged into the integration branch
and which is clean is removed without asking: ... by the session-start sweep for any it finds."),
22 ("removed without asking when all of these hold: it is clean, it has been idle for 30 days or
more, and no live session's working directory is inside it ... Its branch is kept, locally and on
the remote."), Data flow, Worktree lifecycle 4 ("the sweep prunes"), and ticket #178 criterion 3.
Seam: sweep.sweep(start, proc_root=..., main_only=True) on a temporary repo; outcomes read from git.
"""


def test_sweep_removes_a_clean_merged_worktree(repo, run_sweep):
    path = repo.worktree("wt-merged", merged=True)

    run_sweep()

    assert (path.exists(), path in repo.registered()) == (False, False)


def test_sweep_removes_a_clean_unmerged_worktree_idle_since_2001(repo, run_sweep):
    path = repo.worktree("wt-idle", idle=True)

    run_sweep()

    assert (path.exists(), path in repo.registered()) == (False, False)


def test_sweep_keeps_the_idle_worktrees_local_branch(repo, run_sweep):
    repo.worktree("wt-idle", idle=True)

    run_sweep()

    assert repo.has_local_branch("wt-idle") is True


def test_sweep_keeps_the_idle_worktrees_remote_branch(repo, run_sweep):
    repo.worktree("wt-idle", idle=True)

    run_sweep()

    assert "wt-idle" in repo.remote_branches()


def test_sweep_keeps_a_clean_unmerged_worktree_committed_today(repo, run_sweep):
    path = repo.worktree("wt-fresh")

    run_sweep()

    assert (path.exists(), path in repo.registered()) == (True, True)


def test_unmerged_idle_threshold_is_thirty_days(sweep_module):
    assert sweep_module.UNMERGED_IDLE_DAYS == 30


def test_sweep_keeps_an_idle_worktree_younger_than_the_threshold(repo, run_sweep, sweep_module, monkeypatch):
    # 2001 to today is about 9,500 days; a 100,000-day threshold makes the worktree too young.
    monkeypatch.setattr(sweep_module, "UNMERGED_IDLE_DAYS", 100000)
    path = repo.worktree("wt-idle", idle=True)

    run_sweep()

    assert (path.exists(), path in repo.registered()) == (True, True)


def test_sweep_removes_a_merged_worktree_holding_only_ignored_files(repo, run_sweep):
    path = repo.worktree("wt-ignored", merged=True, change="ignored")

    run_sweep()

    assert (path.exists(), path in repo.registered()) == (False, False)


def test_sweep_prunes_a_registration_whose_folder_is_gone(repo, run_sweep, remove_folder):
    path = repo.worktree("wt-gone")
    remove_folder(path)

    run_sweep()

    assert path not in repo.registered()
