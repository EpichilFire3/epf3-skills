"""The ticket orchestrator's stops: every stage end short of `ready, awaiting review`.

Ticket TLO-07's criteria are the behaviour of a live dispatch by Claude Code, which has no seam in
the repository's code. What the repository holds is the agent's instructions, the body of
agents/ticket-orchestrator.md. These tests assert that the instructions state spec
two-level-orchestration Behaviour 37, 38 and 39 and Failure 42 in the spec's own vocabulary: each
stage end is a stop carrying its status, the stage's report is quoted verbatim, in-stage steps
(implement's escalation, run-tests' breaker) run before a stop is read, and the only merge ruled
out is the merge into the integration branch and its push.

Text is whitespace-collapsed first. A pair of phrases "in one sentence" means no `.`, `!` or `?`
followed by whitespace falls between them.
"""

import re

import pytest

SENTENCE_END = re.compile(r"(?<=[.!?])\s+")

NEGATION = r"(?i)(\b(never|not|no)\b|n't\b)"
STOPPED = r"(?i)\bstopped\b"
BLOCKED = r"(?i)\bblocked\b"
IMPLEMENT_TESTS = r"(?i)\bimplement-tests\b"
RUN_TESTS = r"(?i)(?<!back to )\brun-tests\b"
SHIP = r"(?i)\bship\b(?!-)"


def has_sentence_with(text, *patterns):
    """True when one sentence of `text` matches every pattern."""
    return any(
        all(re.search(pattern, sentence) for pattern in patterns)
        for sentence in SENTENCE_END.split(text)
    )


@pytest.mark.parametrize(
    "patterns, whole_body",
    [
        pytest.param((IMPLEMENT_TESTS, BLOCKED), False, id="implement_tests_blocked"),
        pytest.param(
            (IMPLEMENT_TESTS, r"(?i)\bdivergence\b"), False, id="implement_tests_divergence"
        ),
        pytest.param((RUN_TESTS, r"(?i)\bparked\b", STOPPED), True, id="run_tests_parked"),
        pytest.param((RUN_TESTS, BLOCKED, STOPPED), True, id="run_tests_blocked"),
        pytest.param((SHIP, BLOCKED, STOPPED), True, id="ship_blocked"),
        pytest.param(
            (r"(?i)\bback to run-tests\b", STOPPED), True, id="ship_back_to_run_tests"
        ),
    ],
)
def test_gates_and_stops_section_gives_each_stage_end_its_status(
    orchestrator_text, orchestrator_section, patterns, whole_body
):
    # Failure 42 names the statuses; it does not say under which heading they are written.
    text = orchestrator_text if whole_body else orchestrator_section("gates and stops")
    assert has_sentence_with(text, *patterns), (
        f"no sentence {'in the body' if whole_body else 'under Gates and stops'} "
        f"matches all of {patterns}"
    )


@pytest.mark.parametrize(
    "patterns",
    [
        (r"\bSPEC\b", STOPPED),
        (r"(?i)\bdeni(al|ed)\b", STOPPED),
    ],
    ids=["run_tests_spec_verdict", "guard_denial"],
)
def test_instructions_give_the_earlier_stops_the_stopped_status(orchestrator_text, patterns):
    assert has_sentence_with(orchestrator_text, *patterns), (
        f"no sentence matches all of {patterns}"
    )


def test_instructions_quote_the_stage_report_verbatim(orchestrator_text):
    assert has_sentence_with(orchestrator_text, r"(?i)\breports?\b", r"(?i)\bverbatim\b"), (
        "no sentence says the stage's report is quoted verbatim"
    )


def test_gates_and_stops_section_ends_a_stop_with_a_referral(orchestrator_section):
    assert has_sentence_with(
        orchestrator_section("gates and stops"), r"(?i)\bstops?\b", r"(?i)\breferr\w*"
    ), "no sentence under Gates and stops ends a stop with a referral"


def test_instructions_never_start_again_a_stage_that_does_not_start_again_on_its_own(
    orchestrator_text,
):
    assert has_sentence_with(
        orchestrator_text, NEGATION, r"(?i)\bagain\b", r"(?i)\b(on its own|by itself)\b"
    ), "no sentence forbids starting again a stage that does not start again on its own"


def test_instructions_never_carry_a_stop_on_by_taking_a_recommendation(orchestrator_text):
    assert has_sentence_with(
        orchestrator_text, NEGATION, r"(?i)\bstops?\b", r"(?i)\brecommendation"
    ), "no sentence forbids carrying a stop on by taking a recommendation"


def test_instructions_run_implements_escalation_of_a_blocked_implementer(orchestrator_text):
    assert has_sentence_with(
        orchestrator_text, r"(?i)\bescalat\w*", BLOCKED, r"(?i)\bimplementer\b"
    ), "no sentence names implement's escalation of a blocked implementer"


def test_instructions_refer_after_escalation_only_when_the_ticket_is_still_blocked(
    orchestrator_text,
):
    assert has_sentence_with(
        orchestrator_text, BLOCKED, r"(?i)\bescalat\w*", r"(?i)\b(once|after)\b"
    ), "no sentence makes a blocked implement a stop only after the escalation has run"


def test_instructions_run_the_run_tests_breaker_before_parked(orchestrator_text):
    assert has_sentence_with(orchestrator_text, r"(?i)\bbreaker\b", r"(?i)\bparked\b"), (
        "no sentence ties run-tests `parked` to its breaker"
    )


def test_instructions_read_a_stop_only_from_the_outcome_after_the_in_stage_steps(
    orchestrator_text,
):
    assert has_sentence_with(
        orchestrator_text, r"(?i)\bonly\b", r"(?i)\bafter\b", r"(?i)\b(stop|outcome)"
    ), "no sentence says only the outcome after the in-stage steps is a stop"


def test_instructions_run_ships_sync_of_the_ticket_branch(orchestrator_text):
    assert has_sentence_with(orchestrator_text, r"(?i)\bsync\w*", r"(?i)\bticket branch\b"), (
        "no sentence runs ship's sync of the ticket branch with the target"
    )


def test_instructions_forbid_the_merge_into_the_integration_branch_and_its_push(
    orchestrator_text,
):
    assert has_sentence_with(
        orchestrator_text,
        NEGATION,
        r"(?i)\bmerg\w*",
        r"(?i)\bintegration branch\b",
        r"(?i)\bpush\w*",
    ), "no sentence rules out the merge into the integration branch and its push"
