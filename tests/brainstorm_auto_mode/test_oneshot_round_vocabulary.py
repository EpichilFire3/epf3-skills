"""One-shot's design and spec stages say rounds and auto mode; its build stage keeps its waves.

Expected values come from spec brainstorm-autopilot, Behaviour 27 and its technical constraint
"Rules out: 'autopilot' in brainstorm's or one-shot's design-stage text, and 'wave' for a brainstorm
round", and ticket BA-01 criterion 8: in one-shot's design and spec stages "autopilot" does not
appear; design rounds are called rounds, not waves; the spec stage's "take each one back through a
design wave" reads "design round"; the decision marker is `[round <n>, auto]`; the build stage's
waves keep their name.

Seams: skills/one-shot/SKILL.md, sections "Stage 1: design, brainstorm in auto mode", "Stage 2: spec"
and "Stage 4: build".
"""

import pytest


@pytest.mark.parametrize("stage", [pytest.param("design", id="design"), pytest.param("spec", id="spec")])
def test_stage_never_says_autopilot(oneshot_stage_units, matching, stage):
    assert matching(oneshot_stage_units(stage), r"autopilot") == []


def test_design_stage_calls_rounds_not_waves(design_units, matching):
    assert matching(design_units, r"\bwaves?\b") == []


def test_design_stage_marks_decisions_round_auto(design_units, matching):
    # Behaviour 25: the design stage follows brainstorm by reference; the `[round <n>, auto]` marker
    # is pinned in brainstorm's Auto mode section, so here only a stale marker form is refused.
    assert matching(design_units, r"\[round [^\]]*(autopilot|wave)") == []
    assert matching(design_units, r"\[wave\b") == []


def test_spec_stage_takes_questions_back_through_a_design_round(oneshot_stage_units, matching):
    assert matching(oneshot_stage_units("spec"), r"\bdesign round\b") != []


def test_spec_stage_no_longer_says_design_wave(oneshot_stage_units, matching):
    assert matching(oneshot_stage_units("spec"), r"\bdesign waves?\b") == []


def test_build_stage_keeps_its_waves(oneshot_stage_units, matching):
    assert matching(oneshot_stage_units("build"), r"\bwaves?\b") != []
