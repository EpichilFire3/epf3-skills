"""Every resume round is a fresh background dispatch: agents/ticket-orchestrator.md.

Spec rerun-radius, Addendum 4, Behaviour 52 (replaces 35 and 42): "The ticket orchestrator never
continues an agent with SendMessage. Where a stage's skill resumes the same agent (a `needs
surface` round, a needs-context answer, a gate or hygiene round, an implementer fix round), the
orchestrator dispatches a fresh agent of the same type in the background, with the first payload
plus what the resume would have carried, and waits for that agent's completion notification. The
ledger records the round and the fresh agent. The SendMessage tool is removed from the
orchestrator's tools."

Ticket #170 criteria: the instructions tell the orchestrator to dispatch a fresh background agent
with the first payload plus the resume payload and to wait for that agent's notification; its
tools list has no SendMessage and no instruction tells it to send a message to an agent; the stage
ledger records the round and the fresh agent. The ticket names the section "Resuming the agents
you dispatched" as where the fresh dispatch becomes the only path.

The seam is the agent definition: its `tools` list, the section "Resuming the agents you
dispatched", and, for the no-send rule, the whole file. Text is whitespace-collapsed first. "In
one sentence" means no `.`, `!` or `?` followed by whitespace falls between the phrases. Ledger
phrases are read from the resuming section only, because the Resume section already speaks of
the stage ledgers.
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


def test_ticket_orchestrator_definition_does_not_grant_send_message(orchestrator_tools):
    assert "SendMessage" not in orchestrator_tools, f"tools are {orchestrator_tools!r}"


def test_ticket_orchestrator_definition_grants_exactly_read_grep_glob_bash_and_agent(
    orchestrator_tools,
):
    assert sorted(orchestrator_tools) == sorted(["Read", "Grep", "Glob", "Bash", "Agent"])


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


def test_resuming_section_gives_the_fresh_agent_the_first_payload_plus_the_resume(
    orchestrator_section, has_sentence_with
):
    assert has_sentence_with(orchestrator_section(RESUMING), r"(?i)\bfirst payload\b", RESUME), (
        "no sentence gives the fresh agent the first payload plus the resume payload"
    )


def test_resuming_section_waits_for_the_fresh_agents_notification(
    orchestrator_section, has_sentence_with
):
    assert has_sentence_with(
        orchestrator_section(RESUMING), r"(?i)\bwait\w*", r"(?i)\bnotif\w*"
    ), "no sentence waits for the fresh agent's notification"


@pytest.mark.parametrize(
    "rule",
    [
        pytest.param(r"(?i)\bneeds[- ]surface\b", id="needs_surface_round"),
        pytest.param(r"(?i)\bneeds[- ]context\b", id="needs_context_answer"),
        pytest.param(r"(?i)\bgate\b", id="gate_round"),
        pytest.param(r"(?i)\bhygiene\b", id="hygiene_round"),
        pytest.param(r"(?i)\bfix (round|wave)s?\b", id="implementer_fix_round"),
    ],
)
def test_resuming_section_names_each_resume_rule(orchestrator_section, rule):
    assert re.search(rule, orchestrator_section(RESUMING)), f"{rule} is not named"


def test_resuming_section_records_the_round_in_the_ledger(orchestrator_section, has_sentence_with):
    assert has_sentence_with(orchestrator_section(RESUMING), LEDGER, r"(?i)\brounds?\b"), (
        "no sentence says the ledger records the round"
    )


def test_resuming_section_records_the_fresh_agent_in_the_ledger(
    orchestrator_section, has_sentence_with
):
    assert has_sentence_with(orchestrator_section(RESUMING), LEDGER, r"(?i)\b(fresh|new)\b"), (
        "no sentence says the ledger records the fresh agent"
    )
