"""Harness for the dispatch journal: skills/recover/hooks/journal.py.

Spec two-level-orchestration, Behaviour 23 to 25 and Failure 30. The seams (ledger, Bundle and
Bundle round 1):

- hook mode, `python3 <script>` with the hook JSON on stdin, which appends one JSON line per event
  to `.epf3/dispatch/<session_id>.jsonl` under the main checkout of the git repo holding the input's
  `cwd`, and exits 0 on every failure;
- the module functions `read`, `state` and `summary`, loaded by path with importlib (the hook runs
  only under `__main__`).

Each test gets its own temporary git repository as the main checkout and a temporary home, so no
test reaches the real `.epf3/dispatch/` folder.

Processes (Bundle round 1, N3): start lines record the pid and start time of the process named by
CLAUDE_PID when that process exists. A test makes an agent live by recording it under this test
process and passing this process as `me`; it makes an agent dead by recording it under a helper
process that is then ended, so the recorded process is gone.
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
SESSION = "sess-129"
DISPATCH_DIR = ".epf3/dispatch"


def _load_event_model():
    """tests/hook_event_model.py, the shared model every hook input is taken from (spec
    dispatch-binding-and-test-edits, Behaviour 19 to 21), loaded by path."""
    spec = importlib.util.spec_from_file_location("recover_journal_event_model", REPO / "tests" / "hook_event_model.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


event_model = _load_event_model()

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


def _git(*args):
    return subprocess.run([*GIT, *args], check=True, capture_output=True, text=True).stdout.strip()


def process_start(pid):
    """A process's start time in clock ticks, /proc/<pid>/stat field 22, as a string (N3)."""
    stat = Path(f"/proc/{pid}/stat").read_text(encoding="utf-8")
    return stat[stat.rindex(")") + 2 :].split()[19]


@pytest.fixture
def journal():
    """journal.py loaded as a module by its path."""
    spec = importlib.util.spec_from_file_location("epf3_recover_journal", JOURNAL)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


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
    ):
        monkeypatch.delenv(name, raising=False)
    return path


@pytest.fixture
def checkout(tmp_path, home):
    """A main checkout: a git repository with one empty commit."""
    root = tmp_path / "repo"
    _git("init", "-q", "-b", "main", str(root))
    _git("-C", str(root), "commit", "-q", "--allow-empty", "-m", "start")
    return root.resolve()


@pytest.fixture
def run_hook(checkout):
    """Run journal.py in hook mode with `stdin_text` on stdin, from inside the checkout."""

    def run(stdin_text):
        return subprocess.run(
            [sys.executable, str(JOURNAL)],
            cwd=str(checkout),
            input=stdin_text,
            capture_output=True,
            text=True,
            check=False,
            timeout=60,
        )

    return run


@pytest.fixture
def status_lines(checkout):
    """Run `journal.py status` as `session` (CLAUDE_CODE_SESSION_ID) with the checkout as the repo
    root (CLAUDE_PROJECT_DIR); the stdout lines."""

    def run(session):
        result = subprocess.run(
            [sys.executable, str(JOURNAL), "status"],
            cwd=str(checkout),
            env={**os.environ, "CLAUDE_PROJECT_DIR": str(checkout), "CLAUDE_CODE_SESSION_ID": session},
            capture_output=True,
            text=True,
            check=False,
            timeout=60,
        )
        return result.stdout.splitlines()

    return run


@pytest.fixture
def journal_files(checkout):
    """The session journals under the checkout's dispatch working folder (`.epf3/dispatch/`), as
    relative paths."""

    def files():
        return sorted(str(path.relative_to(checkout)) for path in checkout.glob(f"{DISPATCH_DIR}/*.jsonl"))

    return files


@pytest.fixture
def journal_path(checkout):
    """The journal of the session every test dispatches in."""
    return checkout / DISPATCH_DIR / f"{SESSION}.jsonl"


