"""run-tests records an unreadable or crashed full run as `timing unparsed`, and a parallel run's time alone.

Expected values come from spec test-time-budget, Addendum 1, Behaviour 34 and 35 and Failure 37, the
Addendum's data flow ("Full run in run-tests", step 6: an unreadable summary line goes to the history
script as `unparsed`, and the script returns `timing unparsed`), and ticket TTB-08 criteria 1, 2, 3
and 5. The run-tests report's `Suite` row offers `timing unparsed`; a run whose summary cannot be read,
a crash before any summary included, still goes to the history script; its outcome is what it would be
without the timing lines; a parallel full run green only because its failures were parallel-unsafe
tests records the parallel run's wall time alone, the serial rerun not added.

The seam is skills/run-tests/SKILL.md: sections "Process" and "Report", and the whole file for the
outcome rule, which the bundle does not place in one section. The report is a fenced block, one row
per report line.
"""

import re

TIMING_UNPARSED = r"\btiming unparsed\b"
SUITE_ROW = r"^\s*Suite\b"
UNREADABLE = r"\bunparsed\b|\bunreadable\b|cannot be read|can't be read|\bnot readable\b"
SUMMARY = r"\bsummary\b"
HISTORY_SCRIPT = r"suite-history|history script|\brecord\b"
CRASH = (
    r"\bcrash\w*"
    r"|\bno summary\b"
    r"|\bwithout (a |its )?summary\b"
    r"|\bprints no summary\b"
    r"|\bbefore (printing|it prints) (a |any |its )?summary\b"
)
HISTORY_OR_UNPARSED = r"suite-history|history script|\brecord\w*|\bunparsed\b"
OUTCOME_KEPT = r"\bnever\b|\bnot\b|\bno\b|\bnothing\b|n't|\bstill\b|\bunchanged\b|\bsame\b|\bas it would\b"
OUTCOME = r"\boutcome\b|\bgreen\b|\bgate\w*|\bfail\w*|\bverdict\b|\bbounc\w*|\bhold\w*"
PARALLEL = r"\bparallel\b"
SERIAL = r"\bserial(ly)?\b"
RERUN = r"\bre-?run"
WALL = r"\bwall\b|\bsummary\b|\bseconds\b"
ALONE = (
    r"\balone\b"
    r"|\b(not|never)\s+(be\s+)?(added|counted|included|summed)\b"
    r"|\b(not|never)\s+(add|count|include|sum)\w*"
    r"|\bwithout\s+the\s+serial\b"
    r"|\bexclud\w*"
)


def test_run_tests_report_suite_row_offers_timing_unparsed(run_tests_report_block_lines):
    rows = [
        line
        for line in run_tests_report_block_lines
        if re.search(SUITE_ROW, line) and re.search(TIMING_UNPARSED, line)
    ]

    assert rows != [], "the run-tests Report block has no `Suite` row offering `timing unparsed`"


def test_run_tests_process_sends_an_unreadable_summary_to_the_history_script(
    run_tests_section_units, unit_matches
):
    assert unit_matches(run_tests_section_units("process"), UNREADABLE, SUMMARY, HISTORY_SCRIPT), (
        "run-tests Process never sends a full run whose summary cannot be read to the history script"
    )


def test_run_tests_process_records_a_run_whose_runner_crashed_before_its_summary(
    run_tests_section_units, unit_matches
):
    assert unit_matches(run_tests_section_units("process"), CRASH, HISTORY_OR_UNPARSED), (
        "run-tests Process never records a full run whose runner crashed before printing a summary"
    )


def test_run_tests_says_an_unparsed_timing_leaves_the_outcome_unchanged(run_tests_text, sentence_matches):
    assert sentence_matches(run_tests_text, UNREADABLE, OUTCOME_KEPT, OUTCOME), (
        "run-tests never says a run whose timing is unparsed keeps the outcome it would have without it"
    )


def test_run_tests_records_the_parallel_run_wall_time_without_the_serial_rerun(
    run_tests_section_units, unit_matches
):
    assert unit_matches(run_tests_section_units("process"), PARALLEL, SERIAL, RERUN, WALL, ALONE), (
        "run-tests Process never says the wall time recorded is the parallel run's alone, the serial "
        "rerun not added"
    )
