"""The dispatch journal records each dispatch's parent.

Spec two-level-orchestration, Behaviour 23: "The dispatch journal records, for each dispatch, the
agent id of the agent that made it, taken from the hook input. A dispatch from the main thread
records none." Ticket TLO-04 criterion 1: given a ticket orchestrator that dispatched an
implementer, when the journal is read, the implementer's entry carries the orchestrator's agent id
as parent and the orchestrator's entry carries none.

Seams: journal.py hook mode builds the journal; `state(read(path))[0]` is the journal read, a dict
of agent id -> record with key `parent` (ledger, Bundle). The dispatched agent's id is found in
`tool_response` under `agentId` or by the pattern `agentId: <id>` in a string response, for
tool_name "Agent" or "Task" (Bundle round 1, N1).
"""

import pytest

ORCHESTRATOR = "aorch129"
IMPLEMENTER = "aimpl129"
ORCHESTRATOR_PROMPT = "Ticket: #129\nRun the chain for this ticket to ship ready."
IMPLEMENTER_PROMPT = "Ledger: .epf3/implement/129.md\nImplement ticket 129."

CALL_FORMS = [
    pytest.param("Agent", {"agentId": IMPLEMENTER}, id="agent-tool-dict-response"),
    pytest.param("Task", {"agentId": IMPLEMENTER}, id="task-tool-dict-response"),
    pytest.param("Agent", f"Launched in the background.\nagentId: {IMPLEMENTER}", id="agent-tool-string-response"),
]


@pytest.fixture
def orchestrator_dispatched_implementer(dispatch, me):
    """The main thread dispatched a ticket orchestrator, which dispatched an implementer."""

    def arrange(tool_name="Agent", response=None):
        dispatch(ORCHESTRATOR, "ticket-orchestrator", ORCHESTRATOR_PROMPT, me[0])
        dispatch(
            IMPLEMENTER,
            "implementer",
            IMPLEMENTER_PROMPT,
            me[0],
            caller=(ORCHESTRATOR, "ticket-orchestrator"),
            ended=True,
            tool_name=tool_name,
            response=response,
        )

    return arrange


@pytest.mark.parametrize(("tool_name", "response"), CALL_FORMS)
def test_implementer_entry_carries_the_orchestrator_id_as_parent(
    journal, journal_path, orchestrator_dispatched_implementer, tool_name, response
):
    orchestrator_dispatched_implementer(tool_name, response)

    agents = journal.state(journal.read(journal_path)[0])[0]

    assert agents[IMPLEMENTER]["parent"] == ORCHESTRATOR


def test_orchestrator_entry_from_the_main_thread_carries_no_parent(
    journal, journal_path, orchestrator_dispatched_implementer
):
    orchestrator_dispatched_implementer()

    agents = journal.state(journal.read(journal_path)[0])[0]

    assert agents[ORCHESTRATOR].get("parent") is None