@pytest.fixture
def send_event(checkout):
    """Send one event built by the shared event model to the journal hook, run under the Claude
    process `pid` (CLAUDE_PID)."""

    def send(event, pid):
        return subprocess.run(
            [sys.executable, str(JOURNAL)],
            cwd=str(checkout),
            input=json.dumps(event),
            env={**os.environ, "CLAUDE_PID": str(pid)},
            capture_output=True,
            text=True,
            check=False,
            timeout=60,
        )

    return send


@pytest.fixture
def dispatch(send_event, checkout):
    """Record one dispatch in the order the harness sends its events (the model's scenarios).

    A main-thread dispatch is the background order: SubagentStart, then the returned Agent call, which
    carries no `agent_id` of its own. A dispatch made from inside an agent (`caller`, as (agent_id,
    agent_type)) is the nested order: SubagentStart, the child's stop when it ends, and only then the
    returned Agent call, carrying the caller's `agent_id` and `agent_type`. By default the nested
    child is still running, so only its SubagentStart has been sent and its returned call has not
    landed; `ended=True` sends the whole order. `session` records the dispatch in another session's
    journal than SESSION; `described=False` sends the Agent call with no `description`; `tool_name`
    and `response` change the returned call."""

    def run(
        agent,
        agent_type,
        prompt,
        pid,
        caller=None,
        tool_name="Agent",
        response=None,
        session=None,
        described=True,
        ended=False,
    ):
        session_id = SESSION if session is None else session
        child = (agent, agent_type)
        if caller is None:
            events = event_model.main_thread_dispatch(session_id, checkout, child, prompt)
        else:
            events = event_model.nested_dispatch(session_id, checkout, caller, child, prompt)
            events = {True: events, False: events[:1]}[ended]
        for event in events:
            if event.get("tool_name") == "Agent":
                event["tool_name"] = tool_name
                if response is not None:
                    event["tool_response"] = response
                if not described:
                    del event["tool_input"]["description"]
            send_event(event, pid)

    return run


@pytest.fixture
def launch_suite(send_event, checkout):
    """The agent runs `task`'s command in the background (a Bash call with run_in_background); the
    harness answers with `task`'s id as the background task id."""

    def run(agent, agent_type, pid, task):
        event = event_model.tool_returned(
            SESSION,
            checkout,
            "Bash",
            {"command": task["command"], "run_in_background": True},
            {"backgroundTaskId": task["id"]},
            agent_id=agent,
            agent_type=agent_type,
        )
        send_event(event, pid)

    return run


@pytest.fixture
def stop(send_event, checkout):
    """SubagentStop: the agent ended its turn; `pending` is what the harness still runs."""

    def run(agent, agent_type, pid, text, pending=()):
        event = event_model.subagent_stop(
            SESSION,
            checkout,
            agent,
            agent_type,
            last_assistant_message=text,
            background_tasks=list(pending),
            session_crons=[],
        )
        send_event(event, pid)

    return run


@pytest.fixture
def hand_back(send_event, checkout):
    """The agent calls SubagentHandback with `message`: its report."""

    def run(agent, agent_type, pid, message):
        event = event_model.tool_call(
            SESSION, checkout, "SubagentHandback", {"message": message}, agent_id=agent, agent_type=agent_type
        )
        send_event(event, pid)

    return run


@pytest.fixture
def restart_agent(send_event, checkout):
    """The harness starts the agent again (a wake from its background work, a message to it)."""

    def run(agent, agent_type, pid):
        send_event(event_model.subagent_start(SESSION, checkout, agent, agent_type), pid)

    return run


@pytest.fixture
def submit_prompt(send_event, checkout):
    """The user submits `prompt` in session SESSION, under the Claude process `pid`; the finished
    hook process."""

    def run(pid, prompt):
        return send_event(event_model.prompt_submitted(SESSION, checkout, prompt), pid)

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
def me():
    """This test process as the current Claude process: (pid, pstart) in the start line's form."""
    pid = os.getpid()
    return (pid, process_start(pid))


@pytest.fixture
def reloaded(send_event, checkout, me):
    """The session reloaded into this process: SessionStart writes its process line."""

    def run():
        send_event(event_model.session_start(SESSION, checkout, "resume"), me[0])

    return run
