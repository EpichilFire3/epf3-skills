"""The current session is told when an agent of an old Claude process has reported.

Ticket #136. "A hook in the current process (UserPromptSubmit, Stop, or a session-brief line)
prints `undelivered report from <agent>, type /recover` while the recover journal holds an
old-process report with no delivered line." Acceptance criteria:

- a report and no delivered line, from an agent of a live or dead old process: the next prompt gets
  one line naming the agent and saying to type /recover;
- once /recover delivered it (`journal.py delivered <agent>`), the line no longer appears;
- a stop that only ends a turn waiting on the agent's own background work (#135) is not a report,
  so no notice;
- the notice never delivers the report itself; /recover stays the one place reports are handed over.

Seams: hook mode builds the journal from the events Claude Code sends, under the process CLAUDE_PID
names; the UserPromptSubmit hook call is the observation, its stdout holding the notice (plain or
wrapped in hook JSON, so a notice is matched anywhere in stdout); `summary(path, me)` reads the
journal's undelivered reports, loaded by path. The old Claude process is the conftest helper process,
kept alive or ended; the current process is this test process, which writes the SessionStart process
line on reload.
"""

import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

JOURNAL = Path(__file__).resolve().parents[2] / "skills" / "recover" / "hooks" / "journal.py"
SESSION = "sess-129"
IMPLEMENTER = "aimpl136"
HELPER = "ahelp136"
ORCHESTRATOR = "aorch136"
REPORT = "#76  done, notice-report-body-136"
HELPER_REPORT = "Seven tickets are open, helper-report-body-136."
WAITING = "Waiting on the full suite before the review."
SUITE = {
    "id": "bsuite136",
    "type": "shell",
    "status": "running",
    "description": "full suite",
    "command": "uv run pytest",
}

NOTICE = re.compile(r"undelivered report from ([^\n\"\\]*?), type /recover")


def stays_alive(process):
    return None


def ends(process):
    process.end()


OLD_PROCESS = [stays_alive, ends]
OLD_PROCESS_IDS = ["live_old_process", "dead_old_process"]


def notices(stdout):
    """The `<agent>` slot of every notice in the hook's stdout."""
    return NOTICE.findall(stdout)


def named(stdout, agents):
    """For each notice, the agent IDs of `agents` it names, sorted."""
    return sorted([agent for agent in agents if agent in notice] for notice in notices(stdout))


@pytest.fixture
def reported(dispatch, hook_event, stop):
    """An agent dispatched under process `pid` hands back `message` and stops. `after_dispatch`
    runs between the dispatch and the report: the journal exists from the dispatch on, so the
    session's reload (its SessionStart process line) lands before the old process's report."""

    def run(agent, agent_type, prompt, pid, message, after_dispatch=None):
        dispatch(agent, agent_type, prompt, pid)
        if after_dispatch is not None:
            after_dispatch()
        hook_event(
            "PreToolUse",
            pid,
            tool_name="SubagentHandback",
            tool_input={"message": message},
            agent_id=agent,
            agent_type=agent_type,
        )
        stop(agent, agent_type, pid, "")

    return run


@pytest.fixture
def prompt_submit(hook_event, me):
    """The user submits a prompt in the current session, under the current process."""

    def run():
        return hook_event("UserPromptSubmit", me[0], prompt="What is next?")

    return run


@pytest.fixture
def delivered(checkout, me):
    """`journal.py delivered <agent>...` as /recover runs it in the current session."""

    def run(*agents):
        return subprocess.run(
            [sys.executable, str(JOURNAL), "delivered", *agents],
            cwd=str(checkout),
            env={
                **os.environ,
                "CLAUDE_PROJECT_DIR": str(checkout),
                "CLAUDE_CODE_SESSION_ID": SESSION,
                "CLAUDE_PID": str(me[0]),
            },
            capture_output=True,
            text=True,
            check=False,
            timeout=60,
        )

    return run


@pytest.mark.parametrize("finish", OLD_PROCESS, ids=OLD_PROCESS_IDS)
def test_a_prompt_names_an_undelivered_old_process_report_and_says_to_type_recover(
    reported, doomed, reloaded, prompt_submit, finish
):
    reported(
        IMPLEMENTER,
        "implementer",
        "Ledger: .epf3/implement/76.md\nGo.",
        doomed.pid,
        REPORT,
        after_dispatch=reloaded,
    )
    finish(doomed)

    result = prompt_submit()

    assert named(result.stdout, [IMPLEMENTER]) == [[IMPLEMENTER]], result.stdout


