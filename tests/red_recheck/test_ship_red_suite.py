"""Ship's red suite: `back to run-tests` for a pipeline ticket, `blocked` for a ticket without one.

Expected values come from spec rerun-radius, Behaviour 26 ("When ship's suite comes back red after
its serial rerun, ship stops with `back to run-tests`.") and Failure 44 ("Behaviour 26 applies to
pipeline tickets, which have a run-tests ledger. A ticket ship takes without one (from minidiff, a
discovered ticket, a bug ticket) keeps today's rule: a red suite in ship stops it `blocked`, naming
the failing tests."), and ticket RR-11 criterion 5. The run-tests ledger is `.epf3/run-tests/<n>.md`, and
ship's Report Status row is published verbatim in the bundle:

    Status     done after merge | ready, awaiting review | held | blocked | back to run-tests

Seams: skills/ship/SKILL.md, sections "Process" and "Report", and the whole file.
"""

STATUS_ROW = "Status done after merge | ready, awaiting review | held | blocked | back to run-tests"

BACK = r"\bback to run-tests\b"
RED = r"\bred\b"
RUN_TESTS_LEDGER = r"\.epf3/run-tests/|\brun-tests`?(?:'|s')?\s+ledger\b"
ABSENT = r"\b(?:no|without|lacks?|lacking|missing|absent|none)\b"
BLOCKED = r"\bblocked\b"
FAILING_TESTS = r"\bfail(?:ing|ed)\s+(?:tests?|set)\b|\btests?\s+that\s+fail\w*"
NAMING = r"\bnam(?:e|es|ed|ing)\b|\blist(?:s|ed|ing)?\b"


def test_ship_stops_back_to_run_tests_when_its_suite_is_red(ship_process_units, unit_matches):
    assert unit_matches(ship_process_units, BACK, RED), (
        "ship's Process never stops `back to run-tests` on a red suite"
    )


def test_ship_report_status_row_carries_back_to_run_tests(ship_report_units):
    assert any(STATUS_ROW in unit for unit in ship_report_units), (
        f"ship's Report has no Status row reading `{STATUS_ROW}`"
    )


def test_ship_sends_back_to_run_tests_a_ticket_with_a_run_tests_ledger(ship_units, unit_matches):
    assert unit_matches(ship_units, BACK, RUN_TESTS_LEDGER), (
        "ship never ties `back to run-tests` to a ticket that has a run-tests ledger"
    )


def test_ship_stops_blocked_a_ticket_without_a_run_tests_ledger(ship_units, unit_matches):
    assert unit_matches(ship_units, BLOCKED, RUN_TESTS_LEDGER, ABSENT), (
        "ship never stops `blocked` a ticket with a red suite and no run-tests ledger"
    )


def test_ship_blocked_stop_without_a_run_tests_ledger_names_the_failing_tests(ship_units, unit_matches):
    assert unit_matches(ship_units, BLOCKED, RUN_TESTS_LEDGER, ABSENT, FAILING_TESTS, NAMING), (
        "ship's `blocked` stop for a ticket without a run-tests ledger does not name the failing tests"
    )
