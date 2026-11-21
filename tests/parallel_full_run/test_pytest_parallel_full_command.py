"""The pytest full command: xdist workers from EPF3_SLOTS, N slots declared, never `-n auto`.

Expected values come from spec test-time-budget, Behaviour 2 and the technical constraint on the
worker count, and ticket TTB-02 criterion 2. When the plugin is available, the full run is a heavy
command that declares N slots, and pytest is told to use the worker count the slot wrapper hands it
(`-n <workers>`), which the wrapper sets in `EPF3_SLOTS`. The wrapper declares slots as
`epf3-slot [--slots N] -- <command>`. The worker count never comes from the runner's own automatic
setting, which rules out `-n auto`.

The seam is the Commands table of skills/implement-tests/profiles/python-pytest.md, one row per
command.
"""

import re

XDIST_WORKERS = r"(?<![\w-])(-n|--numprocesses)(\s+|=)[\"']?\$?\{?EPF3_SLOTS\b"
DECLARES_SLOTS = r"\bepf3-slot\s+--slots\b"
XDIST_AUTO = r"(?<![\w-])(-n|--numprocesses)(\s+|=)[\"']?auto\b"
NEGATION = r"\bnot\b|\bnever\b|\bno\b|n't"


def test_pytest_full_command_sets_xdist_workers_from_epf3_slots(python_command_rows, unit_matches):
    assert unit_matches(python_command_rows, XDIST_WORKERS), (
        "no row of the pytest profile's Commands table runs pytest with -n set from EPF3_SLOTS"
    )


def test_pytest_xdist_full_command_declares_slots(python_command_rows):
    parallel = [row for row in python_command_rows if re.search(XDIST_WORKERS, row, re.IGNORECASE)]
    assert parallel, "no row of the pytest profile's Commands table sets -n from EPF3_SLOTS"

    undeclared = [row for row in parallel if not re.search(DECLARES_SLOTS, row, re.IGNORECASE)]

    assert undeclared == [], "a pytest command with -n from EPF3_SLOTS does not declare N slots"


def test_pytest_full_command_never_uses_xdist_auto(python_command_rows):
    auto = [
        row
        for row in python_command_rows
        if re.search(XDIST_AUTO, row, re.IGNORECASE) and not re.search(NEGATION, row, re.IGNORECASE)
    ]

    assert auto == [], "a pytest command takes its worker count from -n auto instead of the slots"
