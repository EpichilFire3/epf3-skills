"""The pytest focused run and the jest radius run never go parallel.

Expected values come from spec test-time-budget, Behaviour 6, and ticket TTB-02 criterion 4: a
focused command declares no slots, takes no worker count from `EPF3_SLOTS`, and in the pytest stack
passes no xdist `-n`. In the jest profile the serial run is the radius run (spec rerun-radius,
Behaviour 14: a radius run is serial; ticket RR-04 criterion 3: a radius-run row and no focused-run
row).

The seam is the Commands table of each stack profile; a focused row is one whose Step cell names
the focused run (ledger, Ruling on row names), a radius-run row one whose Step cell names the radius
run.
"""

import re

import pytest

SLOT_WORKERS = r"EPF3_SLOTS|\bepf3-slot\s+--slots\b"
XDIST_FLAG = r"(?<![\w-])(-n|--numprocesses)(\s+|=)"
FOCUSED = r"\bfocus"

SERIAL_RUN = {"pytest": ("focused", FOCUSED), "jest": ("radius-run", r"\bradius\b")}


@pytest.mark.parametrize("profile", ["pytest", "jest"])
def test_pytest_focused_and_jest_radius_run_commands_take_no_slots_or_slot_worker_count(
    profile, profile_command_rows, row_step
):
    run, step = SERIAL_RUN[profile]
    serial_rows = [row for row in profile_command_rows(profile) if re.search(step, row_step(row), re.IGNORECASE)]
    assert serial_rows, f"the {profile} profile's Commands table has no {run} row"

    parallel = [row for row in serial_rows if re.search(SLOT_WORKERS, row)]

    assert parallel == [], f"a {run} command in the {profile} profile declares slots or reads EPF3_SLOTS"


def test_pytest_focused_command_passes_no_xdist_worker_flag(python_command_rows, row_step):
    focused = [row for row in python_command_rows if re.search(FOCUSED, row_step(row), re.IGNORECASE)]
    assert focused, "the pytest profile's Commands table has no focused row"

    parallel = [row for row in focused if re.search(XDIST_FLAG, row)]

    assert parallel == [], "a focused pytest command passes -n"
