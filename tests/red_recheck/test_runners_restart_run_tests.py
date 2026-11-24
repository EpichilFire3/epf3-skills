"""Whoever ran the chain starts run-tests again on ship's `back to run-tests`; it is no stop.

Expected values come from spec rerun-radius, Behaviour 26 ("When ship's suite comes back red after
its serial rerun, ship stops with `back to run-tests`. Whoever ran the chain (run-tests carrying on
into ship, the ticket orchestrator, one-shot) starts run-tests again at once, with no user command.")
and Behaviour 28 ("`back to run-tests` is no longer a stop for the ticket orchestrator, implement or
one-shot. Only run-tests' breaker ends the loop."), and ticket RR-11 criterion 1 ("it starts run-tests
itself and does not refer the ticket up").

Seams: agents/ticket-orchestrator.md, the body; skills/implement/SKILL.md, the whole file;
skills/run-tests/SKILL.md, Process step "Carry on into ship.".
"""

import re

import pytest

BACK = r"\bback to run-tests\b"
# A verb starting run-tests within four words of it, the run-tests not being the one in `back to run-tests`.
VERB = (
    r"\b(?:start(?:s|ing|ed)?|restart(?:s|ing|ed)?|dispatch(?:es|ing|ed)?|launch(?:es|ing|ed)?"
    r"|begin(?:s|ning)?|re-?enter(?:s|ing)?|runs?(?=\s))\b"
)
# Or run-tests as the subject of a start verb ("run-tests starts again").
SUBJECT_VERB = r"\b(?:start(?:s|ed)?|restart(?:s|ed)?|begin(?:s)?|re-?enter(?:s)?)\b"
START_RUN_TESTS = (
    VERB + r"(?:\W+\w+){0,4}?\W+(?<!back to )(?<!back to `)run-tests\b"
    r"|(?<!back to )(?<!back to `)\brun-tests\b`?(?:\W+\w+){0,2}?\W+" + SUBJECT_VERB
)
NO_USER = (
    r"\b(?:no|without|never)\b(?:\W+\w+){0,3}?\W+(?:user|typed|command|asking|prompt)\w*\b"
    r"|\bat once\b|\bunasked\b|\bimmediately\b|\bstraight away\b"
)
NOT_A_STOP = (
    r"\b(?:not|never|no longer|no|nor)\b(?:\W+\w+){0,3}?\W+"
    r"(?:stops?|stopped|referrals?|refer(?:s|red|ring)?)\b"
    r"|n't\s+(?:\w+\s+){0,2}?(?:stop|refer)\w*"
    # A unit that lists the real stops and says `back to run-tests` is not one of them.
    r"|\b(?:is|are)\s+(?:not|never)\s+one\b"
)
STOPPED_OR_REFERRED = r"\bstopped\b|\breferr\w*|\brefers?\b"
EXEMPT = r"\b(?:not|no|never|nothing|nor|instead|rather|unlike|except|without|longer)\b|n't\b"
BREAKER = r"\bbreaker\b"
ONLY = r"\bonly\b"
LOOP = r"\bloops?\b|\bback to run-tests\b"
RUN_TESTS = r"\brun-tests\b"

RUNNERS = [
    pytest.param("ticket_orchestrator", id="ticket_orchestrator"),
    pytest.param("implement", id="implement"),
    pytest.param("run_tests_carry_on", id="run_tests_carry_on"),
]

STOP_LISTS = [
    pytest.param("ticket_orchestrator", id="ticket_orchestrator"),
    pytest.param("implement", id="implement"),
]


@pytest.mark.parametrize("runner", RUNNERS)
def test_runner_starts_run_tests_on_back_to_run_tests(runner_units, unit_matches, runner):
    assert unit_matches(runner_units(runner), BACK, START_RUN_TESTS), (
        f"the {runner} instructions never start run-tests on ship's `back to run-tests`"
    )


@pytest.mark.parametrize("runner", RUNNERS)
def test_runner_starts_run_tests_without_a_user_command(runner_units, unit_matches, runner):
    assert unit_matches(runner_units(runner), BACK, NO_USER), (
        f"the {runner} instructions never start run-tests on `back to run-tests` at once, with no user command"
    )


@pytest.mark.parametrize("runner", STOP_LISTS)
def test_back_to_run_tests_is_not_a_stop(runner_units, unit_matches, runner):
    assert unit_matches(runner_units(runner), BACK, NOT_A_STOP), (
        f"the {runner} instructions never say `back to run-tests` is no longer a stop or a referral"
    )


def test_ticket_orchestrator_never_stops_or_refers_on_back_to_run_tests(orchestrator_sentences):
    still_a_stop = [
        sentence
        for sentence in orchestrator_sentences
        if re.search(BACK, sentence, re.IGNORECASE)
        and re.search(STOPPED_OR_REFERRED, sentence, re.IGNORECASE)
        and not re.search(EXEMPT, sentence, re.IGNORECASE)
    ]

    assert still_a_stop == [], (
        "the ticket orchestrator still ends ship's `back to run-tests` as `stopped` or a referral"
    )


@pytest.mark.parametrize("runner", STOP_LISTS)
def test_only_the_run_tests_breaker_ends_the_loop(runner_units, unit_matches, runner):
    assert unit_matches(runner_units(runner), BREAKER, ONLY, LOOP, RUN_TESTS), (
        f"the {runner} instructions never say only run-tests' breaker ends the `back to run-tests` loop"
    )
