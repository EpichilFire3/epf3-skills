"""Focused runs never go parallel, in either stack.

Expected values come from spec test-time-budget, Behaviour 6, and ticket TTB-02 criterion 4.
Focused runs never go parallel: a focused command declares no slots, takes no worker count from
`EPF3_SLOTS`, and in the pytest stack passes no xdist `-n`.

The seam is the Commands table of each stack profile; a focused row is one whose Step cell names
the focused run (ledger, Ruling on row names).
"""

import re

import pytest

SLOT_WORKERS = r"EPF3_SLOTS|\bepf3-slot\s+--slots\b"
XDIST_FLAG = r"(?<![\w-])(-n|--numprocesses)(\s+|=)"
FOCUSED = r"\bfocus"


# The jest profile retired its focused row for a radius-run row (spec rerun-radius, ticket RR-04
# criterion 3: "it has a radius-run row and no focused-run row"). A radius run is serial (Behaviour
# 14), so the jest case reads the radius row, the run that replaced the focused one.
SERIAL_STEP = {"pytest": FOCUSED, "jest": r"\bradius\b"}


@pytest.mark.parametrize("profile", ["pytest", "jest"])
def test_focused_command_takes_no_slots_or_slot_worker_count(profile, profile_command_rows, row_step):
    focused = [
        row for row in profile_command_rows(profile) if re.search(SERIAL_STEP[profile], row_step(row), re.IGNORECASE)
    ]
    assert focused, f"the {profile} profile's Commands table has no row for its focused or radius run"

    parallel = [row for row in focused if re.search(SLOT_WORKERS, row)]

    assert parallel == [], f"a focused command in the {profile} profile declares slots or reads EPF3_SLOTS"


def test_pytest_focused_command_passes_no_xdist_worker_flag(python_command_rows, row_step):
    focused = [row for row in python_command_rows if re.search(FOCUSED, row_step(row), re.IGNORECASE)]
    assert focused, "the pytest profile's Commands table has no focused row"

    parallel = [row for row in focused if re.search(XDIST_FLAG, row)]

    assert parallel == [], "a focused pytest command passes -n"
