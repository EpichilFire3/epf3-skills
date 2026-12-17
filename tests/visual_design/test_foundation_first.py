"""In a repo with no token set, the design foundation comes first.

Expected values come from spec frontend-visual-suite, Behaviour 5 ("Given a spec whose work adds UI
to a product repo with no token set, when tickets are cut, then the foundation (the token set in the
repo's own theme, the design doc, a base layout) is the first commits of the first UI ticket; it is a
ticket of its own only when it will not fit one window, and that ticket then blocks every screen
ticket.") and ticket FVS-02 criterion 11.

Seam: skills/to-tickets/SKILL.md, section "Slicing", its units that name the foundation.
"""

import pytest

NO_TOKEN_SET = r"\bno token set\b|\bwithout a token set\b|\bno tokens\b|\bhas no tokens?\b|\blacks a token set\b"

FOUNDATION_PARTS = {
    "tokens-in-the-repo-theme": (r"\btoken set\b|\btokens\b", r"\btheme\b"),
    "design-doc": (r"\bdesign doc\b",),
    "base-layout": (r"\blayout\b",),
}


def test_foundation_is_the_first_commits_of_the_first_ui_ticket(foundation_units, unit_matches):
    assert unit_matches(foundation_units, r"\bfirst commits?\b", r"\bfirst\b[^.]*\bUI\b"), (
        "Slicing does not make the foundation the first commits of the first UI ticket"
    )


def test_foundation_applies_to_a_repo_with_no_token_set(foundation_units, unit_matches):
    assert unit_matches(foundation_units, NO_TOKEN_SET), "Slicing does not tie the foundation to a repo with no token set"


def test_foundation_is_its_own_ticket_only_when_it_will_not_fit_one_window(foundation_units, unit_matches):
    assert unit_matches(foundation_units, r"\bown\b|\bseparate\b", r"\bticket\b", r"\bwindow\b"), (
        "Slicing does not give the foundation its own ticket only when it will not fit one window"
    )


def test_foundation_ticket_blocks_every_screen_ticket(foundation_units, unit_matches):
    assert unit_matches(foundation_units, r"\bblocks?\b", r"\bscreens?\b"), (
        "Slicing does not have the foundation ticket block every screen ticket"
    )


@pytest.mark.parametrize("part", sorted(FOUNDATION_PARTS), ids=sorted(FOUNDATION_PARTS))
def test_foundation_holds(foundation_units, unit_matches, part):
    assert unit_matches(foundation_units, *FOUNDATION_PARTS[part]), f"Slicing's foundation does not hold `{part}`"
