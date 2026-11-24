"""The pytest and jest radius runs never go parallel.

Expected values come from spec test-time-budget, Behaviour 6, and ticket TTB-02 criterion 4: the
run of the new tests declares no slots, takes no worker count from `EPF3_SLOTS`, and in the pytest
stack passes no xdist `-n`. That run is the radius run in both profiles (spec rerun-radius,
Behaviour 14: a radius run is serial; ticket #156 What to build: the profiles name radius, wide and
full runs instead of focused and full; ticket RR-04 criterion 3: a radius-run row and no focused-run
row).

The seam is the Commands table of each stack profile; a radius row is one whose Step cell names the
radius run.
"""

import re

import pytest

SLOT_WORKERS = r"EPF3_SLOTS|\bepf3-slot\s+--slots\b"
XDIST_FLAG = r"(?<![\w-])(-n|--numprocesses)(\s+|=)"
RADIUS = r"\bradius\b"


@pytest.mark.parametrize("profile", ["pytest", "jest"])
def test_pytest_focused_and_jest_radius_run_commands_take_no_slots_or_slot_worker_count(
    profile, profile_command_rows, row_step
):
    radius = [row for row in profile_command_rows(profile) if re.search(RADIUS, row_step(row), re.IGNORECASE)]
    assert radius, f"the {profile} profile's Commands table has no radius-run row"

    parallel = [row for row in radius if re.search(SLOT_WORKERS, row)]

    assert parallel == [], f"a radius-run command in the {profile} profile declares slots or reads EPF3_SLOTS"


def test_pytest_focused_command_passes_no_xdist_worker_flag(python_command_rows, row_step):
    radius = [row for row in python_command_rows if re.search(RADIUS, row_step(row), re.IGNORECASE)]
    assert radius, "the pytest profile's Commands table has no radius-run row"

    parallel = [row for row in radius if re.search(XDIST_FLAG, row)]

    assert parallel == [], "a radius-run pytest command passes -n"
