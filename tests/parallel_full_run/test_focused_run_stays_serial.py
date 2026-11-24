"""Focused runs never go parallel, in either stack.

Expected values come from spec test-time-budget, Behaviour 6, and ticket TTB-02 criterion 4.
Focused runs never go parallel: a focused command declares no slots, takes no worker count from
`EPF3_SLOTS`, and in the pytest stack passes no xdist `-n`.

The seam is the Commands table of each stack profile; the focused run is now the radius run (ticket
#156 What to build: the profiles name radius, wide and full runs instead of focused and full; spec
rerun-radius B14: a radius run is serial). A radius row is one whose Step cell names the radius run.
"""

import re

import pytest

SLOT_WORKERS = r"EPF3_SLOTS|\bepf3-slot\s+--slots\b"
XDIST_FLAG = r"(?<![\w-])(-n|--numprocesses)(\s+|=)"
FOCUSED = r"\bradius\b"


@pytest.mark.parametrize("profile", ["pytest", "jest"])
def test_focused_command_takes_no_slots_or_slot_worker_count(profile, profile_command_rows, row_step):
    focused = [row for row in profile_command_rows(profile) if re.search(FOCUSED, row_step(row), re.IGNORECASE)]
    assert focused, f"the {profile} profile's Commands table has no focused row"

    parallel = [row for row in focused if re.search(SLOT_WORKERS, row)]

    assert parallel == [], f"a focused command in the {profile} profile declares slots or reads EPF3_SLOTS"


def test_pytest_focused_command_passes_no_xdist_worker_flag(python_command_rows, row_step):
    focused = [row for row in python_command_rows if re.search(FOCUSED, row_step(row), re.IGNORECASE)]
    assert focused, "the pytest profile's Commands table has no focused row"

    parallel = [row for row in focused if re.search(XDIST_FLAG, row)]

    assert parallel == [], "a focused pytest command passes -n"
