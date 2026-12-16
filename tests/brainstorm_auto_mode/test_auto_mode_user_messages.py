"""User messages during an auto mode run.

Expected values come from spec brainstorm-autopilot, Behaviour 18 and 19, and ticket BA-01 criterion
3: a user message that names a decision or a question and states a choice is an override, absorbed
as an answer; its cascade is reported, the overridden decision records the user's choice without
the `auto` marker, and auto mode carries on. Any other message is answered and auto mode carries on.

Seam: skills/brainstorm/SKILL.md, section "Auto mode", read whole.
"""

CARRIES_ON = r"\bcarr(y|ies) on\b|\bcontinues\b"


def test_override_names_a_decision_and_states_a_choice(auto_units, matching):
    assert matching(auto_units, r"\boverride\b", r"\bchoice\b", r"\bdecision\b|\bquestion\b") != []


def test_override_cascade_is_reported(auto_units, matching):
    assert matching(auto_units, r"\boverrid", r"\bcascade\b", r"\breport") != []


def test_overridden_decision_carries_no_auto_marker(auto_units, matching):
    assert matching(auto_units, r"\boverrid", r"\b(without|no)\b[^.]*\bauto\b[^.]*\bmarker\b") != []


def test_auto_mode_carries_on_after_an_override(auto_units, matching):
    assert matching(auto_units, r"\boverrid", CARRIES_ON) != []


def test_any_other_message_is_answered_without_leaving_auto_mode(auto_units, matching):
    assert matching(auto_units, r"\bother\b", r"\banswered\b", CARRIES_ON) != []
