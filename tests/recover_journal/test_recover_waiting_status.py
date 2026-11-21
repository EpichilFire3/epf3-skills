"""How status labels an agent left in an old process, and a fork that finishes with a shell running.

Bug #135, review fix wave 1. Authorities:

- Ticket #135: "Status and the brief list an agent whose last event is `stop` with background work
  pending as "waiting (old process <pid>)", not as finished."
- Spec pause-resume, Behaviour 14: "Started by another process that is alive: still running in an
  orphan process. Listed and left alone." An orphan gets no rerun or retype hint.
- Spec pause-resume, Verification: "It is broken when an agent that finished is continued again";
  a fork has no hand-back tool, so a fork that stops has finished.

Seams: hook mode builds the journal from the events Claude Code sends, under the process CLAUDE_PID
names; `journal.py status` prints this session's unfinished agents as
`  [<status>] <role>: <type> <agent id>`; `summary(path, me)` reads the journal, loaded by path. The
old Claude process is a helper process that stays alive (orphan) or is ended (dead); the current
process is this test process, which writes the SessionStart process line on reload.
"""

import pytest

SESSION = "sess-129"
ORCHESTRATOR = "aorch135w"
IMPLEMENTER = "aimpl135w"
FORK = "afork135w"
WAITING = "Waiting on the full suite before the review."
SUITE = {
    "id": "bsuite135w",
    "type": "shell",
    "status": "running",
    "description": "full suite",
    "command": "uv run pytest",
}

AGENTS = [
    (ORCHESTRATOR, "ticket-orchestrator", "orchestrator", "Ticket: #76\nRun the chain."),
    (IMPLEMENTER, "implementer", "pipeline", "Ledger: .implement/76.md\nGo."),
]
AGENT_IDS = ["orchestrator", "pipeline_agent"]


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
def reloaded(hook_event, me):
    """The session reloaded into this process: SessionStart writes its process line."""

    def run():
        hook_event("SessionStart", me[0], source="resume")

    return run


def agent_lines(lines, agent):
    return [line for line in lines if agent in line]


@pytest.mark.parametrize(("agent", "agent_type", "role", "prompt"), AGENTS, ids=AGENT_IDS)
def test_status_labels_an_agent_waiting_in_a_live_old_process_with_that_process(
    dispatch, launch_suite, stop, doomed, reloaded, status_lines, agent, agent_type, role, prompt
):
    dispatch(agent, agent_type, prompt, doomed.pid)
    launch_suite(agent, agent_type, doomed.pid)
    stop(agent, agent_type, doomed.pid, WAITING, [SUITE])
    reloaded()

    lines = agent_lines(status_lines(SESSION), agent)

    assert len(lines) == 1, lines
    assert f"waiting (old process {doomed.pid})" in lines[0], lines[0]


@pytest.mark.parametrize(("agent", "agent_type", "role", "prompt"), AGENTS, ids=AGENT_IDS)
def test_status_gives_no_rerun_or_retype_hint_to_an_agent_waiting_in_a_live_old_process(
    dispatch, launch_suite, stop, doomed, reloaded, status_lines, agent, agent_type, role, prompt
):
    dispatch(agent, agent_type, prompt, doomed.pid)
    launch_suite(agent, agent_type, doomed.pid)
    stop(agent, agent_type, doomed.pid, WAITING, [SUITE])
    reloaded()

    lines = agent_lines(status_lines(SESSION), agent)

    assert len(lines) == 1 and lines[0].startswith(f"  [orphan] {role}: {agent_type} {agent}"), lines
    assert "-> run " not in lines[0] and " again" not in lines[0], lines[0]
    assert "-> retype" not in lines[0], lines[0]


@pytest.mark.parametrize(("agent", "agent_type", "role", "prompt"), AGENTS, ids=AGENT_IDS)
def test_status_gives_no_rerun_or_retype_hint_to_an_agent_running_in_a_live_old_process(
    dispatch, doomed, reloaded, status_lines, agent, agent_type, role, prompt
):
    dispatch(agent, agent_type, prompt, doomed.pid)
    reloaded()

    lines = agent_lines(status_lines(SESSION), agent)

    assert len(lines) == 1 and lines[0].startswith(f"  [orphan] {role}: {agent_type} {agent}"), lines
    assert "-> run " not in lines[0] and " again" not in lines[0], lines[0]
    assert "-> retype" not in lines[0], lines[0]


@pytest.mark.parametrize(
    "pending",
    [[SUITE], []],
    ids=["shell_still_running_at_stop", "shell_done_at_stop"],
)
def test_a_fork_that_launches_a_background_shell_and_stops_is_finished_after_its_process_is_gone(
    journal, journal_path, dispatch, launch_suite, stop, doomed, reloaded, me, pending
):
    dispatch(FORK, "fork", "Post the addendum notes.", doomed.pid)
    launch_suite(FORK, "fork", doomed.pid)
    stop(FORK, "fork", doomed.pid, "The addendum notes are posted on all five tickets.", pending)
    doomed.end()
    reloaded()

    result = journal.summary(journal_path, me)

    assert [(e["role"], e["status"]) for e in result["unfinished"] if e["agent"] == FORK] == []
