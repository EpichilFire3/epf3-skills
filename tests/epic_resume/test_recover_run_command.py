"""The command recover names for a dead ticket orchestrator.

Seam: `run_command(session) -> str` and `rerun_hint(session) -> str` in
skills/recover/hooks/journal.py, loaded by path (ledger, Bundle). Spec two-level-orchestration,
Behaviour 41: "Recover (24) names the run's command for a dead tree whose topmost agent is a ticket
orchestrator." Ticket TLO-08 criterion 4: the command is `/implement epic <e>` or `/one-shot <slug>`.

Values from the Bundle: the repo root is CLAUDE_PROJECT_DIR, else the cwd. `run_command` returns
`/one-shot <slug>` when `<root>/.oneshot/active.json` is JSON whose `session` equals the argument
and has a `slug`; else `/implement epic <e>` when exactly one `<root>/.implement/epic-<e>.md` has a
line `Status: running`; else the literal `/implement epic <e> or /one-shot <slug>`. `rerun_hint`
returns ` -> run <command> again; it re-dispatches this orchestrator, which resumes from the stage
ledgers`.

`python3 journal.py status` (Bundle round 1) prints to stdout, from the journals under
`<root>/.dispatch/<session>.jsonl`, this session (CLAUDE_CODE_SESSION_ID) first: each unfinished
agent as `  [<status>] <role>: <type> <agent id>`, an orchestrator line followed directly by
`rerun_hint(mine)`. Each other session with unfinished work gets a header `OTHER SESSION ...` and
`  <role>: <type> <agent id>` per agent; an orchestrator line gets `rerun_hint(<that session>)` only
when that session's process is gone. The journal lines are written through journal.py's hook mode,
in the shape tests/recover_journal/conftest.py uses: an agent recorded under a process that then
ends is dead.
"""

import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
JOURNAL = REPO / "skills" / "recover" / "hooks" / "journal.py"
SESSION = "sess-133"
SLUG = "two-level-orchestration"
BOTH_FORMS = "/implement epic <e> or /one-shot <slug>"

ACTIVE = ".oneshot/active.json"
BOUND = json.dumps({"session": SESSION, "slug": SLUG})
EPIC_120 = ".implement/epic-120.md"
EPIC_121 = ".implement/epic-121.md"
EPIC_110 = ".implement/epic-110.md"
RUNNING = "# Epic #120\n\nStatus: running\nBase: c5ca3f9\n"
FINISHED = "# Epic #110\n\nStatus: done\nBase: a05680e\n"


@pytest.fixture
def project(tmp_path, monkeypatch):
    """An empty repo root, named by CLAUDE_PROJECT_DIR."""
    root = tmp_path / "project"
    root.mkdir()
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(root))
    return root


@pytest.fixture
def journal():
    """journal.py loaded as a module by its path."""
    spec = importlib.util.spec_from_file_location("epf3_recover_journal", JOURNAL)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def write_files(root, files):
    for relative, content in files.items():
        path = root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")


@pytest.mark.parametrize(
    ("files", "expected"),
    [
        ({ACTIVE: BOUND}, f"/one-shot {SLUG}"),
        ({ACTIVE: BOUND, EPIC_120: RUNNING}, f"/one-shot {SLUG}"),
        ({ACTIVE: json.dumps({"session": "sess-other", "slug": SLUG}), EPIC_120: RUNNING}, "/implement epic 120"),
        ({ACTIVE: json.dumps({"session": SESSION}), EPIC_120: RUNNING}, "/implement epic 120"),
        ({ACTIVE: json.dumps({"slug": SLUG}), EPIC_120: RUNNING}, "/implement epic 120"),
        ({ACTIVE: '{"session": "sess-133", "slug": ', EPIC_120: RUNNING}, "/implement epic 120"),
        ({ACTIVE: json.dumps([SESSION, SLUG]), EPIC_120: RUNNING}, "/implement epic 120"),
        ({EPIC_120: RUNNING}, "/implement epic 120"),
        ({EPIC_120: RUNNING, EPIC_110: FINISHED}, "/implement epic 120"),
        ({EPIC_120: RUNNING, EPIC_121: RUNNING}, BOTH_FORMS),
        ({EPIC_110: FINISHED}, BOTH_FORMS),
        ({".implement/133.md": "# implement #133\n\nStatus: running\n"}, BOTH_FORMS),
        ({}, BOTH_FORMS),
    ],
    ids=[
        "oneshot_bound_to_this_session",
        "oneshot_wins_over_a_running_epic_ledger",
        "oneshot_of_another_session",
        "active_without_slug",
        "active_without_session",
        "active_not_json",
        "active_is_a_json_list",
        "one_running_epic_ledger",
        "one_running_among_finished",
        "two_running_epic_ledgers",
        "epic_ledger_not_running",
        "running_ticket_ledger_is_not_an_epic_ledger",
        "nothing_on_disk",
    ],
)
def test_run_command_reads_the_run_from_disk(project, journal, files, expected):
    write_files(project, files)

    assert journal.run_command(SESSION) == expected


