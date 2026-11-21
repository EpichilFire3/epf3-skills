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


def test_every_pytest_full_run_row_asks_for_the_25_slowest_durations(python_full_run_rows):
    assert ["--durations=25" in row for row in python_full_run_rows] == [True, True], python_full_run_rows


def test_jest_full_run_row_writes_a_json_report(jest_full_run_rows):
    assert [all(re.search(p, row) for p in JSON_REPORT) for row in jest_full_run_rows] == [True], (
        jest_full_run_rows
    )


def test_jest_slowest_files_come_from_the_history_script(
    jest_profile_units, run_tests_section_units, unit_matches
):
    found = jest_profile_units + run_tests_section_units("process")

    assert unit_matches(found, SLOWEST_COMMAND), (
        "neither the jest profile nor run-tests Process runs `suite-history.py slowest` on the full run's report"
    )
