"""A parallel-unsafe test is a HARNESS verdict, recorded and reported, never a failure and never filed.

Expected values come from spec test-time-budget, Behaviour 9 and 10, and ticket TTB-03 criteria 1,
2 and 3. A parallel-unsafe test gets a `HARNESS` verdict. It is written to the ticket's ledger and
named in the run-tests report. The ticket is not failed for it. When every failure of a full run is
a parallel-unsafe test, the full run counts as green. No ticket, issue or follow-up is filed for a
parallel-unsafe test; it is reported only.

The seam is skills/run-tests/SKILL.md: sections "Ledger" and "Report", and the whole file for the
verdict, outcome and filing rules, which the bundle does not place in one section.
"""

PARALLEL_UNSAFE = r"\bparallel[- ]unsafe\b"
# Case-sensitive patterns: the verdict as the spec writes it, in capitals.
HARNESS = r"\bHARNESS\b"
PARALLEL_UNSAFE_ANY_CASE = r"(?i:\bparallel[- ]unsafe\b)"
TICKET = r"\bticket\b"
NOT_FAILED = r"\b(not|never|no|nor|without)\b(\s+\w+){0,2}\s+fail\w*|n't\s+fail\w*"
GREEN = r"\bgreen\b"
EVERY = r"\b(every|all|only)\b"
NOT_FILED = (
    r"\b(no|nothing|never|not|nor)\b[^.;]*?"
    r"(\bfil(es|ed|ing)\b|\bfile\s+(a|an|any|anything)\b|\bissues?\b|\bfollow-ups?\b)"
)


def test_a_parallel_unsafe_test_gets_a_harness_verdict(run_tests_text, sentence_matches):
    assert sentence_matches(run_tests_text, PARALLEL_UNSAFE_ANY_CASE, HARNESS, flags=0), (
        "run-tests gives a parallel-unsafe test no HARNESS verdict"
    )


def test_run_tests_ledger_records_parallel_unsafe_tests(run_tests_section_units, unit_matches):
    assert unit_matches(run_tests_section_units("ledger"), PARALLEL_UNSAFE), (
        "the run-tests Ledger section has no line for parallel-unsafe tests"
    )


def test_run_tests_report_names_parallel_unsafe_tests(run_tests_section_units, unit_matches):
    assert unit_matches(run_tests_section_units("report"), PARALLEL_UNSAFE), (
        "the run-tests Report section does not name parallel-unsafe tests"
    )


def test_a_parallel_unsafe_test_does_not_fail_the_ticket(run_tests_units, unit_matches):
    assert unit_matches(run_tests_units, PARALLEL_UNSAFE, NOT_FAILED, TICKET), (
        "run-tests never says the ticket is not failed for a parallel-unsafe test"
    )


def test_a_full_run_whose_failures_are_all_parallel_unsafe_counts_as_green(run_tests_units, unit_matches):
    assert unit_matches(run_tests_units, PARALLEL_UNSAFE, GREEN, EVERY), (
        "run-tests never says a full run whose every failure is a parallel-unsafe test counts as green"
    )


def test_nothing_is_filed_for_a_parallel_unsafe_test(run_tests_units, unit_matches):
    assert unit_matches(run_tests_units, PARALLEL_UNSAFE, NOT_FILED), (
        "run-tests never says no ticket, issue or follow-up is filed for a parallel-unsafe test"
    )
