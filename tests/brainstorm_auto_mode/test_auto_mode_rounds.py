"""A round in brainstorm's auto mode.

Expected values come from spec brainstorm-autopilot, Behaviour 8-15, and ticket BA-01 criteria 1 and
3: the frontier and the dependency rule as in an interactive round; facts before decisions, the
round waiting for its Explore or research dispatches; each recommendation checked against the repo
and the glossary (pushback turned inward), the repo winning and `Why:` saying so; every question
taking its recommendation as `Chose: <option>  [round <n>, auto]` with `Why:` and `Rejected:`, each
rejected option with the reason it lost; `Review first: yes` when the runner-up was close or the
decision is hard to reverse (a schema, a public API, a new dependency, an external service); the
full five-block round in chat with the option taken under each question; the ledger written every
round and the next round starting without waiting; "Questions are for humans" and the "Not
autonomous" non-goal suspended while the ledger reads `Mode: auto`, applying again under
`Mode: interactive`. The canonical term is "auto mode", never "wave" for a brainstorm round.

Seam: skills/brainstorm/SKILL.md, section "Auto mode", read whole.
"""

import re

import pytest

HARD_TO_REVERSE = [
    pytest.param(r"\bschemas?\b", id="schema"),
    pytest.param(r"\bpublic API\b", id="public-api"),
    pytest.param(r"\bdependency\b", id="new-dependency"),
    pytest.param(r"\bexternal service\b", id="external-service"),
]


def test_round_computes_the_frontier_as_an_interactive_round_does(auto_units, matching):
    assert matching(auto_units, r"\bfrontier\b", r"\binteractive\b") != []


def test_dependent_question_waits_for_a_later_round(auto_units, matching):
    assert matching(auto_units, r"\bdepend", r"\blater round\b|\bnext round\b") != []


def test_facts_come_before_decisions(auto_units, matching):
    assert matching(auto_units, r"\bfacts?\b", r"\bbefore\b|\bfirst\b", r"\bdecisions?\b|\bdecid") != []


def test_fact_lookups_go_to_explore_or_research(auto_units, brainstorm_section_units, matching):
    # Behaviour 9: the dispatch (Explore or research) is the interactive round's own, in "Finding facts".
    assert matching(auto_units, r"\bFinding facts\b", r"\bfacts?\b", r"\bbefore\b|\bfirst\b") != []
    finding_facts = " ".join(brainstorm_section_units("Finding facts"))
    assert re.search(r"\bExplore\b", finding_facts, re.IGNORECASE)
    assert re.search(r"\bresearch\b", finding_facts, re.IGNORECASE)


def test_round_waits_for_its_dispatches(auto_units, matching):
    assert matching(auto_units, r"\bdispatch", r"\bwaits?\b") != []


def test_recommendation_is_checked_against_repo_and_glossary(auto_units, matching):
    assert matching(auto_units, r"\brepo\b", r"\bglossary\b", r"\brecommendations?\b") != []


def test_pushback_is_turned_inward(auto_units, matching):
    assert matching(auto_units, r"\bpushback\b", r"\binward\b") != []


def test_repo_wins_over_the_recommendation_and_why_says_so(auto_units, matching):
    assert matching(auto_units, r"\brepo\b", r"\bwins?\b|\bwinning\b", r"\bWhy\b") != []


def test_decision_is_logged_with_the_round_auto_marker(auto_units, matching):
    assert matching(auto_units, r"Chose:", r"\[round <n>, auto\]") != []


def test_auto_decision_carries_why_and_rejected(auto_units, matching):
    assert matching(auto_units, r"\bWhy\b", r"\bRejected\b") != []


def test_rejected_options_carry_the_reason_they_lost(auto_units, matching):
    assert matching(auto_units, r"\bRejected\b", r"\breasons?\b|\blost\b") != []


def test_review_first_for_a_close_runner_up(auto_units, matching):
    assert matching(auto_units, r"Review first: yes", r"\brunner-up\b", r"\bclose\b") != []


@pytest.mark.parametrize("trigger", HARD_TO_REVERSE)
def test_review_first_for_a_hard_to_reverse_decision(auto_units, matching, trigger):
    assert matching(auto_units, r"Review first", r"\brevers", trigger) != []


def test_round_does_not_wait_for_the_user(auto_units, matching):
    assert matching(auto_units, r"\brounds?\b", r"\bwithout waiting\b|\b(not|never|n't) wait") != []


def test_ledger_is_written_every_round(auto_units, matching):
    assert matching(auto_units, r"\bledger\b", r"\b(every|each) round\b") != []


def test_full_five_block_round_is_shown_in_chat(auto_units, matching):
    assert matching(auto_units, r"\bfive-block\b|\bfive blocks\b", r"\bchat\b") != []


def test_each_question_shows_the_option_taken(auto_units, matching):
    assert matching(auto_units, r"\bquestions?\b", r"\boption\b", r"\btaken\b|\btakes\b|\bchose") != []


def test_questions_are_for_humans_is_suspended_under_mode_auto(auto_units, matching):
    assert matching(auto_units, r"Questions are for humans", r"Mode: auto") != []


def test_not_autonomous_is_suspended_under_mode_auto(auto_units, matching):
    assert matching(auto_units, r"Not autonomous", r"Mode: auto") != []


def test_suspensions_lift_under_mode_interactive(auto_units, matching):
    assert matching(auto_units, r"Questions are for humans|Not autonomous", r"Mode: interactive") != []


def test_auto_mode_section_never_says_wave(auto_units, matching):
    assert matching(auto_units, r"\bwaves?\b") == []
