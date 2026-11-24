"""The ticket orchestrator's resuming section: agents/ticket-orchestrator.md.

Spec rerun-radius, Behaviour 52 (Addendum 4, which replaces behaviours 35 and 42): "The ticket
orchestrator never continues an agent with SendMessage. Where a stage's skill resumes the same
agent (a `needs surface` round, a needs-context answer, a gate or hygiene round, an implementer
fix round), the orchestrator dispatches a fresh agent of the same type in the background, with the
first payload plus what the resume would have carried, and waits for that agent's completion
notification. The ledger records the round and the fresh agent. The SendMessage tool is removed
from the orchestrator's tools." The tests of behaviours 35 and 42 that this replaced (the
SendMessage grant, the send-failure fallback and its three causes, the send-only-in-this-run and
never-the-user rules) are retired. The tools list itself, SendMessage absent, is tested once, in
test_agent_definition.py.

The seam is the agent definition: the body section "Resuming the agents you dispatched", and, for
the no-send rule, the whole file, frontmatter included. Text is whitespace-collapsed first. A set
of phrases "in one sentence" means no `.`, `!` or `?` followed by whitespace falls between them.
The body's Resume section already speaks of resuming from the stage ledgers, so every ledger
phrase here is read from the resuming section only, never from the whole body.
"""

import re
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
ORCHESTRATOR = REPO / "agents" / "ticket-orchestrator.md"

RESUMING = "resuming the agents you dispatched"
SENTENCE_END = re.compile(r"(?<=[.!?])\s+")

FRESH = r"(?i)\bfresh\b"
DISPATCH = r"(?i)\bdispatch\w*"
RESUME = r"(?i)\bresum\w*"
LEDGER = r"(?i)\bledgers?\b"
NEEDS_SURFACE = r"(?i)\bneeds[- ]surface\b"
SEND_MESSAGE = r"\bSendMessage\b"

# A sentence that names SendMessage or a sent message only to rule it out. "Instead of" and
# "rather than" count only when SendMessage is what they set aside, so the replaced Behaviour 35
# wording ("resume it with SendMessage instead of dispatching a fresh one") is not a negation.
NEGATED = (
    r"(?i)(\b(never|not|no|without|cannot|removed)\b|n't\b|"
    r"\b(instead of|rather than|in place of)\s+(an?\s+|the\s+)?SendMessage\b)"
)


def _unnegated_sentences(pattern):
    """The sentences of the whole definition, frontmatter included, that match `pattern` and
    carry no negation."""
    text = " ".join(ORCHESTRATOR.read_text(encoding="utf-8").split())
    return [
        sentence
        for sentence in SENTENCE_END.split(text)
        if re.search(pattern, sentence) and not re.search(NEGATED, sentence)
    ]


def test_instructions_carry_the_resuming_section(orchestrator_headings):
    assert RESUMING in orchestrator_headings


@pytest.mark.parametrize(
    "instruction",
    [
        pytest.param(SEND_MESSAGE, id="send_message_tool"),
        pytest.param(r"(?i)\bsend\w*\s+(\w+\s+){0,3}?messages?\b", id="send_a_message"),
    ],
)
def test_ticket_orchestrator_definition_never_tells_it_to_send_a_message(instruction):
    offending = _unnegated_sentences(instruction)

    assert offending == [], f"sentences that send a message: {offending!r}"


def test_resuming_section_keeps_no_send_message_path_for_the_fresh_dispatch_to_fall_back_from(
    orchestrator_section, has_sentence_with
):
    assert not has_sentence_with(
        orchestrator_section(RESUMING),
        SEND_MESSAGE,
        r"(?i)(\bcannot reach\b|\bcan't reach\b|\bexpired\b|\bfall(s|ing)? ?back\b|\bfallback\b)",
    ), "a sentence still makes the fresh dispatch a fallback from SendMessage"


@pytest.mark.parametrize(
    "rule",
    [
        pytest.param(NEEDS_SURFACE, id="needs_surface"),
        pytest.param(r"(?i)\bneeds[- ]context\b", id="needs_context"),
        pytest.param(r"(?i)\bgate\b", id="gate_round"),
        pytest.param(r"(?i)\bhygiene\b", id="hygiene_round"),
        pytest.param(r"(?i)\bfix (round|wave)s?\b", id="fix_round"),
    ],
)
def test_resuming_section_names_each_resume_rule(orchestrator_section, rule):
    assert re.search(rule, orchestrator_section(RESUMING)), f"{rule} is not named"


def test_resuming_section_resumes_the_test_author_on_a_needs_surface_round(
    orchestrator_section, has_sentence_with
):
    assert has_sentence_with(orchestrator_section(RESUMING), NEEDS_SURFACE, RESUME), (
        "no sentence resumes the agent on a needs-surface round"
    )


def test_resuming_section_dispatches_a_fresh_agent(orchestrator_section, has_sentence_with):
    assert has_sentence_with(orchestrator_section(RESUMING), FRESH, DISPATCH), (
        "no sentence dispatches a fresh agent"
    )


def test_resuming_section_dispatches_the_fresh_agent_in_the_background(
    orchestrator_section, has_sentence_with
):
    assert has_sentence_with(orchestrator_section(RESUMING), r"(?i)background", DISPATCH), (
        "no sentence dispatches the agent in the background"
    )


def test_resuming_section_dispatches_an_agent_of_the_same_type(
    orchestrator_section, has_sentence_with
):
    assert has_sentence_with(orchestrator_section(RESUMING), r"(?i)\bsame\b.{0,20}?type\b"), (
        "no sentence dispatches an agent of the same type"
    )


def test_resuming_section_gives_the_fresh_dispatch_the_first_payload_and_the_resume(
    orchestrator_section, has_sentence_with
):
    assert has_sentence_with(
        orchestrator_section(RESUMING), r"(?i)\bfirst payload\b", r"(?i)\bresume\b"
    ), "no sentence gives the fresh dispatch the first payload plus what the resume carried"


def test_resuming_section_waits_for_the_fresh_agents_notification(
    orchestrator_section, has_sentence_with
):
    assert has_sentence_with(
        orchestrator_section(RESUMING), r"(?i)\bwait\w*", r"(?i)\bnotif\w*"
    ), "no sentence waits for the fresh agent's notification"


def test_resuming_section_records_the_round_in_the_ledger(orchestrator_section, has_sentence_with):
    assert has_sentence_with(orchestrator_section(RESUMING), LEDGER, r"(?i)\brounds?\b"), (
        "no sentence says the ledger records the round"
    )


def test_resuming_section_records_the_fallback_in_the_ledger(
    orchestrator_section, has_sentence_with
):
    assert has_sentence_with(
        orchestrator_section(RESUMING),
        LEDGER,
        r"(?i)(\bfall(s|ing)? ?back\b|\bfallback\b|\bfresh\b)",
    ), "no sentence says the fresh-dispatch fallback is recorded in the ledger"
