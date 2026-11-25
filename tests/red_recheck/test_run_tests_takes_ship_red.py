"""run-tests takes ship's red result as its round, triages it, and carries on into ship, which resumes.

Expected values come from spec rerun-radius, Behaviour 26 ("run-tests takes ship's red result as its
round, without rerunning it (same tree), numbers it on from its own ledger under its four-round cap,
and on green carries on into ship"), Failure 41 ("A reused red result that was flaky goes to the
triager like any other failure, where the `FLAKY` verdict covers it"), data flow "A red re-check"
step 2 ("run-tests reads the red result for T as its round's run and goes straight to grouping and
triage") and step 4 ("Ship resumes"), and ticket RR-11 criteria 2 and 3. The ROUND block's `ship red`
row is published verbatim in the bundle:

    ship red   <the history script's `result` line, verbatim>  ->  <n> failing, from .epf3/ship/<n>.md

Seams: skills/run-tests/SKILL.md, Process step "Run" and its paragraph "Ship's red result, when
`ship` sent the ticket back.", Process step "Carry on into ship.", the Ledger section's ROUND block,
and the whole file for Failure 41.
"""

import re

SHIP_RED = "Ship's red result"
SHIP_RED_ROW_TAIL = "<n> failing, from .epf3/ship/<n>.md"

NO_RUN = (
    r"\b(?:without|no|not|never|nothing)\b(?:\W+\w+){0,4}?\W+(?:re-?run\w*|run(?:s|ning)?|suites?)\b"
    r"|\bruns no\b"
)
TRIAGE = r"\btriag\w*|\bgroup(?:s|ing|ed)?\b"
TREE = r"\btrees?\b"
SAME = r"\b(?:same|unchanged|match(?:es|ing|ed)?|identical|equal)\b"
NUMBERED = r"\bnumber\w*|\bnext round\b|\bon from\b"
LEDGER = r"\bledger\b"
CAP = r"\bfour[- ]round\b|\bcap(?:s|ped)?\b|/4\b|\b(?:four|4)\s+rounds?\b|\bround\s+4\b"
FLAKY = r"\bFLAKY\b"
SHIP = r"(?i:\bship)"
RED_OR_REUSED = r"(?i:\bred\b|\breus\w*)"
RESUME = r"\bresum\w*"
RETURNED = r"\bback to run-tests\b|\bsent\b(?:\W+\w+){0,3}?\W+back\b|\bship's red\b|\bred\b"


def test_ship_red_round_runs_no_suite(run_paragraph, unit_matches):
    paragraph = run_paragraph(SHIP_RED)

    assert unit_matches([paragraph], NO_RUN), (
        f"step Run's ship red paragraph does not take the red result without rerunning it: {paragraph!r}"
    )


def test_ship_red_round_goes_straight_to_triage(run_paragraph, unit_matches):
    paragraph = run_paragraph(SHIP_RED)

    assert unit_matches([paragraph], TRIAGE), (
        f"step Run's ship red paragraph does not send the red result to grouping and triage: {paragraph!r}"
    )


def test_ship_red_round_reuses_the_result_of_the_same_tree(run_paragraph, unit_matches):
    paragraph = run_paragraph(SHIP_RED)

    assert unit_matches([paragraph], TREE, SAME), (
        f"step Run's ship red paragraph does not tie the reuse to the same tree: {paragraph!r}"
    )


def test_ship_red_round_is_numbered_on_from_the_ledger(run_paragraph, unit_matches):
    paragraph = run_paragraph(SHIP_RED)

    assert unit_matches([paragraph], NUMBERED, LEDGER), (
        f"step Run's ship red paragraph does not number the round on from the ledger: {paragraph!r}"
    )


def test_ship_red_round_counts_under_the_four_round_cap(run_paragraph, unit_matches):
    paragraph = run_paragraph(SHIP_RED)

    assert unit_matches([paragraph], CAP), (
        f"step Run's ship red paragraph does not count the round under the four-round cap: {paragraph!r}"
    )


def test_round_block_has_the_ship_red_row(round_block_lines):
    ship_red_rows = [
        " ".join(line.split()) for line in round_block_lines if re.match(r"^\s*ship red\s", line)
    ]

    assert any(SHIP_RED_ROW_TAIL in row for row in ship_red_rows), (
        f"the ROUND block has no `ship red ... -> {SHIP_RED_ROW_TAIL}` row; ship red rows: {ship_red_rows!r}"
    )


def test_flaky_reused_red_goes_to_the_triager(run_tests_units, unit_matches):
    assert unit_matches(run_tests_units, FLAKY, SHIP, RED_OR_REUSED, flags=0), (
        "run-tests never sends a reused ship red result to the triager, where `FLAKY` covers a flaky one"
    )


def test_carry_on_into_ship_resumes_ship_after_a_ship_red_round(carry_on_units, unit_matches):
    assert unit_matches(carry_on_units, RESUME, RETURNED), (
        "step Carry on into ship. does not resume ship for a ticket ship sent back to run-tests"
    )
