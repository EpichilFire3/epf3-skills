"""Brainstorm's Visual design coverage row, its one canvas offer and the restrained default direction.

Expected values come from spec frontend-visual-suite:

- Behaviour 1: the coverage sweep has a "Visual design" row for work that adds or changes UI, covered
  "only when surface purpose, density and the personas that apply are named, a direction anchor
  exists (the repo's token set, a reference the user named, or a canvas), and every new screen's
  states are listed".
- Behaviour 2: "Given an interactive brainstorm whose design adds new screens, in a product repo with
  no token set, where the user has named no reference, when the direction is on the frontier, then
  brainstorm offers one canvas of directions, once. In every other case, auto mode included,
  brainstorm builds a visual board only when the user asks to see something."
- Failure 9: "Given a brainstorm that has already offered a canvas, when later rounds run, then no
  second offer is made."
- Behaviour 3: in auto mode or a one-shot run with no token set and no reference, the decision takes
  the default from the visual defaults, carries `Review first: yes`, and the design doc written later
  records the direction as provisional. One-shot's design stage is brainstorm in auto mode.

Ticket FVS-02 criteria 7, 8 and 9. Seam: skills/brainstorm/SKILL.md, sections "Coverage sweep",
"Visual options", "Auto mode", "The ledger" and "Handoff".
"""

import pytest

VISUAL_DESIGN = r"\bVisual design\b"
NO_TOKEN_SET = r"\bno token set\b|\bwithout a token set\b|\bno tokens\b|\bhas no tokens?\b|\blacks a token set\b"
ASKS = r"\basks?\b|\basked\b|\brequests?\b"
BOARD = r"\bboards?\b|\bcanvas\w*\b"

ROW_CONDITIONS = {
    "surface-purpose": r"\bpurpose\b",
    "density": r"\bdensity\b",
    "personas": r"\bpersonas?\b",
    "direction-anchor": r"\banchor\b",
    "screen-states": r"\bstates\b",
}

ANCHOR_KINDS = {
    "token-set": r"\btoken set\b|\btokens\b",
    "reference": r"\breference\b",
    "canvas": r"\bcanvas\b",
}

OFFER_CONDITIONS = {
    "interactive": r"\binteractive\b",
    "new-screens": r"\bnew screens?\b",
    "product-repo": r"\bproduct repo\b",
    "no-token-set": NO_TOKEN_SET,
    "no-reference": r"\breference\b",
    "frontier": r"\bfrontier\b",
}


@pytest.fixture
def visual_design_row(brainstorm_units, matching):
    """The units of the coverage sweep that name the Visual design row, as one text."""
    return " ".join(matching(brainstorm_units("coverage sweep"), VISUAL_DESIGN))


@pytest.fixture
def visual_options_units(brainstorm_units):
    return brainstorm_units("visual options")


@pytest.fixture
def auto_mode_units(brainstorm_units):
    return brainstorm_units("auto mode")


def test_coverage_sweep_has_a_visual_design_row(visual_design_row):
    assert visual_design_row != "", "brainstorm's coverage sweep has no `Visual design` row"


def test_visual_design_row_applies_to_ui_work(visual_design_row, unit_matches):
    assert unit_matches([visual_design_row], r"\bUI\b"), "the Visual design row is not tied to work that adds or changes UI"


@pytest.mark.parametrize("condition", sorted(ROW_CONDITIONS), ids=sorted(ROW_CONDITIONS))
def test_visual_design_row_is_covered_only_when_it_names(visual_design_row, unit_matches, condition):
    assert unit_matches([visual_design_row], ROW_CONDITIONS[condition]), (
        f"the Visual design row is covered without naming `{condition}`"
    )


@pytest.mark.parametrize("kind", sorted(ANCHOR_KINDS), ids=sorted(ANCHOR_KINDS))
def test_visual_design_direction_anchor_may_be(visual_design_row, unit_matches, kind):
    assert unit_matches([visual_design_row], ANCHOR_KINDS[kind]), (
        f"the Visual design row's direction anchor does not include `{kind}`"
    )


def test_canvas_is_offered_once(visual_options_units, unit_matches):
    assert unit_matches(visual_options_units, r"\bcanvas\b", r"\boffer", r"\bonce\b"), (
        "Visual options does not offer one canvas, once"
    )


@pytest.mark.parametrize("condition", sorted(OFFER_CONDITIONS), ids=sorted(OFFER_CONDITIONS))
def test_canvas_offer_requires(visual_options_units, unit_matches, condition):
    assert unit_matches(visual_options_units, r"\bcanvas\b", OFFER_CONDITIONS[condition]), (
        f"the canvas offer in Visual options does not require `{condition}`"
    )


def test_canvas_offer_is_never_repeated(visual_options_units, unit_matches, negation):
    assert unit_matches(
        visual_options_units, r"\bcanvas\b|\boffer", r"\bsecond\b|\bagain\b|\brepeat\w*", negation
    ), "Visual options does not forbid a second canvas offer"


def test_visual_board_is_built_only_when_the_user_asks(visual_options_units, unit_matches):
    assert unit_matches(visual_options_units, r"\bboards?\b", r"\bonly\b|\bunless\b", ASKS), (
        "Visual options builds a visual board without the user asking"
    )


def test_auto_mode_builds_a_board_only_when_the_user_asks(visual_options_units, auto_mode_units, unit_matches):
    assert unit_matches(visual_options_units + auto_mode_units, r"\bauto\b", BOARD, ASKS), (
        "brainstorm does not limit auto mode's visual boards to when the user asks"
    )


def test_auto_mode_takes_the_direction_from_the_visual_defaults(auto_mode_units, unit_matches):
    assert unit_matches(
        auto_mode_units, r"\bvisual defaults\b|frontend-visual-defaults", r"\bdefault\b|\bdirection\b"
    ), "auto mode does not take its direction from the visual defaults"


def test_auto_mode_default_direction_applies_without_a_token_set(auto_mode_units, unit_matches):
    assert unit_matches(auto_mode_units, r"\bdefault\b", r"\bdirection\b|\bvisual\b", NO_TOKEN_SET), (
        "auto mode's default direction is not tied to a repo with no token set"
    )


def test_auto_mode_default_direction_carries_review_first_yes(auto_mode_units, unit_matches):
    assert unit_matches(auto_mode_units, r"Review first: yes", r"\bdirection\b|\bvisual\b"), (
        "auto mode's default direction does not carry `Review first: yes`"
    )


def test_default_direction_is_recorded_as_provisional(brainstorm_units, unit_matches):
    found = brainstorm_units("auto mode", "the ledger", "handoff")

    assert unit_matches(found, r"\bprovisional\b", r"\bdesign doc\b|\bdirection\b"), (
        "brainstorm does not have the design doc record the default direction as provisional"
    )
