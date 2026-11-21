"""The jest full command: workers capped at EPF3_SLOTS, N slots declared, no plugin check.

Expected values come from spec test-time-budget, Behaviour 3 and the technical constraint on the
worker count, and ticket TTB-02 criterion 3. The jest stack's full run is always a heavy command that
declares N slots, with its worker cap set to the worker count the slot wrapper hands it
(`--maxWorkers=<workers>`), which the wrapper sets in `EPF3_SLOTS`. Jest needs no plugin check,
because its workers are built in.

The seam is the Commands table of skills/implement-tests/profiles/typescript-jest.md.
"""

import re

JEST_WORKERS = r"--maxWorkers(\s+|=)[\"']?\$?\{?EPF3_SLOTS\b"
DECLARES_SLOTS = r"\bepf3-slot\s+--slots\b"
XDIST_OR_PLUGIN = r"\bxdist\b|\bplugin\b"
NEGATION = r"\bnot\b|\bnever\b|\bno\b|n't"


def test_jest_full_command_caps_workers_at_epf3_slots(jest_command_rows, unit_matches):
    assert unit_matches(jest_command_rows, JEST_WORKERS), (
        "no row of the jest profile's Commands table sets --maxWorkers from EPF3_SLOTS"
    )


def test_jest_capped_full_command_declares_slots(jest_command_rows):
    capped = [row for row in jest_command_rows if re.search(JEST_WORKERS, row, re.IGNORECASE)]
    assert capped, "no row of the jest profile's Commands table sets --maxWorkers from EPF3_SLOTS"

    undeclared = [row for row in capped if not re.search(DECLARES_SLOTS, row, re.IGNORECASE)]

    assert undeclared == [], "a jest command with --maxWorkers from EPF3_SLOTS does not declare N slots"


def test_jest_commands_carry_no_plugin_check(jest_command_rows):
    checks = [
        row
        for row in jest_command_rows
        if re.search(XDIST_OR_PLUGIN, row, re.IGNORECASE) and not re.search(NEGATION, row, re.IGNORECASE)
    ]

    assert checks == [], "the jest profile's Commands table carries a plugin check"
