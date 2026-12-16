"""Ending an auto mode run.

Expected values come from spec brainstorm-autopilot, Behaviour 16, 17 and 20-24, and ticket BA-01
criterion 4: at an empty frontier the coverage sweep runs, a partial or missing row continues the
rounds, and a clean sweep stops for the user's greenlight; the stop lists the `Review first`
decisions first; an override there reopens what it cascades into, which auto mode settles before
stopping again; auto mode never greenlights by itself, `Status:` stays `open` until the user
greenlights, and it never hands to `to-spec` until then; there is no scope brake and no visual
option board; the hard gate holds.

Seam: skills/brainstorm/SKILL.md, section "Auto mode", read whole.
"""

NEGATED = r"\b(no|not|never|without)\b|n't\b"
# "Review first" decisions placed first: a second "first" before or after the marker.
REVIEW_FIRST_FIRST = r"\bfirst\b[^.]*Review first|Review first[^.]*\bfirst\b"


def test_empty_frontier_runs_the_coverage_sweep(auto_units, matching):
    assert matching(auto_units, r"\bfrontier\b", r"\bempty\b", r"\bcoverage sweep\b") != []


def test_partial_or_missing_sweep_row_continues_the_rounds(auto_units, matching):
    assert matching(auto_units, r"\bsweep\b", r"\bpartial\b", r"\bmissing\b") != []


def test_clean_sweep_stops_for_the_greenlight(auto_units, matching):
    assert matching(auto_units, r"\bsweep\b", r"\bgreenlight\b", r"\bstops?\b") != []


def test_greenlight_stop_lists_review_first_decisions_first(auto_units, matching):
    assert matching(auto_units, r"\bgreenlight\b", REVIEW_FIRST_FIRST) != []


def test_greenlight_override_reopens_its_cascade(auto_units, matching):
    assert matching(auto_units, r"\bgreenlight\b", r"\boverrid", r"\breopen") != []


def test_reopened_decisions_are_settled_before_stopping_again(auto_units, matching):
    assert matching(auto_units, r"\breopen", r"\bagain\b") != []


def test_auto_mode_never_greenlights_itself(auto_units, matching):
    assert matching(auto_units, NEGATED, r"\bgreenlit\b|\bgreenlights?\b", r"\bitself\b") != []


def test_status_stays_open_until_the_user_greenlights(auto_units, matching):
    assert matching(auto_units, r"Status:", r"\bopen\b", r"\buntil\b") != []


def test_auto_mode_never_hands_to_to_spec_before_the_greenlight(auto_units, matching):
    assert matching(auto_units, r"\bto-spec\b", r"\bhands?\b|\bhandoff\b", r"\bnever\b|\buntil\b") != []


def test_auto_mode_has_no_scope_brake(auto_units, matching):
    assert matching(auto_units, r"\bscope brake\b", NEGATED) != []


def test_auto_mode_offers_no_visual_option_boards(auto_units, matching):
    assert matching(auto_units, r"\bvisual\b|\boption boards?\b", NEGATED) != []


def test_hard_gate_holds_in_auto_mode(auto_units, matching):
    assert matching(auto_units, r"\bhard gate\b", r"\bhold|\bappl|\bstill\b") != []
