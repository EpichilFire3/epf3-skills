"""The migration cleans up Claude Code's merged agent worktrees once, and never forces a removal.

Expected values come from spec epf3-root, Failure 42 ("For each `worktree-agent-*` branch merged into
the integration branch, it removes that branch's worktree when the worktree is clean and no live
session is inside it, then deletes the branch with `git branch -d`. A `worktree-agent-*` branch that
is not merged is left in place with its worktree and listed in the migration's report"; "Given one
merged clean agent worktree and one unmerged agent branch, when the migration runs, then the merged
worktree and its branch are gone and the unmerged branch and its worktree remain and are listed"),
the technical constraint that no removal epf3 makes unasked is forced, and ticket ER-04 criterion 9.

Seam: `python3 skills/sync-skills/migrate.py <repo>` on a temporary repo laid out the old way, main
its integration branch, with agent worktrees where Claude Code makes them, under `.claude/worktrees/`
(ignored by the old `.claude/*` line). Worktrees are selected by branch, so where they sit does not
matter to the outcome.
"""

import re

import pytest


def _agent_worktree(repo, name, merged, dirty=False):
    """A worktree of branch worktree-agent-<name> off main with one commit of its own."""
    branch = "worktree-agent-" + name
    path = repo.root / ".claude" / "worktrees" / ("agent-" + name)
    repo.git("worktree", "add", "-q", "-b", branch, str(path), "main")
    (path / (name + ".txt")).write_text(name + "\n", encoding="utf-8")
    repo.git("add", name + ".txt", cwd=path)
    repo.git("commit", "-q", "-m", "agent work " + name, cwd=path)
    if merged:
        repo.git("merge", "-q", "--no-ff", "-m", "Merge " + branch, branch)
    if dirty:
        (path / "notes.txt").write_text("not committed, not ignored\n", encoding="utf-8")
    return path.resolve(), branch


@pytest.fixture
def with_agents(old_repo, run_migration, harness):
    """A merged clean agent worktree, an unmerged one, and a merged one holding an untracked file;
    migrated once."""
    old_repo.write(f"{harness.OLD['recon']}/index.md", "# recon index\n")
    agents = {
        "merged": _agent_worktree(old_repo, "a1", merged=True),
        "unmerged": _agent_worktree(old_repo, "b2", merged=False),
        "dirty": _agent_worktree(old_repo, "c3", merged=True, dirty=True),
    }
    done = run_migration(old_repo)
    return old_repo, agents, done


def test_migration_removes_the_merged_clean_agent_worktree(with_agents, harness):
    repo, agents, done = with_agents
    path, _ = agents["merged"]

    assert (path.exists(), path in repo.registered()) == (False, False), harness.described(done)


def test_migration_deletes_the_merged_agent_branch(with_agents, harness):
    repo, agents, done = with_agents
    _, branch = agents["merged"]

    assert repo.has_branch(branch) is False, harness.described(done)


def test_migration_keeps_the_unmerged_agent_branch_and_its_worktree(with_agents, harness):
    repo, agents, done = with_agents
    path, branch = agents["unmerged"]

    found = (path.exists(), path in repo.registered(), repo.has_branch(branch))

    assert found == (True, True, True), harness.described(done)


def test_migration_lists_the_unmerged_agent_branch(with_agents, harness):
    _, agents, done = with_agents
    _, branch = agents["unmerged"]

    assert re.search(harness.word(branch), harness.output(done)), harness.described(done)


def test_migration_keeps_a_merged_agent_worktree_that_is_dirty(with_agents, harness):
    repo, agents, done = with_agents
    path, _ = agents["dirty"]

    assert (path.exists(), path in repo.registered()) == (True, True), harness.described(done)
