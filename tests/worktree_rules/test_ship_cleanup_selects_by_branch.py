"""ship's cleanup after the merge finds worktrees by what they hold.

Spec epf3-root, Behaviour 19: cleanup reads git's worktree list and selects every worktree whose
checked-out branch is the branch being cleaned up; a worktree with a detached head is found by the
path its ledger records. Given a diagnosis worktree created detached and later switched to branch
B inside it, when ship cleans up after merging B, that worktree is removed and `git branch -d B`
succeeds. Technical constraints: selection is by checked-out branch or recorded path, never a
location derived from the branch or ticket number; `git branch -D` is ruled out everywhere.
Ticket ER-01, criterion 9.

The seam is skills/ship/SKILL.md, section "Process", step 13 (bold title "After the merge") with
its fenced bash block, read as text. That git lists a detached worktree switched to B under B is
checked on paths.list_worktrees (test_shared_paths_definition.py).
"""

import re

import pytest

SHIP_SKILL = "skills/ship/SKILL.md"

WORKTREE_LIST = r"\bworktree\s+list\b"
BRANCH_SAFE_DELETE = r"\bbranch\s+-d\b"
BRANCH_FORCE_DELETE = r"\bbranch\s+-D\b"
REMOVE_BY_NAME = r"\bworktree\s+remove\b[^\n]*\.worktrees/|\.worktrees/[^\s`\"']*\*"


@pytest.fixture
def after_merge(titled_step_text):
    return titled_step_text(SHIP_SKILL, "process", "After the merge")


def test_ship_after_merge_step_reads_git_worktree_list(after_merge):
    assert re.findall(WORKTREE_LIST, after_merge) != []


def test_ship_after_merge_step_deletes_the_branch_with_branch_d(after_merge):
    assert re.findall(BRANCH_SAFE_DELETE, after_merge) != []


def test_ship_after_merge_step_never_force_deletes_a_branch(after_merge):
    assert re.findall(BRANCH_FORCE_DELETE, after_merge) == []


def test_ship_after_merge_step_derives_no_worktree_path_from_a_name(after_merge):
    assert re.findall(REMOVE_BY_NAME, after_merge) == []


def test_ship_after_merge_step_finds_a_detached_worktree_by_its_ledger_path(after_merge, matching):
    step = [" ".join(after_merge.split())]
    names_no_branch = matching(step, r"\bledgers?\b", r"\b(detached|no branch|without a branch|branchless)\b")
    reads_recorded_path = matching(step, r"\bledgers?\b", r"\bWorktree:", r"\bworktree\s+remove\b")

    assert names_no_branch + reads_recorded_path != []
