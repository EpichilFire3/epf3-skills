"""ship's and diagnose's short-lived scratch worktrees sit under the worktree root.

Spec epf3-root, Behaviour 16: the short-lived scratch worktrees ship and diagnose made in a scratch
folder outside the worktree root move under the worktree root `.worktrees/`, with role names, and
the step that makes one removes it with `git worktree remove`. Technical constraint: no removal
epf3 makes unasked is forced (rules out `git worktree remove --force` there). Ticket ER-01,
criterion 6.

Every seam is Markdown read as instructions by an agent (bundle): for ship, skills/ship/commits.md
sections "Committing a working tree" and "Reshaping"; for diagnose, skills/diagnose/investigate.md
sections "3. Build the loop" and "6. Origin" with agents/debugger.md sections "Phases" and
"Invariants". A sentence that negates or refuses what it names is excused.
"""

import pytest

PLACES = {
    "ship-commits": [("skills/ship/commits.md", ("Committing a working tree", "Reshaping"))],
    "diagnose": [
        ("skills/diagnose/investigate.md", ("3. Build the loop", "6. Origin")),
        ("agents/debugger.md", ("Phases", "Invariants")),
    ],
}

WORKTREE_ADD = r"\bworktree\s+add\b"
WORKTREE_REMOVE = r"\bworktree\s+remove\b"
UNDER_ROOT = r"\.worktrees\b|\bworktree root\b"
FORCED_REMOVE = r"\bworktree\s+remove\b[^\n;]*(--force|\s-f\b)"


@pytest.fixture
def place_units(section_units):
    def found(place):
        return [unit for relative, titles in PLACES[place] for unit in section_units(relative, *titles)]

    return found


@pytest.mark.parametrize("place", sorted(PLACES), ids=sorted(PLACES))
def test_scratch_worktree_is_made_with_git_worktree_add(place_units, matching, place):
    units = place_units(place)

    assert matching(units, WORKTREE_ADD) != []


@pytest.mark.parametrize("place", sorted(PLACES), ids=sorted(PLACES))
def test_every_scratch_worktree_add_is_under_the_worktree_root(place_units, units_lacking, place):
    units = place_units(place)

    outside_root = units_lacking(units, WORKTREE_ADD, UNDER_ROOT)

    assert outside_root == []


@pytest.mark.parametrize("place", sorted(PLACES), ids=sorted(PLACES))
def test_scratch_worktree_is_removed_with_git_worktree_remove(place_units, matching, place):
    units = place_units(place)

    assert matching(units, WORKTREE_REMOVE) != []


@pytest.mark.parametrize("place", sorted(PLACES), ids=sorted(PLACES))
def test_scratch_worktree_removal_is_never_forced(place_units, unexcused, place):
    units = place_units(place)

    forced = unexcused(units, FORCED_REMOVE)

    assert forced == []
