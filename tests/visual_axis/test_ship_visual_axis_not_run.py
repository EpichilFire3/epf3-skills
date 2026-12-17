"""The Visual axis is `not run` with a reason: no preview command, or a declared preview that fails.

Expected values come from spec frontend-visual-suite, Failure 1 ("Given a visual change in a repo
with no preview command, when ship runs, then the audit and the visual reviewer are skipped, the
Visual line reads `not run: no Preview command`, and the merge gate is decided without the Visual
axis."), Failure 2 ("Given a declared preview command that exits, does not answer its URL within 90
seconds, or has no browser to render in, when ship runs, then the Visual axis is `not run` with the
reason and the ticket is held."), and ticket #206 criteria 10 and 11. Seam: every Markdown file
under skills/ship/.
"""

import pytest

NO_PREVIEW = "not run: no Preview command"
NOT_RUN = r"\bnot run\b"
HELD = r"\b(?:held|holds?|holding)\b"

# One case per failure cause Failure 2 names; 90 seconds is the bound it gives.
PREVIEW_FAILURES = [
    pytest.param(r"\bexit(?:s|ed|ing)?\b", id="exits"),
    pytest.param(r"\b90\s*(?:s|sec|secs|seconds?)\b", id="no_answer_within_90_seconds"),
    pytest.param(r"\bbrowser\b", id="no_browser"),
]


def test_ship_visual_line_reads_not_run_no_preview_command(ship_raw):
    assert NO_PREVIEW in ship_raw, f"ship's text never writes {NO_PREVIEW!r}"


def test_ship_decides_the_merge_gate_without_the_visual_axis_when_no_preview_command(
    ship_units, unit_matches
):
    assert unit_matches(
        ship_units,
        r"\bno preview command\b|\bwithout a preview command\b|\bno `?preview`? command\b",
        r"\b(?:merge gate|gate|merge)\b",
        r"\b(?:without|proceeds?|not held|no hold|holds? nothing|nothing is held)\b",
    ), "ship's text does not decide the merge gate without the Visual axis when there is no preview command"


@pytest.mark.parametrize("cause", PREVIEW_FAILURES)
def test_ship_names_each_preview_failure_as_not_run(ship_units, unit_matches, cause):
    assert unit_matches(ship_units, cause, rf"{NOT_RUN}|{HELD}"), (
        f"ship's text names no preview failure matching {cause!r} as not run or held"
    )


def test_ship_holds_the_ticket_when_a_declared_preview_fails(ship_units, unit_matches):
    assert unit_matches(ship_units, r"\bpreview\b", NOT_RUN, HELD), (
        "ship's text does not hold the ticket when a declared preview fails"
    )
