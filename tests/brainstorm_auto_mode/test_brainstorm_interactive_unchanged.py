"""Interactive brainstorm stays as it was when `auto` is absent.

Expected values come from spec brainstorm-autopilot, Behaviour 7, 15 and Failure 32, its technical
constraint "Interactive brainstorm is unchanged when `auto` is absent", and ticket BA-01 criterion
10. The auto mode rules suspend "Questions are for humans" and the "Not autonomous" non-goal; they do
not remove them. The interactive rule for "whatever you think" applies again after a switch to
interactive, so it stays outside the auto mode section.

Seam: skills/brainstorm/SKILL.md, its sections outside "Auto mode".
"""

import pytest

INTERACTIVE_SECTIONS = [
    pytest.param("Questions are for humans", id="questions-are-for-humans"),
    pytest.param("Non-goals", id="non-goals"),
    pytest.param("Hard gate", id="hard-gate"),
    pytest.param("Ending it", id="ending-it"),
    pytest.param("Coverage sweep", id="coverage-sweep"),
    pytest.param("Pushback", id="pushback"),
    pytest.param("Visual options", id="visual-options"),
]


@pytest.mark.parametrize("title", INTERACTIVE_SECTIONS)
def test_interactive_section_remains(brainstorm_section_raw, title):
    assert " ".join(brainstorm_section_raw(title).split()) != ""


def test_non_goals_still_hold_not_autonomous(brainstorm_section_units, matching):
    assert matching(brainstorm_section_units("Non-goals"), r"Not autonomous") != []


def test_whatever_you_think_rule_stays_outside_auto_mode(outside_auto_units, matching):
    assert matching(outside_auto_units, r"whatever you think") != []
