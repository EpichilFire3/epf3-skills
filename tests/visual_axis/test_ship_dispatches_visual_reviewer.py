"""Ship dispatches the Standards axis, the Spec axis and the visual reviewer at once, and routes the
visual reviewer's findings as advisory.

Expected values come from spec frontend-visual-suite, Behaviour 10 ("it dispatches the Standards
axis, the Spec axis and the visual reviewer at once. The visual reviewer's payload is the Standards
and Spec payload's lines with Axis `Visual`, plus `Audit:` (the audit report) and `Design doc:`."),
Behaviour 13 ("Every finding is advisory: it starts no review fix wave and gets no re-review. The
visual reviewer runs once per ship run."), and ticket #206 criteria 2 and 6. Seams: every Markdown
file under skills/ship/; skills/ship/reviewer-prompt.md for the payload.
"""

import re

import pytest

VISUAL_REVIEWER = r"\bvisual[- ]reviewer\b|VISUAL REVIEW"
NEGATION = r"\b(?:no|not|never|without|nor)\b"

# The payload markers Behaviour 10 quotes: Axis `Visual`, `Audit:` and `Design doc:`.
PAYLOAD_MARKERS = [
    pytest.param(r"\bAxis\b[^|]{0,40}?\bVisual\b", id="axis_visual"),
    pytest.param(r"(?<![\w-])Audit:", id="audit"),
    pytest.param(r"(?<![\w-])Design doc:", id="design_doc"),
]


SIMULTANEOUS = (
    r"\bat once\b|\bat the same time\b|\bin parallel\b|\bparallel\b|\btogether\b"
    r"|\bone message\b|\bsame message\b|\bsimultaneous\w*|\bconcurrent\w*"
)
# The visual reviewer may be named by the unit or by the heading of the section the unit sits in.
VISUAL_REVIEWER_OR_AXIS = VISUAL_REVIEWER + r"|(?-i:\bVisual axis\b)"


def with_headings(found):
    """Each unit with the nearest heading above it in front, so a section's title counts as naming."""
    heading = ""
    out = []
    for unit in found:
        if unit.startswith("#"):
            heading = unit
            out.append(unit)
        else:
            out.append(f"{heading} {unit}")
    return out


def test_ship_dispatches_standards_spec_and_visual_reviewer_at_once(ship_units, unit_matches):
    assert unit_matches(
        with_headings(ship_units),
        r"(?-i:\bStandards\b)",
        r"(?-i:\bSpec\b)",
        VISUAL_REVIEWER_OR_AXIS,
        SIMULTANEOUS,
    ), "ship's text does not dispatch the Standards axis, the Spec axis and the visual reviewer at once"


@pytest.mark.parametrize("marker", PAYLOAD_MARKERS)
def test_visual_reviewer_payload_carries_the_marker(reviewer_prompt_units, marker):
    assert any(re.search(marker, unit) for unit in reviewer_prompt_units), (
        f"skills/ship/reviewer-prompt.md carries no payload line matching {marker!r}"
    )


def test_ship_routes_visual_reviewer_findings_as_advisory(ship_units, unit_matches):
    assert unit_matches(ship_units, VISUAL_REVIEWER, r"\badvisory\b"), (
        "ship's text does not route the visual reviewer's findings as advisory"
    )


def test_ship_starts_no_review_fix_wave_for_visual_reviewer_findings(ship_units, unit_matches):
    assert unit_matches(ship_units, VISUAL_REVIEWER, r"\bfix waves?\b", NEGATION), (
        "ship's text does not say the visual reviewer's findings start no review fix wave"
    )


def test_ship_gives_visual_reviewer_findings_no_re_review(ship_units, unit_matches):
    assert unit_matches(ship_units, VISUAL_REVIEWER, r"\bre-?reviews?\b", NEGATION), (
        "ship's text does not say the visual reviewer's findings get no re-review"
    )


def test_ship_runs_the_visual_reviewer_once_per_ship_run(ship_units, unit_matches):
    assert unit_matches(ship_units, VISUAL_REVIEWER, r"\bonce\b"), (
        "ship's text does not run the visual reviewer once per ship run"
    )
