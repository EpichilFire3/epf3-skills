"""Referrals, the epic ledger and what the epic orchestrator prints.

Expected values come from spec two-level-orchestration, Behaviour 8 to 11 and Failure 31, data flow
"A referral", and ticket TLO-05 criteria 5 and 6. On a referral the epic rules itself when the
conversation answers it, or puts it to the user in brainstorm format (options, a recommendation,
the trade-off), then resumes the same ticket orchestrator. Its rulings go to a new epic ledger, one
per epic, named by the epic number and gitignored, as `Chose`/`Why`/`Rejected` entries naming the
ticket and the referral; the recommendations orchestrators took go there too. Reports, referrals
and rulings are printed as each arrives, a ruling with a pointer to its entry. A ticket with an open
referral counts as stopped for the next wave; only its blocker-dependents and the tickets
overlap-sequenced behind it wait, and they start once the answer lets it merge.
"""

import re

import pytest


def test_referral_is_ruled_when_the_conversation_answers_it(epic_paragraph_with):
    assert epic_paragraph_with(r"\breferral", r"\bconversation\b")


def test_unruled_referral_goes_to_the_user_in_brainstorm_format(epic_paragraph_with):
    assert epic_paragraph_with(r"\buser\b", r"\bbrainstorm")


@pytest.mark.parametrize(
    "part",
    [r"\boptions\b", r"\brecommendation", r"\btrade-off\b"],
    ids=["options", "recommendation", "trade_off"],
)
def test_brainstorm_question_carries_its_parts(epic_text, part):
    assert re.search(part, epic_text, re.IGNORECASE)


def test_ruling_or_answer_resumes_the_same_ticket_orchestrator(epic_paragraph_with):
    assert epic_paragraph_with(r"\bresum", r"\bsame\b")


@pytest.mark.parametrize(
    "line",
    ["Chose", "Why", "Rejected"],
    ids=["chose", "why", "rejected"],
)
def test_epic_ledger_entry_has_each_line(epic_text, line):
    assert re.search(rf"\b{line}\b", epic_text), f"`{line}` is not named"


def test_ledger_entry_names_the_ticket_and_the_referral(epic_paragraph_with):
    assert epic_paragraph_with(r"\bChose\b", r"(?i:\bticket\b|#<n>)", r"(?i:\breferral\b)", flags=0)


def test_epic_ledger_is_one_per_epic_named_by_the_epic_number(epic_paragraph_with):
    assert epic_paragraph_with(r"\bepic ledger\b", r"\bnumber\b")


def test_epic_ledger_is_gitignored(epic_text):
    assert re.search(r"\bgitignore", epic_text, re.IGNORECASE)


def test_recommendations_orchestrators_took_go_to_the_decision_ledger(epic_paragraph_with):
    assert epic_paragraph_with(r"\brecommendations?\b", r"\bledger\b")


def test_each_report_referral_and_ruling_is_printed_as_it_arrives(epic_paragraph_with):
    assert epic_paragraph_with(r"\bprint", r"\barriv")


def test_printed_ruling_points_to_its_ledger_entry(epic_paragraph_with):
    assert epic_paragraph_with(r"\bruling", r"\bpoint")


def test_ticket_with_open_referral_counts_as_stopped(epic_paragraph_with):
    assert epic_paragraph_with(r"\breferral", r"\bstopped\b")


def test_only_blocker_dependents_and_overlap_sequenced_tickets_wait(epic_paragraph_with):
    assert epic_paragraph_with(r"\bdependents?\b", r"\boverlap[- ]sequenced\b")


def test_waiting_tickets_start_once_the_answer_lets_it_merge(epic_paragraph_with):
    assert epic_paragraph_with(r"\banswer", r"\bmerge", r"\bstart")