def test_a_prompt_gives_one_notice_per_agent_with_an_undelivered_report(
    reported, doomed, reloaded, prompt_submit
):
    reported(
        IMPLEMENTER,
        "implementer",
        "Ledger: .epf3/implement/76.md\nGo.",
        doomed.pid,
        REPORT,
        after_dispatch=reloaded,
    )
    reported(HELPER, "general-purpose", "Summarise the open tickets.", doomed.pid, HELPER_REPORT)

    result = prompt_submit()

    assert named(result.stdout, [IMPLEMENTER, HELPER]) == [[HELPER], [IMPLEMENTER]], result.stdout


def test_a_prompt_gives_no_notice_for_a_report_recover_delivered(
    reported, doomed, reloaded, delivered, prompt_submit
):
    reported(IMPLEMENTER, "implementer", "Ledger: .epf3/implement/76.md\nGo.", doomed.pid, REPORT)
    doomed.end()
    reloaded()
    delivered(IMPLEMENTER)

    result = prompt_submit()

    assert "undelivered report" not in result.stdout, result.stdout


def test_a_prompt_still_names_the_report_recover_has_not_delivered(
    reported, doomed, reloaded, delivered, prompt_submit
):
    reported(
        IMPLEMENTER,
        "implementer",
        "Ledger: .epf3/implement/76.md\nGo.",
        doomed.pid,
        REPORT,
        after_dispatch=reloaded,
    )
    reported(HELPER, "general-purpose", "Summarise the open tickets.", doomed.pid, HELPER_REPORT)
    doomed.end()
    delivered(IMPLEMENTER)

    result = prompt_submit()

    assert named(result.stdout, [IMPLEMENTER, HELPER]) == [[HELPER]], result.stdout


@pytest.mark.parametrize("finish", OLD_PROCESS, ids=OLD_PROCESS_IDS)
def test_a_prompt_gives_no_notice_for_an_agent_waiting_on_its_own_background_work(
    dispatch, launch_suite, stop, doomed, reloaded, prompt_submit, finish
):
    dispatch(ORCHESTRATOR, "ticket-orchestrator", "Ticket: #76\nRun the chain.", doomed.pid)
    launch_suite(ORCHESTRATOR, "ticket-orchestrator", doomed.pid, SUITE)
    stop(ORCHESTRATOR, "ticket-orchestrator", doomed.pid, WAITING, [SUITE])
    finish(doomed)
    reloaded()

    result = prompt_submit()

    assert "undelivered report" not in result.stdout, result.stdout


def test_a_prompt_names_only_the_agent_that_reported_beside_one_that_waits(
    dispatch, launch_suite, stop, reported, doomed, reloaded, prompt_submit
):
    dispatch(ORCHESTRATOR, "ticket-orchestrator", "Ticket: #76\nRun the chain.", doomed.pid)
    launch_suite(ORCHESTRATOR, "ticket-orchestrator", doomed.pid, SUITE)
    stop(ORCHESTRATOR, "ticket-orchestrator", doomed.pid, WAITING, [SUITE])
    reported(
        IMPLEMENTER,
        "implementer",
        "Ledger: .epf3/implement/76.md\nGo.",
        doomed.pid,
        REPORT,
        after_dispatch=reloaded,
    )

    result = prompt_submit()

    assert named(result.stdout, [IMPLEMENTER, ORCHESTRATOR]) == [[IMPLEMENTER]], result.stdout


def test_the_notice_does_not_carry_the_report_text(reported, doomed, reloaded, prompt_submit):
    reported(
        IMPLEMENTER,
        "implementer",
        "Ledger: .epf3/implement/76.md\nGo.",
        doomed.pid,
        REPORT,
        after_dispatch=reloaded,
    )
    doomed.end()

    result = prompt_submit()

    assert named(result.stdout, [IMPLEMENTER]) == [[IMPLEMENTER]], result.stdout
    assert "notice-report-body-136" not in result.stdout, result.stdout


def test_a_prompt_leaves_the_report_undelivered_for_recover(
    journal, journal_path, reported, doomed, reloaded, prompt_submit, me
):
    reported(
        IMPLEMENTER,
        "implementer",
        "Ledger: .epf3/implement/76.md\nGo.",
        doomed.pid,
        REPORT,
        after_dispatch=reloaded,
    )
    doomed.end()
    prompt_submit()

    result = journal.summary(journal_path, me)

    assert [(a["agent"], a["report"]) for a in result["undelivered"]] == [(IMPLEMENTER, REPORT)]


def test_a_prompt_gives_no_notice_for_a_report_from_the_current_process(
    reported, me, prompt_submit
):
    reported(IMPLEMENTER, "implementer", "Ledger: .epf3/implement/76.md\nGo.", me[0], REPORT)

    result = prompt_submit()

    assert "undelivered report" not in result.stdout, result.stdout


def test_a_prompt_in_a_session_without_a_journal_exits_0_with_no_notice(prompt_submit):
    result = prompt_submit()

    assert (result.returncode, notices(result.stdout)) == (0, []), result.stderr
