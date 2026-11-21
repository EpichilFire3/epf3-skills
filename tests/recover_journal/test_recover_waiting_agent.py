"""An agent that ends a turn to wait on its own background work has not finished.

Bug #135. The harness fires SubagentStop when a subagent "has finished responding", which includes
a turn the agent ends to wait for its own background shell; the shell's completion starts it again
(a new SubagentStart). A run that left background work of its own and handed nothing back is
waiting, not finished. A run that handed back its report, a fork (it has no hand-back tool), and a
wake from a leftover wait that ends at once have finished. The events are the ones the harness
sends: the agent's background Bash call, its SubagentHandback, and SubagentStop with the session's
`background_tasks`.

Spec pause-resume: Behaviour 14, "Started by another process that is alive: still running in an
orphan process. Listed and left alone." and "Started by a process that is gone: picked up";
Behaviour 26, the brief lists each session with unfinished dispatches; Verification, "It is broken
when [...] a dispatch running at the restart is missing from `/recover`'s report" and "when an agent
that finished is continued again".

Seams: hook mode builds the journal (the events Claude Code sends, under the process CLAUDE_PID
names); `summary(path, me)` and `brief_lines(start)` read it, loaded by path; `journal.py status`
prints it. The old Claude process is a helper process that stays alive (orphan) or is ended (dead);
the current process is this test process, which writes the SessionStart process line on reload.
"""

import os

import pytest

ORCHESTRATOR = "a87f5008ed7477652"
FORK = "afork135"
IMPLEMENTER = "aimpl76"
WAITING = "I'm waiting on ship's full suite before the review."
SUITE = {
    "id": "bsuite135",
    "type": "shell",
    "status": "running",
    "description": "full suite",
    "command": "uv run pytest",
}


@pytest.fixture
def launch_suite(hook_event):
    """The agent runs its suite in the background (a Bash call with run_in_background)."""

    def run(agent, agent_type, pid):
        hook_event(
            "PostToolUse",
            pid,
            tool_name="Bash",
            tool_input={"command": SUITE["command"], "run_in_background": True},
            tool_response={"backgroundTaskId": SUITE["id"]},
            agent_id=agent,
            agent_type=agent_type,
        )

    return run


@pytest.fixture
def stop(hook_event):
    """SubagentStop: the agent ended its turn; `pending` is what the harness still runs."""

    def run(agent, agent_type, pid, text, pending=()):
        hook_event(
            "SubagentStop",
            pid,
            agent_id=agent,
            agent_type=agent_type,
            last_assistant_message=text,
            background_tasks=list(pending),
            session_crons=[],
        )

    return run


@pytest.fixture
def waiting_orchestrator(dispatch, launch_suite, stop, doomed):
    """A background ticket orchestrator in the old process doomed.pid ended its turn to wait on
    its own suite and has not reported."""
    dispatch(ORCHESTRATOR, "ticket-orchestrator", "Ticket: #76\nRun the chain.", doomed.pid)
    launch_suite(ORCHESTRATOR, "ticket-orchestrator", doomed.pid)
    stop(ORCHESTRATOR, "ticket-orchestrator", doomed.pid, WAITING, [SUITE])
    return doomed


@pytest.fixture
def reloaded(hook_event, me):
    """The session reloaded into this process: SessionStart writes its process line."""

    def run():
        hook_event("SessionStart", me[0], source="resume")

    return run


def entries(result, agent):
    return [(e["role"], e["status"]) for e in result["unfinished"] if e["agent"] == agent]


def test_an_agent_waiting_on_its_own_background_work_in_a_live_old_process_is_an_orphan(
    journal, journal_path, waiting_orchestrator, reloaded, me
):
    reloaded()

    result = journal.summary(journal_path, me)

    assert entries(result, ORCHESTRATOR) == [("orchestrator", "orphan")]


def test_an_agent_waiting_when_its_process_died_is_dead_not_finished(
    journal, journal_path, waiting_orchestrator, reloaded, me
):
    waiting_orchestrator.end()
    reloaded()

    result = journal.summary(journal_path, me)

    assert entries(result, ORCHESTRATOR) == [("orchestrator", "dead")]


def test_status_lists_the_waiting_agent_instead_of_nothing_unfinished(
    waiting_orchestrator, reloaded, status_lines
):
    reloaded()

    lines = status_lines("sess-129")

    assert [line for line in lines if ORCHESTRATOR in line and line.startswith("  [orphan]")]
    assert "  nothing unfinished" not in lines


