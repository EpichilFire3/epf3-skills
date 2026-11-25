"""One-shot's build stage runs each ticket through a ticket orchestrator and writes to the run ledger.

Expected values come from spec two-level-orchestration, Behaviour 1 and 9, and ticket TLO-06
criterion 1, its What to build and its Demo. Two-level orchestration runs in one-shot's build stage:
the build stage runs on the epic orchestrator loop of `/implement epic <e>`, each ticket's chain
in its own ticket orchestrator, and the epic orchestrator merges one ticket at a time. Under
one-shot the decision ledger is the run ledger, not an epic ledger: it receives the rulings, as
entries with `Chose`, `Why` and `Rejected` lines naming the ticket and the referral, and the
recommendations taken. The report's line for each ticket carries its orchestrator's status.
"""

import re

import pytest

BUILD = "stage 4: build"
LEDGER = "ledger"
REPORT = "stage 5: report and end"

RUN_LEDGER = (
    r"\brun(?:'s)? ledger\b|\bone-shot(?:'s)? ledger\b|\bits ledger\b|\bthe ledger\b"
)
# The epic ledger is named in prose ("epic ledger") or by its path under the working root
# (`.epf3/implement/epic-<e>.md`). A gap between the negation and the name runs to the end of a
# sentence, so a dot inside a code span does not end it.
EPIC_LEDGER = r"(?:\bepic ledger\b|\.epf3/implement/epic-\S*?\.md)"
GAP = r"(?:`[^`]*`|[^.`])*"
NEGATED_EPIC_LEDGER = (
    rf"\b(?:not|no|never|instead of|rather than|without)\b{GAP}`?{EPIC_LEDGER}"
    rf"|{EPIC_LEDGER}`?{GAP}\b(?:not|never)\b"
)


def test_one_shot_skill_has_a_build_stage_section(oneshot_headings):
    assert BUILD in oneshot_headings


def test_build_stage_runs_the_epic_orchestration_loop(build_text):
    assert re.search(r"/implement epic\b|\bepic orchestration\b", build_text, re.IGNORECASE), (
        "the build stage does not run on the epic loop of `/implement epic <e>`"
    )


def test_build_stage_runs_each_chain_in_a_ticket_orchestrator(build_unit_with):
    assert build_unit_with(r"\bticket[- ]orchestrators?\b", r"\b(each|every|per|its own)\b")


def test_epic_orchestrator_merges_one_ticket_at_a_time(build_text):
    assert re.search(r"\bone\b[^.]*\bat a time\b", build_text, re.IGNORECASE)


def test_rulings_go_to_the_run_ledger(unit_with_in):
    assert unit_with_in([BUILD, LEDGER], r"\brulings?\b", RUN_LEDGER)


def test_recommendations_taken_go_to_the_run_ledger(unit_with_in):
    assert unit_with_in([BUILD, LEDGER], r"\brecommendations?\b", RUN_LEDGER)


def test_no_epic_ledger_is_written_under_one_shot(unit_with_in):
    assert unit_with_in([BUILD, LEDGER], NEGATED_EPIC_LEDGER), (
        "neither the build stage nor the ledger section says one-shot writes no epic ledger"
    )


@pytest.mark.parametrize(
    "line",
    ["Chose", "Why", "Rejected"],
    ids=["chose", "why", "rejected"],
)
def test_run_ledger_ruling_entry_has_each_line(sections_text, line):
    assert re.search(rf"\b{line}\b", sections_text(BUILD, LEDGER)), f"`{line}` is not named"


def test_ruling_entry_names_the_ticket_and_the_referral(unit_with_in):
    assert unit_with_in(
        [BUILD, LEDGER],
        r"(?i:\brulings?\b)",
        r"(?i:\bticket\b|#<n>)",
        r"(?i:\breferral)",
        flags=0,
    )


def test_report_line_carries_the_orchestrator_status(unit_with_in):
    assert unit_with_in([REPORT], r"\borchestrator", r"\bstatus\b")
