"""A parallel full run's failures are rerun serially, and the rerun decides each one's path.

Expected values come from spec test-time-budget, Behaviour 8 and Failure 29, and ticket TTB-03
criteria 1 and 4. When a parallel full run has failures, run-tests reruns only the failing tests,
serially. A test that passes on the rerun is a parallel-unsafe test; a test that fails on the rerun
too goes down the ordinary failure path (triage, as for any failure). A parallel failure that also
fails when rerun serially is an ordinary failure: it is not a parallel-unsafe test and gets no
`HARNESS` verdict from this path.

The seam is skills/run-tests/SKILL.md: section "Process", and the whole file for the F29 negative.
"""

import re

PARALLEL_UNSAFE = r"\bparallel[- ]unsafe\b"
RERUN = r"\bre-?run\w*"
SERIAL = r"\bserial(ly)?\b"
RERUN_OR_SERIAL = r"\bre-?run\w*|\bserial(ly)?\b"
ONLY = r"\bonly\b"
FAIL = r"\bfail\w*"
PASS = r"\bpass(es|ed|ing)?\b"
TRIAGE = r"\btriag\w*|\bordinary failure"

# The verdict as the spec writes it, in capitals; lowercase "harness" is the test harness.
HARNESS_OR_UNSAFE = r"\bHARNESS\b|(?i:\bparallel[- ]unsafe\b)"
# A test that fails the serial rerun as well as the parallel run.
RERUN_FAILURE = (
    r"\bfail\w*\b[^.;]{0,40}\b(again|too)\b"
    r"|\balso\s+fail\w*"
    r"|\bstill\s+fail\w*"
    r"|\bfail\w*\s+(on|in|during|at)\s+the\s+(serial\s+)?re-?run\w*"
    r"|\bfail\w*\s+(when|if)\s+re-?run\w*"
    r"|\bfail\w*\s+serially\b"
)
NEGATION = r"\bnot\b|\bnever\b|\bno\b|\bnothing\b|\bnor\b|n't"


def test_process_reruns_only_the_failing_tests_serially(run_tests_process_text, sentence_matches):
    assert sentence_matches(run_tests_process_text, RERUN, SERIAL, ONLY, FAIL), (
        "run-tests Process does not rerun only the failing tests of a parallel full run, serially"
    )


def test_process_names_a_test_passing_the_serial_rerun_parallel_unsafe(run_tests_section_units, unit_matches):
    assert unit_matches(run_tests_section_units("process"), PARALLEL_UNSAFE, PASS, RERUN_OR_SERIAL), (
        "run-tests Process does not name a test that passes the serial rerun a parallel-unsafe test"
    )


def test_process_sends_a_test_failing_the_serial_rerun_to_triage(run_tests_section_units, unit_matches):
    assert unit_matches(run_tests_section_units("process"), PARALLEL_UNSAFE, RERUN_OR_SERIAL, TRIAGE), (
        "run-tests Process does not send a test that fails the serial rerun too down the ordinary "
        "failure path to triage"
    )


def test_no_harness_verdict_for_a_test_that_fails_the_serial_rerun(run_tests_sentences):
    harness_for_rerun_failure = [
        sentence
        for sentence in run_tests_sentences
        if re.search(HARNESS_OR_UNSAFE, sentence)
        and re.search(RERUN_FAILURE, sentence, re.IGNORECASE)
        and not re.search(NEGATION, sentence, re.IGNORECASE)
        and not re.search(TRIAGE, sentence, re.IGNORECASE)
    ]

    assert harness_for_rerun_failure == [], (
        "run-tests gives a HARNESS verdict or the parallel-unsafe label to a test that fails the "
        "serial rerun too"
    )
