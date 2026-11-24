"""The ticket orchestrator's resuming section: agents/ticket-orchestrator.md.

Spec rerun-radius, Behaviour 52 (Addendum 4, which replaces behaviours 35 and 42): "The ticket
orchestrator never continues an agent with SendMessage. Where a stage's skill resumes the same
agent (a `needs surface` round, a needs-context answer, a gate or hygiene round, an implementer
fix round), the orchestrator dispatches a fresh agent of the same type in the background, with the
first payload plus what the resume would have carried, and waits for that agent's completion
notification. The ledger records the round and the fresh agent. The SendMessage tool is removed
from the orchestrator's tools." The tests of behaviours 35 and 42 that this replaced (the
SendMessage grant, the send-failure fallback and its three causes, the send-only-in-this-run and
never-the-user rules) are retired; the absence of SendMessage is tested in
test_orchestrator_dispatches_fresh_agents.py.

The seam is the agent definition: its `tools` list, and the body section "Resuming the agents you
dispatched". Text is whitespace-collapsed first. A set of phrases "in one sentence" means no `.`,
`!` or `?` followed by whitespace falls between them. The body's Resume section already speaks of
resuming from the stage ledgers, so every ledger phrase here is read from the resuming section
only, never from the whole body.
"""

import re

import pytest

RESUMING = "resuming the agents you dispatched"

RESUME = r"(?i)\bresum\w*"
LEDGER = r"(?i)\bledgers?\b"
NEEDS_SURFACE = r"(?i)\bneeds[- ]surface\b"


def test_ticket_orchestrator_definition_keeps_the_earlier_tools(orchestrator_tools):
    missing = {"Read", "Grep", "Glob", "Bash", "Agent"} - set(orchestrator_tools)

    assert missing == set(), f"tools dropped: {sorted(missing)}"


def test_instructions_carry_the_resuming_section(orchestrator_headings):
    assert RESUMING in orchestrator_headings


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


def test_resuming_section_resumes_the_test_author_on_a_needs_surface_round(
    orchestrator_section, has_sentence_with
):
    assert has_sentence_with(orchestrator_section(RESUMING), NEEDS_SURFACE, RESUME), (
        "no sentence resumes the agent on a needs-surface round"
    )


def test_resuming_section_gives_the_fresh_dispatch_the_first_payload_and_the_resume(
    orchestrator_section, has_sentence_with
):
    assert has_sentence_with(
        orchestrator_section(RESUMING), r"(?i)\bfirst payload\b", r"(?i)\bresume\b"
    ), "no sentence gives the fresh dispatch the first payload plus what the resume carried"


def test_resuming_section_records_the_fallback_in_the_ledger(
    orchestrator_section, has_sentence_with
):
    assert has_sentence_with(
        orchestrator_section(RESUMING),
        LEDGER,
        r"(?i)(\bfall(s|ing)? ?back\b|\bfallback\b|\bfresh\b)",
    ), "no sentence says the fresh-dispatch fallback is recorded in the ledger"
