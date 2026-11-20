"""Recover's summary of a session journal, folded into trees by parent.

Seam: `summary(path, me)` from skills/recover/hooks/journal.py, loaded by path (ledger, Bundle). Its
`unfinished` list is what recover lists, each entry with `agent`, `role`, `status`, `cmd` and
`parent`. Spec two-level-orchestration, Behaviour 24: "Recover folds the journal into trees by that
parent id and acts on the topmost dead agent of each tree. [...] The children of a dead ticket
orchestrator are not listed on their own." Failure 30: an orchestrator that dies by "a restart, a
crash, a pause" is re-dispatched.

Values from Bundle round 1: role "orchestrator" for type ticket-orchestrator and "pipeline" for a
pipeline role; a prompt naming `.implement/129.md` records cmd `/implement 129`, one naming
`.implement-tests/130.md` records `/implement-tests 130`; a pause is a line
`{"ev": "stopped-by-pause", "agent": <id>}`, and a paused agent's status is "paused".
"""

import json

import pytest

ORCHESTRATOR = "aorch129"
IMPLEMENTER = "aimpl129"
MAIN_THREAD_PIPELINE = "apipe130"
ORCHESTRATOR_PROMPT = "Ticket: #129\nRun the chain for this ticket to ship ready."
IMPLEMENTER_PROMPT = "Ledger: .implement/129.md\nImplement ticket 129."
PIPELINE_PROMPT = "Ledger: .implement-tests/130.md\nWrite the tests for ticket 130."


def listed(result, *keys):
    """The unfinished entries projected onto `keys`, sorted, since the spec states no order."""
    return sorted(tuple(entry[key] for key in keys) for entry in result["unfinished"])


@pytest.fixture
def restart_journal(dispatch, doomed, journal_path):
    """A restart killed a ticket orchestrator and the implementer it dispatched, and a test-author
    dispatched from the main thread in the same session."""
    dispatch(ORCHESTRATOR, "ticket-orchestrator", ORCHESTRATOR_PROMPT, doomed.pid)
    dispatch(
        IMPLEMENTER,
        "implementer",
        IMPLEMENTER_PROMPT,
        doomed.pid,
        caller=(ORCHESTRATOR, "ticket-orchestrator"),
    )
    dispatch(MAIN_THREAD_PIPELINE, "test-author", PIPELINE_PROMPT, doomed.pid)
    doomed.end()
    return journal_path


def test_summary_of_an_empty_journal_lists_nothing(journal, tmp_path):
    path = tmp_path / "session-empty.jsonl"
    path.write_text("", encoding="utf-8")

    result = journal.summary(path, (None, None))

    assert (result["unfinished"], result["folded"]) == ([], [])


def test_recover_offers_the_dead_ticket_orchestrator(journal, restart_journal, me):
    result = journal.summary(restart_journal, me)

    offered = [(e["role"], e["status"]) for e in result["unfinished"] if e["agent"] == ORCHESTRATOR]
    assert offered == [("orchestrator", "dead")]


def test_recover_does_not_list_the_dead_orchestrators_implementer(journal, restart_journal, me):
    result = journal.summary(restart_journal, me)

    implementer_lines = [
        e for e in result["unfinished"] if e["agent"] == IMPLEMENTER or e["cmd"] == "/implement 129"
    ]
    assert implementer_lines == []


def test_recover_lists_a_dead_main_thread_pipeline_agent_with_its_own_command(
    journal, restart_journal, me
):
    result = journal.summary(restart_journal, me)

    pipeline = [
        (e["role"], e["status"], e["cmd"]) for e in result["unfinished"] if e["agent"] == MAIN_THREAD_PIPELINE
    ]
    assert pipeline == [("pipeline", "dead", "/implement-tests 130")]


def test_recover_lists_only_the_top_of_each_dead_orchestrator_tree(journal, dispatch, doomed, journal_path, me):
    dispatch("aorch201", "ticket-orchestrator", "Ticket: #201\nRun the chain.", doomed.pid)
    dispatch("aimpl201", "implementer", "Ledger: .implement/201.md\nGo.", doomed.pid, caller=("aorch201", "ticket-orchestrator"))
    dispatch("aorch202", "ticket-orchestrator", "Ticket: #202\nRun the chain.", doomed.pid)
    dispatch(
        "atest202", "test-author", "Ledger: .implement-tests/202.md\nGo.", doomed.pid, caller=("aorch202", "ticket-orchestrator")
    )
    doomed.end()

    result = journal.summary(journal_path, me)

    assert listed(result, "agent", "role", "status") == [
        ("aorch201", "orchestrator", "dead"),
        ("aorch202", "orchestrator", "dead"),
    ]


def test_recover_lists_a_paused_orchestrator_and_folds_its_child(journal, dispatch, doomed, journal_path, me):
    dispatch(ORCHESTRATOR, "ticket-orchestrator", ORCHESTRATOR_PROMPT, doomed.pid)
    dispatch(
        IMPLEMENTER, "implementer", IMPLEMENTER_PROMPT, doomed.pid, caller=(ORCHESTRATOR, "ticket-orchestrator")
    )
    doomed.end()
    with journal_path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps({"ev": "stopped-by-pause", "agent": ORCHESTRATOR}) + "\n")
        handle.write(json.dumps({"ev": "stopped-by-pause", "agent": IMPLEMENTER}) + "\n")

    result = journal.summary(journal_path, me)

    assert listed(result, "agent", "role", "status") == [(ORCHESTRATOR, "orchestrator", "paused")]
