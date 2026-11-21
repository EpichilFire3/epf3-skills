"""The stack profiles' full runs produce the 25 slowest tests.

Expected values come from spec test-time-budget, Behaviour 11, and ticket TTB-04 criterion 1. For
pytest the 25 slowest are the output of `--durations=25`; for jest they are the 25 slowest test files
by their per-file times, which the history script's `slowest` subcommand reads from a jest
`--json --outputFile` report (ledger, Bundle, Signatures).

The seams are the Commands tables of skills/implement-tests/profiles/python-pytest.md (two "full run,
for `run-tests` and `ship`" rows) and skills/implement-tests/profiles/typescript-jest.md (one such
row), and run-tests' Process section, where the full run is defined.
"""

import re

JSON_REPORT = (r"--json\b", r"--outputFile\b")
SLOWEST_COMMAND = r"suite-history(\.py)?\s+slowest\b"


def test_every_pytest_full_run_row_asks_for_the_25_slowest_durations(python_full_run_rows, python_commands_units):
    # The spec names what a full run writes, not which cell carries the flag: the seam is the whole
    # Commands section (ledger, Bundle, Seams). The two full run rows must still be there to speak for.
    assert len(python_full_run_rows) == 2, python_full_run_rows
    assert any("--durations=25" in unit for unit in python_commands_units), (
        "no unit of python-pytest.md's Commands section carries `--durations=25`"
    )


def test_jest_full_run_row_writes_a_json_report(jest_full_run_rows, jest_commands_units, unit_matches):
    # The spec names no flag and no cell: the seam is the whole Commands section (ledger, Bundle, Seams).
    assert len(jest_full_run_rows) == 1, jest_full_run_rows
    assert unit_matches(jest_commands_units, *JSON_REPORT), (
        "no unit of typescript-jest.md's Commands section carries both `--json` and `--outputFile`"
    )


def test_jest_slowest_files_come_from_the_history_script(
    jest_profile_units, run_tests_section_units, unit_matches
):
    found = jest_profile_units + run_tests_section_units("process")

    assert unit_matches(found, SLOWEST_COMMAND), (
        "neither the jest profile nor run-tests Process runs `suite-history.py slowest` on the full run's report"
    )