def test_run_command_reads_the_cwd_without_claude_project_dir(tmp_path, monkeypatch, journal):
    root = tmp_path / "cwd-root"
    write_files(root, {EPIC_120: RUNNING})
    monkeypatch.delenv("CLAUDE_PROJECT_DIR", raising=False)
    monkeypatch.chdir(root)

    assert journal.run_command(SESSION) == "/implement epic 120"


def test_run_command_prefers_claude_project_dir_over_the_cwd(project, tmp_path, monkeypatch, journal):
    write_files(project, {ACTIVE: BOUND})
    elsewhere = tmp_path / "elsewhere"
    write_files(elsewhere, {EPIC_120: RUNNING})
    monkeypatch.chdir(elsewhere)

    assert journal.run_command(SESSION) == f"/one-shot {SLUG}"


@pytest.mark.parametrize(
    ("files", "expected"),
    [
        (
            {ACTIVE: BOUND},
            " -> run /one-shot two-level-orchestration again; it re-dispatches this orchestrator,"
            " which resumes from the stage ledgers",
        ),
        (
            {EPIC_120: RUNNING},
            " -> run /implement epic 120 again; it re-dispatches this orchestrator,"
            " which resumes from the stage ledgers",
        ),
        (
            {},
            " -> run /implement epic <e> or /one-shot <slug> again; it re-dispatches this orchestrator,"
            " which resumes from the stage ledgers",
        ),
    ],
    ids=["oneshot", "epic", "both_forms"],
)
def test_rerun_hint_names_the_command(project, journal, files, expected):
    write_files(project, files)

    assert journal.rerun_hint(SESSION) == expected


# `status`: the hint on each dead ticket-orchestrator line, for this session and for others.

OTHER_SESSION = "sess-134"
OTHER_SLUG = "other-run"
HINT_TAIL = " again; it re-dispatches this orchestrator, which resumes from the stage ledgers"

GIT = (
    "git",
    "-c",
    "user.name=epf3 test",
    "-c",
    "user.email=epf3-test@example.invalid",
    "-c",
    "core.hooksPath=/dev/null",
    "-c",
    "commit.gpgsign=false",
    "-c",
    "init.defaultBranch=main",
)


@pytest.fixture
def home(tmp_path, monkeypatch):
    path = tmp_path / "home"
    path.mkdir()
    monkeypatch.setenv("HOME", str(path))
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", "/dev/null")
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    monkeypatch.setenv("PYTHONDONTWRITEBYTECODE", "1")
    for name in (
        "GIT_DIR",
        "GIT_WORK_TREE",
        "GIT_INDEX_FILE",
        "GIT_COMMON_DIR",
        "XDG_STATE_HOME",
        "CLAUDE_PROJECT_DIR",
        "CLAUDE_PID",
        "CLAUDE_CODE_SESSION_ID",
    ):
        monkeypatch.delenv(name, raising=False)
    return path


@pytest.fixture
def checkout(tmp_path, home):
    """A main checkout: a git repository with one empty commit."""
    root = tmp_path / "repo"
    subprocess.run([*GIT, "init", "-q", "-b", "main", str(root)], check=True, capture_output=True)
    subprocess.run(
        [*GIT, "-C", str(root), "commit", "-q", "--allow-empty", "-m", "start"], check=True, capture_output=True
    )
    return root.resolve()


