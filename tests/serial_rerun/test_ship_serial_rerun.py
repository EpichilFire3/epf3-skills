"""ship's own full run after a fix wave applies the serial rerun to its failures, as run-tests does.

Expected values come from spec test-time-budget, data flow "Full run in ship after a fix wave" step 2
("Steps 2 to 6 of the full run path apply unchanged, with ship writing to its own ledger"), data flow
"Full run in run-tests" step 5 ("Failures, if any: only the failing tests are rerun, serially. Those
that pass become parallel-unsafe tests with a `HARNESS` verdict in the ledger; those that fail go to
triage as today"), Failure 29, and the epic orchestrator's ruling for ticket TTB-03: in ship, a
parallel-unsafe test gets HARNESS, is named in ship's report and does not fail the ticket; a test
still failing takes ship's ordinary failure path.

The seam is skills/ship/SKILL.md: section "Process" (steps "Verify, fresh." and "The breaker."),
section "Report", and the whole file for the ledger and the F29 negative.
"""

import re

PARALLEL_UNSAFE = r"\bparallel[- ]unsafe\b"
RERUN = r"\bre-?run\w*"
SERIAL = r"\bserial(ly)?\b"
RERUN_OR_SERIAL = r"\bre-?run\w*|\bserial(ly)?\b"
ONLY = r"\bonly\b"
FAIL = r"\bfail\w*"
PASS = r"\bpass(es|ed|ing)?\b"
LEDGER = r"\bledger\b"
TICKET = r"\bticket\b"
NOT_FAILED = r"\b(not|never|no|nor|without)\b(\s+\w+){0,2}\s+fail\w*|n't\s+fail\w*"
ORDINARY = r"\bordinary\b|\btriag\w*|\bas today\b"

# Case-sensitive patterns: the verdict as the spec writes it, in capitals; lowercase "harness" is the
# test harness.
HARNESS = r"\bHARNESS\b"
PARALLEL_UNSAFE_ANY_CASE = r"(?i:\bparallel[- ]unsafe\b)"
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
RED_SUITE = r"\bred\b|\bsuite\s+(is\s+)?(red|failing|failed)\b"
RUN_TESTS = r"\brun-tests\b"
STILL_FAILS = RERUN_FAILURE + r"|\bthose\s+that\s+fail\w*|\bremain\w*\s+(red|failing|failed)\b"
NEGATION =r"\bnot\b|\bnever\b|\bno\b|\bnothing\b|\bnor\b|n't"


def test_ship_process_reruns_only_the_failing_tests_of_its_full_run_serially(ship_section_units, unit_matches):
    assert unit_matches(ship_section_units("process"), RERUN, SERIAL, ONLY, FAIL), (
        "ship Process does not rerun only the failing tests of its own full run, serially"
    )


def test_ship_process_names_a_test_passing_the_serial_rerun_parallel_unsafe(ship_section_units, unit_matches):
    assert unit_matches(ship_section_units("process"), PARALLEL_UNSAFE, PASS, RERUN_OR_SERIAL), (
        "ship Process does not name a test that passes the serial rerun a parallel-unsafe test"
    )


def test_ship_gives_a_parallel_unsafe_test_a_harness_verdict(ship_section_units, unit_matches):
    assert unit_matches(ship_section_units("process"), PARALLEL_UNSAFE_ANY_CASE, HARNESS, flags=0), (
        "ship Process gives a parallel-unsafe test no HARNESS verdict"
    )


def test_ship_writes_parallel_unsafe_tests_to_its_own_ledger(ship_units, unit_matches):
    assert unit_matches(ship_units, PARALLEL_UNSAFE, LEDGER), (
        "ship never writes a parallel-unsafe test to its own ledger"
    )


def test_ship_report_names_parallel_unsafe_tests(ship_section_units, unit_matches):
    assert unit_matches(ship_section_units("report"), PARALLEL_UNSAFE), (
        "the ship Report section does not name parallel-unsafe tests"
    )


def test_ship_does_not_fail_the_ticket_for_a_parallel_unsafe_test(ship_section_units, unit_matches):
    assert unit_matches(ship_section_units("process"), PARALLEL_UNSAFE, NOT_FAILED, TICKET), (
        "ship Process never says the ticket is not failed for a parallel-unsafe test"
    )


def test_ship_sends_a_test_failing_the_serial_rerun_down_its_ordinary_failure_path(
    ship_section_units, unit_matches
):
    # Ship does no triage of its own: its ordinary failure path is the red suite going back to run-tests
    # (`Next: /run-tests <n>`), which triages. Either route is accepted: the ordinary/triage wording, the
    # red-suite route in the rerun's own unit, or a unit about the serial rerun's still-failing tests read
    # with a unit sending the red suite back to run-tests.
    process = ship_section_units("process")
    in_one_unit = unit_matches(process, RERUN_OR_SERIAL, FAIL, ORDINARY) or unit_matches(
        process, RERUN_OR_SERIAL, FAIL, RED_SUITE, RUN_TESTS
    )
    across_units = unit_matches(process, RERUN_OR_SERIAL, STILL_FAILS) and unit_matches(
        process, RED_SUITE, RUN_TESTS
    )

    assert in_one_unit or across_units, (
        "ship Process does not send a test that fails the serial rerun too down its ordinary failure "
        "path: neither the ordinary route nor the red suite going back to run-tests"
    )


def test_ship_gives_no_harness_verdict_to_a_test_failing_the_serial_rerun(ship_sentences):
    harness_for_rerun_failure = [
        sentence
        for sentence in ship_sentences
        if re.search(HARNESS_OR_UNSAFE, sentence)
        and re.search(RERUN_FAILURE, sentence, re.IGNORECASE)
        and not re.search(NEGATION, sentence, re.IGNORECASE)
        and not re.search(ORDINARY, sentence, re.IGNORECASE)
    ]

    assert harness_for_rerun_failure == [], (
        "ship gives a HARNESS verdict or the parallel-unsafe label to a test that fails the serial "
        "rerun too"
    )
