"""Failure and edge behaviour of an auto mode run.

Expected values come from spec brainstorm-autopilot, Failure 29-32, and ticket BA-01 criterion 5: a
fact dispatch that fails or returns nothing usable still takes the recommendation, its `Why:` says
the lookup failed, and the decision is marked `Review first: yes`; a turn that ends before the
frontier is empty resumes with "continue" or `/brainstorm auto <slug>`; `Mode: auto` carries the
mode across a compaction; "whatever you think" cannot arise in auto mode.

Seam: skills/brainstorm/SKILL.md, section "Auto mode", read whole.
"""

LOOKUP = r"\blook ?-?ups?\b|\bdispatch"
FAILED = r"\bfail"


def test_failed_lookup_still_takes_the_recommendation(auto_units, matching):
    assert matching(auto_units, LOOKUP, FAILED, r"\brecommendations?\b") != []


def test_failed_lookup_is_named_in_why(auto_units, matching):
    assert matching(auto_units, LOOKUP, FAILED, r"\bWhy\b") != []


def test_failed_lookup_is_marked_review_first(auto_units, matching):
    assert matching(auto_units, FAILED, r"Review first: yes") != []


def test_early_turn_end_resumes_with_continue(auto_units, matching):
    assert matching(auto_units, r"\bcontinue\b", r"\bresum") != []


def test_early_turn_end_resumes_with_brainstorm_auto_slug(auto_units, matching):
    assert matching(auto_units, r"/brainstorm auto <slug>", r"\bresum") != []


def test_mode_auto_carries_the_mode_across_a_compaction(auto_units, matching):
    assert matching(auto_units, r"\bcompact", r"Mode: auto") != []


def test_whatever_you_think_cannot_arise_in_auto_mode(auto_units, matching):
    assert matching(auto_units, r"whatever you think") != []