@pytest.fixture
def record(checkout):
    """Record one main-thread dispatch in `session`'s journal through journal.py's hook mode, as
    Claude Code reports it: SubagentStart for the new agent, then the PostToolUse of the Agent call,
    run under the Claude process `pid`. The call carries no description."""

    def send(session, pid, event, **fields):
        payload = {"hook_event_name": event, "session_id": session, "cwd": str(checkout), **fields}
        subprocess.run(
            [sys.executable, str(JOURNAL)],
            cwd=str(checkout),
            input=json.dumps(payload),
            env={**os.environ, "CLAUDE_PID": str(pid)},
            capture_output=True,
            text=True,
            check=False,
            timeout=60,
        )

    def run(session, agent, agent_type, prompt, pid):
        send(session, pid, "SubagentStart", agent_id=agent, agent_type=agent_type)
        send(
            session,
            pid,
            "PostToolUse",
            tool_name="Agent",
            tool_input={"prompt": prompt, "subagent_type": agent_type},
            tool_response={"agentId": agent},
        )

    return run


class _DoomedProcess:
    """A helper process alive until `end()`, so agents recorded under it become dead."""

    def __init__(self):
        self.proc = subprocess.Popen(
            [sys.executable, "-c", "import sys; sys.stdin.read()"],
            stdin=subprocess.PIPE,
        )
        self.pid = self.proc.pid

    def end(self):
        self.proc.stdin.close()
        self.proc.wait(timeout=60)


@pytest.fixture
def doomed():
    process = _DoomedProcess()
    yield process
    process.proc.kill()
    process.proc.wait(timeout=60)


@pytest.fixture
def status_lines(checkout):
    """Run `journal.py status` as session SESSION with the checkout as the repo root; stdout lines."""

    def run():
        result = subprocess.run(
            [sys.executable, str(JOURNAL), "status"],
            cwd=str(checkout),
            env={**os.environ, "CLAUDE_PROJECT_DIR": str(checkout), "CLAUDE_CODE_SESSION_ID": SESSION},
            capture_output=True,
            text=True,
            check=False,
            timeout=60,
        )
        return result.stdout.splitlines()

    return run


@pytest.mark.parametrize(
    ("files", "expected"),
    [
        (
            {ACTIVE: BOUND},
            "  [dead] orchestrator: ticket-orchestrator aorch133 -> run /one-shot two-level-orchestration"
            + HINT_TAIL,
        ),
        (
            {EPIC_120: RUNNING},
            "  [dead] orchestrator: ticket-orchestrator aorch133 -> run /implement epic 120" + HINT_TAIL,
        ),
        (
            {},
            "  [dead] orchestrator: ticket-orchestrator aorch133 -> run /implement epic <e> or /one-shot <slug>"
            + HINT_TAIL,
        ),
    ],
    ids=["oneshot", "epic", "both_forms"],
)
def test_status_names_the_run_command_on_this_sessions_dead_ticket_orchestrator(
    checkout, record, doomed, status_lines, files, expected
):
    write_files(checkout, files)
    record(SESSION, "aorch133", "ticket-orchestrator", "Ticket: #133\nRun the chain.", doomed.pid)
    doomed.end()

    assert expected in status_lines()


def test_status_adds_no_hint_to_a_dead_pipeline_line(checkout, record, doomed, status_lines):
    write_files(checkout, {ACTIVE: BOUND})
    record(SESSION, "apipe133", "test-author", "Ledger: .implement-tests/133.md\nGo.", doomed.pid)
    doomed.end()

    lines = [line for line in status_lines() if "apipe133" in line]

    assert len(lines) == 1 and lines[0].startswith("  [dead] pipeline: test-author apipe133"), lines
    assert "re-dispatches this orchestrator" not in lines[0] and "-> run " not in lines[0], lines[0]


def test_status_names_the_other_sessions_command_when_its_process_is_gone(checkout, record, doomed, status_lines):
    write_files(checkout, {ACTIVE: json.dumps({"session": OTHER_SESSION, "slug": OTHER_SLUG})})
    record(OTHER_SESSION, "aorch134", "ticket-orchestrator", "Ticket: #134\nRun the chain.", doomed.pid)
    doomed.end()

    assert "  orchestrator: ticket-orchestrator aorch134 -> run /one-shot other-run" + HINT_TAIL in status_lines()


def test_status_adds_no_hint_for_another_session_whose_process_is_alive(checkout, record, status_lines):
    write_files(checkout, {ACTIVE: json.dumps({"session": OTHER_SESSION, "slug": OTHER_SLUG})})
    record(OTHER_SESSION, "aorch135", "ticket-orchestrator", "Ticket: #135\nRun the chain.", os.getpid())

    assert [line for line in status_lines() if "aorch135" in line] == ["  orchestrator: ticket-orchestrator aorch135"]
