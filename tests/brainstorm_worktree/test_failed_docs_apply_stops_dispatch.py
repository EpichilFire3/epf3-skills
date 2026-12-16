"""A failed apply of the brainstorm's docs/ changes stops that ticket's dispatch, is reported, and
leaves the brainstorm worktree in place.

Ticket #192, What to build item 3 and acceptance criterion 5: "A failed apply stops that ticket's
dispatch and is reported, and the brainstorm worktree is left as it is."

Seam: skills/implement/SKILL.md, level-2 section "Dispatch", numbered step 4 and everything under it.
"""

FAILED_APPLY = r"\bfail(s|ed|ure)?\b"
APPLY = r"\bappl(y|ies|ied)\b"


def test_failed_apply_stops_the_ticket_dispatch(dispatch_step_four_units, matching):
    assert matching(dispatch_step_four_units, FAILED_APPLY, APPLY, r"\bstop(s|ped)?\b|\bnot dispatch") != []


def test_failed_apply_is_reported(dispatch_step_four_units, matching):
    assert matching(dispatch_step_four_units, FAILED_APPLY, APPLY, r"\breport(s|ed)?\b") != []


def test_failed_apply_leaves_the_brainstorm_worktree_in_place(dispatch_step_four_units, matching):
    assert matching(
        dispatch_step_four_units, FAILED_APPLY, r"\bbrainstorm worktree\b", r"\b(left|kept|keeps?|leaves?)\b"
    ) != []
