"""Which /implement forms run two-level orchestration.

Expected values come from spec two-level-orchestration, Behaviour 1 and 2, and ticket TLO-05
criteria 1 and 8: `/implement epic <e>` runs each ticket's chain inside its own ticket
orchestrator (agent type `ticket-orchestrator`) and none of it on the main thread, while
`/implement <n>` and `/implement <n> <m> ...` keep the Chain on the main thread. The skill states
the epic behaviour under "Epic orchestration"; its Input and Mode sections say which commands use it.
"""

import re

import pytest

THREAD = r"(main thread|this thread|here)"
NEGATED_MAIN_THREAD = (
    rf"\b(not|never|none|no)\b[^.]*\b{THREAD}\b|\b{THREAD}\b[^.]*\b(not|never|none|no)\b"
)

NO_TICKET_ORCHESTRATOR_DISPATCHED = (
    r"\b(no|not|never|without)\b[^.]*\bdispatch[^.]*\bticket[- ]orchestrator"
    r"|\bdispatch[^.]*\bno ticket[- ]orchestrator"
    r"|\bno ticket[- ]orchestrator\b[^.]*\bdispatch"
)


def test_implement_skill_has_an_epic_orchestration_section(implement_headings):
    assert "epic orchestration" in implement_headings


@pytest.mark.parametrize("title", ["input", "mode"], ids=["input", "mode"])
def test_input_and_mode_name_the_epic_command(implement_section, title):
    assert re.search(r"\bepic\b", implement_section(title), re.IGNORECASE), (
        f"the {title} section does not name the epic form"
    )


def test_epic_section_dispatches_the_ticket_orchestrator_agent(epic_text):
    assert re.search(r"\bticket-orchestrator\b", epic_text), "`ticket-orchestrator` is not named"


def test_epic_section_keeps_the_chain_off_the_main_thread(epic_text):
    assert re.search(NEGATED_MAIN_THREAD, epic_text, re.IGNORECASE), (
        "no sentence keeps the chain's stages off the main thread"
    )


def test_ticket_number_forms_keep_the_chain_on_the_main_thread(paragraph_with_in):
    assert paragraph_with_in(["input", "mode"], NO_TICKET_ORCHESTRATOR_DISPATCHED), (
        "Input and Mode do not dispatch no ticket orchestrator for the ticket-number forms"
    )
