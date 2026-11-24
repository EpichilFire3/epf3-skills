"""The radius-run row of the jest and vitest profile's Commands table.

Expected values come from spec rerun-radius, Behaviour 13 (for jest and vitest repos the selector is
the runner's own related-test selection, `jest --findRelatedTests <files>`, `vitest related <files>
--run`), and ticket RR-04: the stack profile carries it as the radius-run row (What to build), and
the profile, read for commands, has a radius-run row and no focused-run row (criterion 3).

The seam is the table in section "Commands, run by the orchestrator, never by the author" of
skills/implement-tests/profiles/typescript-jest.md, columns Step, Command, If absent (ledger 154,
Bundle, Seams). A radius-run row is a row whose Step cell names "radius"; a focused-run row is one
whose Step cell names the focused run, as in tests/parallel_full_run/test_focused_run_stays_serial.py.
The related-test command is read from the row's cells other than Step.
"""

import re

import pytest

RADIUS_STEP = r"\bradius\b"
FOCUSED_STEP = r"\bfocus"

RELATED_COMMANDS = [
    pytest.param(r"\bjest\b.*(?<![\w-])--findRelatedTests(?![\w-])", id="jest"),
    pytest.param(r"\bvitest related\b.*(?<![\w-])--run(?![\w-])", id="vitest"),
]

JEST_PROFILE = pytest.mark.parametrize("profile_rows", ["typescript-jest"], indirect=True, ids=["typescript-jest"])


def _radius_rows(rows):
    return [row for row in rows if row and re.search(RADIUS_STEP, row[0], re.IGNORECASE)]


@JEST_PROFILE
def test_jest_profile_has_one_radius_run_row(profile_rows):
    steps = [row[0] for row in _radius_rows(profile_rows)]

    assert len(steps) == 1, f"the jest profile's Commands table has radius-run rows {steps!r}, not exactly one"


@JEST_PROFILE
@pytest.mark.parametrize("command", RELATED_COMMANDS)
def test_radius_run_row_carries_the_runners_related_tests_command(profile_rows, command):
    carrying = [re.search(command, " | ".join(row[1:])) is not None for row in _radius_rows(profile_rows)]

    assert carrying == [True], (
        f"the jest profile's radius-run rows {_radius_rows(profile_rows)!r} do not carry {command!r} in one row"
    )


@JEST_PROFILE
def test_jest_profile_has_no_focused_run_row(profile_rows):
    focused = [row[0] for row in profile_rows if row and re.search(FOCUSED_STEP, row[0], re.IGNORECASE)]

    assert focused == [], f"the jest profile's Commands table still has focused-run rows {focused!r}"
