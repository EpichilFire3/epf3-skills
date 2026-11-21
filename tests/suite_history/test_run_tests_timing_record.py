"""run-tests records every full run: the 25 slowest tests, the history line, the report line, no gate.

Expected values come from spec test-time-budget, Behaviour 11, 12, 13, 14 and Failure 30, and ticket
TTB-04 criteria 1, 2, 3, 4 and 7. Every full run writes its 25 slowest tests to the ticket's ledger
and appends a line to the suite history through the history script, which run-tests calls; the
run-tests report always shows the test count change or `no baseline`, and the growth flag when it
applies; none of these lines changes a run's outcome.

The seam is skills/run-tests/SKILL.md: sections "Ledger", "Process" and "Report", and the whole file
for the outcome rule, which the bundle does not place in one section.
"""

SLOWEST = r"\bslowest\b"
TWENTY_FIVE = r"\b25\b"
HISTORY_SCRIPT = r"suite-history(\.py)?"
REPORT_LINE = r"\bgrowth\b|suite-history|suite history|no baseline"
TIMING_LINE = r"\bgrowth\b|\btiming\b|test count"
NEGATION = r"\bnever\b|\bnot\b|\bno\b|\bnothing\b|n't"
OUTCOME = r"\boutcome\b|\bgreen\b|\bgate\w*|\bfail\w*|\bverdict\b|\bbounc\w*|\bhold\w*"


def test_run_tests_ledger_holds_the_25_slowest_tests(run_tests_section_units, unit_matches):
    assert unit_matches(run_tests_section_units("ledger"), TWENTY_FIVE, SLOWEST), (
        "the run-tests Ledger section has no line for the full run's 25 slowest tests"
    )


def test_run_tests_process_records_the_full_run_with_the_history_script(
    run_tests_process_text, sentence_matches
):
    assert sentence_matches(run_tests_process_text, HISTORY_SCRIPT, r"\brecord\b"), (
        "run-tests Process does not run `suite-history.py record` after the full run"
    )


def test_run_tests_report_carries_the_suite_history_line(run_tests_section_units, unit_matches):
    assert unit_matches(run_tests_section_units("report"), REPORT_LINE), (
        "the run-tests Report section carries no growth line, test count change or `no baseline`"
    )


def test_run_tests_says_timing_lines_never_change_the_outcome(run_tests_text, sentence_matches):
    assert sentence_matches(run_tests_text, TIMING_LINE, NEGATION, OUTCOME), (
        "run-tests never says the growth flag and the test count change leave the run's outcome alone"
    )
