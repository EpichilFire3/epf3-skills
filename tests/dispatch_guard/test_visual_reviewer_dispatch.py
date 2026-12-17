"""The dispatch guard admits the visual reviewer at the main thread and inside the ticket orchestrator.

Spec frontend-visual-suite, technical constraints "The visual reviewer is a pipeline role pinned to
opus" and "The dispatch guard admits the visual reviewer at the main thread and inside the ticket
orchestrator, and every list of pipeline roles names it."; ticket #206 criterion 14 ("Given a
dispatch of the visual reviewer from the main thread or from inside the ticket orchestrator, when
the dispatch guard checks it, then it is admitted on its pin."). The main thread is hook input with
no agent_type; inside the orchestrator agent_type is `ticket-orchestrator`. A dispatch on its pin
names opus or no model. Ruling 1 in the ledger: the role's agent type is `visual-reviewer`.
"""

import pytest

REFUSED = (0, "deny")
ALLOWED = (0, "allow")
VISUAL_REVIEWER = "visual-reviewer"

LEVELS = [None, "ticket-orchestrator"]
LEVEL_IDS = ["main_thread", "ticket_orchestrator"]

# (caller level, model): each level the criterion names, with the pin named and left out.
ON_ITS_PIN = [
    pytest.param(None, None, id="main_thread-no_model"),
    pytest.param(None, "opus", id="main_thread-opus"),
    pytest.param("ticket-orchestrator", None, id="ticket_orchestrator-no_model"),
    pytest.param("ticket-orchestrator", "opus", id="ticket_orchestrator-opus"),
]

TASK_PROMPT = "Ticket #128. Review the audit's tiles and report in your usual format."


@pytest.mark.parametrize("caller, model", ON_ITS_PIN)
def test_visual_reviewer_dispatch_on_its_pin_is_allowed(run_guard, verdict, caller, model):
    result = run_guard(VISUAL_REVIEWER, TASK_PROMPT, caller=caller, model=model)

    assert verdict(result) == ALLOWED


@pytest.mark.parametrize("caller", LEVELS, ids=LEVEL_IDS)
def test_visual_reviewer_dispatch_naming_the_ticket_ledgers_is_allowed(
    run_guard, verdict, ledger_prompt, caller
):
    result = run_guard(VISUAL_REVIEWER, ledger_prompt, caller=caller)

    assert verdict(result) == ALLOWED


def test_visual_reviewer_as_caller_is_refused(run_guard, verdict):
    result = run_guard("Explore", TASK_PROMPT, caller=VISUAL_REVIEWER)

    assert verdict(result) == REFUSED
