"""Ship's wide run before the merge: pre-existing failures do not make it red; a recorded green is reused.

Expected values come from spec rerun-radius, quoted in the ledger under "Ship fix wave 2":

- Behaviour 62: "Ship's wide run before the merge judges pre-existing failures by run-tests' rule
  (behaviour 57: outside the ticket's radius and failing on the ticket's base). Those failures do not
  make the suite red. Ship lists them under a `Pre-existing` row of its report and merges. Any other
  failure stays red and sends the ticket back to run-tests."
- Behaviour 63: "Ship never reuses a recorded red wide run; it runs the wide run again, because the
  suite history does not tell a pre-existing red from a real one. A recorded green is reused per
  behaviour 22."

Seams (ledger, Bundle, round 2, Seams refreshed): skills/ship/SKILL.md, Process step 5 "Verify, fresh."
with its bold paragraph "Pre-existing failures."; step 9 "The breaker.", the paragraph on the run before
the merge; the fenced report block of section "Report", its row `Pre-existing`. The merge path fixture
reads step 5, step 9, steps 11 and 12 and checks.md "Before the merge". The red wide run that runs again
is covered by test_ship_radius_and_wide_runs.py::test_recorded_red_wide_run_runs_again_before_the_merge.
"""

import re

PRE_EXISTING = r"\bpre-existing\b"
OUTSIDE_RADIUS = (
    r"\boutside (of )?(the )?(ticket's )?radius\b|\bnot in (the )?(ticket's )?radius\b"
    r"|\bout of (the )?(ticket's )?radius\b"
)
ON_BASE = r"\b(on|at|against) (the )?(ticket's )?base\b|\bthe ticket's base\b"
NOT_RED = (
    r"\b(do|does|will) not (make|turn|leave|count)\b[^.;]{0,40}\b(red|failing)\b"
    r"|\bnever (make|makes|turn|turns)\b[^.;]{0,40}\bred\b|\bnot red\b|\bstays? green\b"
    r"|\b(still|counts? as) green\b|\bgreen despite\b"
)
REPORT_ROW = r"\breport\b|\brow\b"
MERGES = (
    r"\bmerges\b|\b(and|then|still|ship|it) merges?\b|\bmerging\b|\bgoes on to (the )?merge\b"
    r"|\bproceeds? to (the )?merge\b"
)
NOT_MERGE = r"\b(not|never|no|without)\s+(\w+\s+)?merg"
OTHER_FAILURE = (
    r"\b(any|every|all) other\b|\bother failures?\b|\bnot pre-existing\b|\bthe rest\b"
    r"|\b(new|real) failures?\b|\b(anything|everything|whatever) else\b|\bother than\b|\bset aside\b"
)
RED = r"\bred\b"
BACK = r"\bback\b|\breturns?\b|\bsends?\b|\breopens?\b"
RUN_TESTS = r"\brun-tests\b"
WIDE_RUN = r"\bwide[- ]runs?\b"
GREEN = r"\bgreen\b"
REUSED = r"\breus(e|ed|es|ing)\b|\bstands\b"
NOT_REUSED = r"\b(never|not|no)\s+(be\s+)?reus"

# The report row's label, as the spec writes it.
PRE_EXISTING_ROW = re.compile(r"^\s*Pre-existing\b")


def search(pattern, text):
    return re.search(pattern, text, re.IGNORECASE)


def test_pre_existing_failures_are_those_outside_the_radius_failing_on_the_ticket_base(
    merge_path_units, unit_matches
):
    assert unit_matches(merge_path_units, PRE_EXISTING, OUTSIDE_RADIUS, ON_BASE), (
        "ship's merge path does not judge pre-existing failures by run-tests' rule: outside the ticket's "
        "radius and failing on the ticket's base"
    )


def test_pre_existing_failures_do_not_make_the_wide_run_red(merge_path_units, unit_matches):
    assert unit_matches(merge_path_units, PRE_EXISTING, NOT_RED), (
        "ship's merge path lets pre-existing failures make its wide run red"
    )


def test_ship_report_holds_a_pre_existing_row(report_block_lines):
    assert any(PRE_EXISTING_ROW.match(line) for line in report_block_lines), (
        "ship's report block has no Pre-existing row"
    )


def test_ship_lists_pre_existing_failures_in_its_report_and_merges(merge_path_units):
    found = [
        unit
        for unit in merge_path_units
        if search(PRE_EXISTING, unit)
        and search(REPORT_ROW, unit)
        and any(
            search(MERGES, sentence) and not search(NOT_MERGE, sentence)
            for sentence in re.split(r"(?<=[.;])\s+", unit)
        )
    ]
    assert found, (
        "ship's merge path does not list pre-existing failures in its report and merge on them"
    )


def test_any_other_failure_stays_red_and_sends_the_ticket_back_to_run_tests(merge_path_units, unit_matches):
    # The rule may sit in one paragraph or run on into the next, so each unit is also read joined to the
    # unit after it.
    windows = merge_path_units + [
        f"{first} {second}" for first, second in zip(merge_path_units, merge_path_units[1:])
    ]
    assert unit_matches(windows, OTHER_FAILURE, RED, BACK, RUN_TESTS), (
        "ship's merge path does not keep a failure other than a pre-existing one red and send the ticket "
        "back to run-tests"
    )


def test_recorded_green_wide_run_is_reused_where_a_recorded_red_one_runs_again(merge_path_units):
    found = [
        unit
        for unit in merge_path_units
        if search(WIDE_RUN, unit)
        and search(RED, unit)
        and any(
            search(GREEN, sentence) and search(REUSED, sentence) and not search(NOT_REUSED, sentence)
            for sentence in re.split(r"(?<=[.;])\s+", unit)
        )
    ]
    assert found, (
        "ship's merge path, where a recorded red wide run runs again, does not reuse a recorded green one"
    )