def test_the_brief_counts_the_session_of_a_waiting_agent(
    journal, checkout, waiting_orchestrator, reloaded, monkeypatch
):
    reloaded()
    monkeypatch.setenv("CLAUDE_PID", str(os.getpid()))

    lines = journal.brief_lines(str(checkout))

    assert [line for line in lines if "sess-129" in line and "1 unfinished" in line]


def test_a_waiting_stop_from_the_old_process_is_not_an_undelivered_report(
    journal, journal_path, dispatch, launch_suite, stop, doomed, reloaded, me
):
    dispatch(ORCHESTRATOR, "ticket-orchestrator", "Ticket: #76\nRun the chain.", doomed.pid)
    reloaded()
    launch_suite(ORCHESTRATOR, "ticket-orchestrator", doomed.pid)
    stop(ORCHESTRATOR, "ticket-orchestrator", doomed.pid, WAITING, [SUITE])

    result = journal.summary(journal_path, me)

    assert [a["agent"] for a in result["undelivered"]] == []
    assert entries(result, ORCHESTRATOR) == [("orchestrator", "orphan")]


def test_the_report_of_a_waiting_agent_that_then_finishes_in_the_old_process_is_undelivered(
    journal, journal_path, waiting_orchestrator, hook_event, stop, reloaded, me
):
    reloaded()
    pid = waiting_orchestrator.pid
    hook_event("SubagentStart", pid, agent_id=ORCHESTRATOR, agent_type="ticket-orchestrator")
    hook_event(
        "PreToolUse",
        pid,
        tool_name="SubagentHandback",
        tool_input={"message": "#76  ready, awaiting review"},
        agent_id=ORCHESTRATOR,
        agent_type="ticket-orchestrator",
    )
    stop(ORCHESTRATOR, "ticket-orchestrator", pid, "")

    result = journal.summary(journal_path, me)

    assert entries(result, ORCHESTRATOR) == []
    assert [(a["agent"], a["report"]) for a in result["undelivered"]] == [
        (ORCHESTRATOR, "#76  ready, awaiting review")
    ]


def test_a_fork_that_stops_without_a_hand_back_is_finished(
    journal, journal_path, dispatch, stop, doomed, reloaded, me
):
    dispatch(FORK, "fork", "Post the addendum notes.", doomed.pid)
    stop(FORK, "fork", doomed.pid, "The addendum notes are posted on all five tickets.")
    reloaded()

    result = journal.summary(journal_path, me)

    assert entries(result, FORK) == []


def test_a_wake_after_the_report_that_stops_without_one_is_still_finished(
    journal, journal_path, dispatch, launch_suite, hook_event, stop, doomed, reloaded, me
):
    """A leftover background wait wakes an agent that already reported; it ends at once."""
    dispatch(IMPLEMENTER, "implementer", "Ledger: .implement/76.md\nGo.", doomed.pid)
    launch_suite(IMPLEMENTER, "implementer", doomed.pid)
    hook_event(
        "PreToolUse",
        doomed.pid,
        tool_name="SubagentHandback",
        tool_input={"message": "#76  done"},
        agent_id=IMPLEMENTER,
        agent_type="implementer",
    )
    stop(IMPLEMENTER, "implementer", doomed.pid, "")
    hook_event("SubagentStart", doomed.pid, agent_id=IMPLEMENTER, agent_type="implementer")
    stop(IMPLEMENTER, "implementer", doomed.pid, "That notification is a leftover wait. The report has gone.")
    doomed.end()
    reloaded()

    result = journal.summary(journal_path, me)

    assert entries(result, IMPLEMENTER) == []


def test_a_continued_run_that_waits_on_its_own_suite_after_an_earlier_report_is_unfinished(
    journal, journal_path, dispatch, launch_suite, hook_event, stop, doomed, reloaded, me
):
    """Each run is tracked on its own (Behaviour 2): a fix wave sent by SendMessage after the first
    report starts a new run, which waits on its suite and has not reported."""
    dispatch(IMPLEMENTER, "implementer", "Ledger: .implement/76.md\nGo.", doomed.pid)
    hook_event(
        "PreToolUse",
        doomed.pid,
        tool_name="SubagentHandback",
        tool_input={"message": "#76  done"},
        agent_id=IMPLEMENTER,
        agent_type="implementer",
    )
    stop(IMPLEMENTER, "implementer", doomed.pid, "")
    hook_event("SubagentStart", doomed.pid, agent_id=IMPLEMENTER, agent_type="implementer")
    launch_suite(IMPLEMENTER, "implementer", doomed.pid)
    stop(IMPLEMENTER, "implementer", doomed.pid, "The fix is in. Waiting on the full suite.", [SUITE])
    reloaded()

    result = journal.summary(journal_path, me)

    assert entries(result, IMPLEMENTER) == [("pipeline", "orphan")]
