"""run-tests reports the ticket's new-test time beside the growth line; it never changes an outcome.

Expected values come from spec test-time-budget, Behaviour 16 and Failure 30, data flow "Full run in
run-tests" step 7 and "Focused run to new-test time" step 3, Addendum 1, and ticket TTB-05 criteria 1,
2 and 3. The new-test time is summed by `suite-history.py newtime` over the ticket's own test files in
the focused run's durations; it goes to the ticket's ledger and to the run-tests report, beside the
growth line; it never changes a run's outcome; ship carries none.

The seams are skills/run-tests/SKILL.md, sections "Ledger", "Process" and "Report" and the whole file
for the outcome rule, and skills/ship/SKILL.md, section "Report". The report is a fenced block, one row
per report line. The growth line is the `Suite` row, which `record` prints, or a row naming growth;
"beside" is the same row or the next one (ledger, Rulings).
"""

import importlib.util
import re
from pathlib import Path

_READER_PATH = Path(__file__).resolve().parents[1] / "parallel_full_run" / "conftest.py"
_reader_spec = importlib.util.spec_from_file_location("new_test_time_markdown_reader", _READER_PATH)
reader = importlib.util.module_from_spec(_reader_spec)
_reader_spec.loader.exec_module(reader)

NEW_TEST_TIME = r"new-test time"
NEWTIME = r"\bnewtime\b"
# A report row is "a label then a template"; the label wording is open, so a row counts by its
# `New-test` label or by its reference to the history script's new-test line (`newtime`).
NEW_TEST_ROW = r"\bnew-test\b|\bnewtime\b"
OWN_FILES = r"--files\b"
FOCUSED = r"\bfocus"
GROWTH_ROW = r"(?i:\bgrowth\b)|^\s*Suite\b"
NEGATION = r"\bnever\b|\bnot\b|\bno\b|\bnothing\b|n't"
OUTCOME = r"\boutcome\b|\bgreen\b|\bgate\w*|\bfail\w*|\bverdict\b|\bbounc\w*|\bhold\w*"


def report_block_lines(run_tests_text):
    """The lines inside the fenced blocks of run-tests' Report section, fence markers left out."""
    lines = reader.read_section(run_tests_text, "report").splitlines()
    flags = reader._fence_flags(lines)
    return [
        line
        for line, fenced in zip(lines, flags)
        if fenced and not line.strip().startswith(("```", "~~~"))
    ]


def test_run_tests_report_has_a_new_test_time_row(run_tests_text):
    rows = [line for line in report_block_lines(run_tests_text) if re.search(NEW_TEST_ROW, line, re.IGNORECASE)]

    assert rows != [], "the run-tests Report block has no new-test time row"


def test_new_test_time_row_sits_beside_the_growth_line(run_tests_text):
    lines = report_block_lines(run_tests_text)
    new_rows = [index for index, line in enumerate(lines) if re.search(NEW_TEST_ROW, line, re.IGNORECASE)]
    growth_rows = [index for index, line in enumerate(lines) if re.search(GROWTH_ROW, line)]

    beside = [(new, growth) for new in new_rows for growth in growth_rows if abs(new - growth) <= 1]

    assert beside != [], (
        f"no new-test time row sits beside the growth line: new-test rows {new_rows}, growth rows {growth_rows}"
    )


def test_run_tests_ledger_holds_the_new_test_time(run_tests_section_units, unit_matches):
    assert unit_matches(run_tests_section_units("ledger"), NEW_TEST_TIME), (
        "the run-tests Ledger section never names the new-test time"
    )


def test_run_tests_process_runs_newtime_over_the_own_files(run_tests_section_units, unit_matches):
    assert unit_matches(run_tests_section_units("process"), NEWTIME, OWN_FILES), (
        "run-tests Process never runs `suite-history.py newtime` with `--files`"
    )


def test_run_tests_process_takes_new_test_time_from_the_focused_run(run_tests_section_units, unit_matches):
    assert unit_matches(run_tests_section_units("process"), NEWTIME, FOCUSED), (
        "run-tests Process never feeds `newtime` the focused run's durations"
    )


def test_run_tests_says_new_test_time_never_changes_the_outcome(run_tests_text, sentence_matches):
    assert sentence_matches(run_tests_text, NEW_TEST_TIME, NEGATION, OUTCOME), (
        "run-tests never says the new-test time leaves the run's outcome alone"
    )


def test_ship_report_carries_no_new_test_time(ship_section_units):
    report = ship_section_units("report")
    assert report != [], "ship's SKILL.md has no Report section to read"

    rows = [unit for unit in report if re.search(NEW_TEST_TIME, unit, re.IGNORECASE)]

    assert rows == [], "ship's Report section carries a new-test time, which is run-tests' alone"
