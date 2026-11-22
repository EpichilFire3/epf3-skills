"""The ticket orchestrator resumes the agents it dispatched: agents/ticket-orchestrator.md.

Spec rerun-radius, Behaviour 35: "The ticket orchestrator can continue an agent it dispatched in
the same run with SendMessage, so the existing rules that resume the same agent (a needs-surface
round, a needs-context answer, an implementer fix round) resume it instead of dispatching a fresh
one. It sends to no other target." Failure 42: "When SendMessage cannot reach the agent (an expired
id, a send that errors, a harness that refuses it), the orchestrator dispatches a fresh agent with
the first payload plus what the resume would have carried." Technical constraint: "The ticket
orchestrator's SendMessage reaches only agents it dispatched in its own run. Rules out the
orchestrator talking to the main thread or the user."

The seam is the agent definition: its `tools` list, and the body section "Resuming the agents you
dispatched". Text is whitespace-collapsed first. A set of phrases "in one sentence" means no `.`,
`!` or `?` followed by whitespace falls between them. The body's Resume section already speaks of
resuming from the stage ledgers, so every ledger phrase here is read from the resuming section
only, never from the whole body.
"""

import re

import pytest

RESUMING = "resuming the agents you dispatched"
SENTENCE_END = re.compile(r"(?<=[.!?])\s+")

NEGATION = r"(?i)(\b(never|not|no)\b|n't\b|\bcannot\b)"
SEND_MESSAGE = r"\bSendMessage\b"
RESUME = r"(?i)\bresum\w*"
LEDGER = r"(?i)\bledgers?\b"
FRESH = r"(?i)\bfresh\b"
NEEDS_SURFACE = r"(?i)\bneeds[- ]surface\b"


def has_sentence_with(text, *patterns):
    """True when one sentence of `text` matches every pattern."""
    return any(
        all(re.search(pattern, sentence) for pattern in patterns)
        for sentence in SENTENCE_END.split(text)
    )


def has_window_with(text, *patterns):
    """True when one sentence, or two consecutive sentences, of `text` match every pattern."""
    sentences = SENTENCE_END.split(text)
    windows = sentences + [" ".join(pair) for pair in zip(sentences, sentences[1:])]
    return any(all(re.search(pattern, window) for pattern in patterns) for window in windows)


def test_ticket_orchestrator_definition_grants_send_message(orchestrator_tools):
    assert "SendMessage" in orchestrator_tools, f"tools are {orchestrator_tools!r}"


def test_ticket_orchestrator_definition_keeps_the_earlier_tools(orchestrator_tools):
    missing = {"Read", "Grep", "Glob", "Bash", "Agent"} - set(orchestrator_tools)

    assert missing == set(), f"tools dropped: {sorted(missing)}"


def test_instructions_carry_the_resuming_section(orchestrator_headings):
    assert RESUMING in orchestrator_headings


def test_resuming_section_resumes_with_send_message_instead_of_a_fresh_dispatch(
    orchestrator_section,
):
    section_text = orchestrator_section(RESUMING)

    assert has_sentence_with(section_text, SEND_MESSAGE, RESUME), (
        "no sentence resumes the agent with SendMessage"
    )
    assert re.search(
        r"(?i)\b(never|do not|don't|instead of|rather than|without)\b[^.!?]*"
        r"\bdispatch\w*[^.!?]*\bfresh\b",
        section_text,
    ), "no clause says to resume instead of dispatching a fresh agent"


@pytest.mark.parametrize(
    "rule",
    [
        pytest.param(NEEDS_SURFACE, id="needs_surface"),
        pytest.param(r"(?i)\bneeds[- ]context\b", id="needs_context"),
        pytest.param(r"(?i)\bfix (round|wave)s?\b", id="fix_round"),
    ],
)
def test_resuming_section_names_each_resume_rule(orchestrator_section, rule):
    assert re.search(rule, orchestrator_section(RESUMING)), f"{rule} is not named"


def test_resuming_section_resumes_the_test_author_on_a_needs_surface_round(orchestrator_section):
    assert has_sentence_with(orchestrator_section(RESUMING), NEEDS_SURFACE, RESUME), (
        "no sentence resumes the agent on a needs-surface round"
    )


def test_resuming_section_records_the_resume_in_the_ledger(orchestrator_section):
    assert has_sentence_with(orchestrator_section(RESUMING), LEDGER, RESUME), (
        "no sentence says the resume is named in the ledger"
    )


def test_resuming_section_falls_back_to_a_fresh_dispatch_when_the_send_fails(
    orchestrator_section,
):
    assert has_sentence_with(
        orchestrator_section(RESUMING),
        r"(?i)(\bcannot\b|can't|\bfails?\b|\berrors?\b|\bunreachable\b|\bnot reach)",
        FRESH,
        r"(?i)\bdispatch\w*",
    ), "no sentence dispatches a fresh agent when SendMessage cannot reach the agent"


@pytest.mark.parametrize(
    "cause",
    [
        pytest.param(r"(?i)\bexpired\b", id="expired_id"),
        pytest.param(r"(?i)\berror", id="send_errors"),
        pytest.param(r"(?i)\brefus\w*", id="harness_refuses"),
    ],
)
def test_resuming_section_names_each_failed_send(orchestrator_section, cause):
    assert re.search(cause, orchestrator_section(RESUMING)), f"{cause} is not named"


def test_resuming_section_gives_the_fresh_dispatch_the_first_payload_and_the_resume(
    orchestrator_section,
):
    assert has_sentence_with(
        orchestrator_section(RESUMING), r"(?i)\bfirst payload\b", r"(?i)\bresume\b"
    ), "no sentence gives the fresh dispatch the first payload plus what the resume carried"


def test_resuming_section_records_the_fallback_in_the_ledger(orchestrator_section):
    assert has_sentence_with(
        orchestrator_section(RESUMING),
        LEDGER,
        r"(?i)(\bfall(s|ing)? ?back\b|\bfallback\b|\bfresh\b)",
    ), "no sentence says the fresh-dispatch fallback is recorded in the ledger"


def test_resuming_section_sends_only_to_agents_dispatched_in_this_run(orchestrator_section):
    assert has_window_with(
        orchestrator_section(RESUMING),
        r"(?i)\b(only|no other|nothing else|no one else|nobody else|never|nothing but|"
        r"anything but|anyone but|except|other than|solely)\b",
        r"(?i)\bdispatched\b",
        r"(?i)\b(this|the same|same|its own|own|the) run\b",
    ), "no sentence limits SendMessage to agents dispatched in this run"


@pytest.mark.parametrize(
    "target",
    [
        pytest.param(r"(?i)\bmain thread\b", id="main_thread"),
        pytest.param(r"(?i)\buser\b", id="user"),
    ],
)
def test_resuming_section_never_sends_to_the_named_target(orchestrator_section, target):
    assert has_sentence_with(orchestrator_section(RESUMING), NEGATION, target), (
        f"no sentence forbids sending to {target}"
    )
