"""Harness for the status board: tools/status-board/records.py and its VS Code extension.

Spec upstream-adoption, Behaviour 36 to 43 and 45, Failure 60 to 62 and 67; ticket UA-04. The seams
(ledger, Bundle):

- `python3 tools/status-board/records.py` with a hook's JSON on stdin, and its `list` and `dismiss`
  commands, run as a program in a temporary home;
- tools/status-board/extension/extension.js, run under node by extension_driver.js, which stands in for
  the `vscode` module the editor supplies;
- the panel's page, the HTML the extension gives the editor, run in Chromium by page_driver.py.

Nothing here runs, imports or copies the tool's install.py or uninstall.py (ledger, Limits).

A session is a folder, a transcript and, while its process lives, the entry file Claude Code writes under
<HOME>/.claude/sessions. A live session is recorded under this test process; a gone one under a helper
process that has ended.
"""

import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
RECORDS = REPO / "tools" / "status-board" / "records.py"
EXTENSION = REPO / "tools" / "status-board" / "extension"

# The browser and uv keep their caches in the real home; the board's own programs get a temporary one.
REAL_HOME = os.environ.get("HOME", "")

# The window the extension runs in, as VS Code names it to the processes inside it.
WINDOW = "/run/user/1000/vscode-ipc-this-window.sock"

# After every prompt a test can make, so the refusal answers it.
LATER = "2099-01-01T00:00:00.000Z"


def _load_event_model():
    """tests/hook_event_model.py, the shared model every hook input is taken from, loaded by path."""
    spec = importlib.util.spec_from_file_location("status_board_event_model", REPO / "tests" / "hook_event_model.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


event_model = _load_event_model()


def process_start(pid):
    """A process's start time in clock ticks, /proc/<pid>/stat field 22, as a string."""
    stat = Path(f"/proc/{pid}/stat").read_text(encoding="utf-8")
    return stat[stat.rindex(")") + 2 :].split()[19]


@pytest.fixture
def home(tmp_path, monkeypatch):
    path = tmp_path / "home"
    path.mkdir()
    monkeypatch.setenv("HOME", str(path))
    monkeypatch.setenv("PYTHONDONTWRITEBYTECODE", "1")
    for name in (
        "XDG_DATA_HOME",
        "XDG_STATE_HOME",
        "XDG_CONFIG_HOME",
        "CLAUDE_CONFIG_DIR",
        "CLAUDE_PROJECT_DIR",
        "CLAUDE_CODE_SESSION_ID",
        "CLAUDE_PID",
        "VSCODE_IPC_HOOK_CLI",
    ):
        monkeypatch.delenv(name, raising=False)
    return path


class Board:
    """records.py run as a program in the temporary home."""

    def __init__(self, home):
        self.home = home
        self.records = home / ".local" / "state" / "claude-status-board" / "sessions"

    def run(self, *args, stdin=""):
        # An open umask, so a private record is private by the tool's own doing.
        return subprocess.run(
            [sys.executable, str(RECORDS), *args],
            cwd=str(self.home),
            env=dict(os.environ),
            input=stdin,
            text=True,
            capture_output=True,
            check=False,
            timeout=60,
            umask=0,
        )

    def list(self):
        result = self.run("list")
        assert result.returncode == 0, result.stderr
        return json.loads(result.stdout)

    def blocked(self):
        return self.list()["blocked"]

    def items(self):
        """The text of every open item on the board, in the board's order."""
        return [item["text"] for row in self.blocked() for item in row["items"]]

    def blocked_sessions(self):
        return [row["session"] for row in self.blocked()]

    def working_sessions(self):
        return [row["session"] for row in self.list()["working"]]

    def dismiss(self, session):
        return self.run("dismiss", session)


@pytest.fixture
def board(home):
    return Board(home)


class Session:
    """One Claude Code session: what the harness sends the hook, and the files it leaves."""

    def __init__(self, board, session_id, project, title):
        self.board = board
        self.id = session_id
        self.title = title
        self.folder = board.home / "projects" / project
        self.folder.mkdir(parents=True, exist_ok=True)
        self.transcript = board.home / ".claude" / "projects" / project / f"{session_id}.jsonl"
        self.write_line({"type": "ai-title", "aiTitle": title, "sessionId": session_id})

    def write_line(self, line, agent=None):
        path = self.transcript
        if agent is not None:
            path = self.transcript.with_suffix("") / "subagents" / f"agent-{agent}.jsonl"
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as out:
            out.write(json.dumps(line) + "\n")

    def _send(self, build, *args, **fields):
        event = build(self.id, self.folder, *args, transcript_path=str(self.transcript), **fields)
        return self.board.run(stdin=json.dumps(event))

    def start(self):
        return self._send(event_model.session_start, "startup")

    def prompt(self, text):
        return self._send(event_model.prompt_submitted, text)

    def answer(self, message, tasks=(), crons=()):
        """Claude ends its turn with `message`; `tasks` are the statuses of its background work."""
        return self._send(
            event_model.turn_ended,
            message,
            background_tasks=[{"status": status} for status in tasks],
            session_crons=[{"prompt": prompt} for prompt in crons],
        )

    def ask_permission(self, **agent):
        return self._send(event_model.permission_requested, "Bash", {"command": "make deploy"}, **agent)

    def tools_returned(self, **agent):
        return self._send(event_model.tool_batch_returned, **agent)

    def refuse(self, block, timestamp=LATER, agent=None):
        """The transcript line a refused permission prompt leaves; it fires no hook."""
        self.write_line({"type": "user", "timestamp": timestamp, "message": {"content": [block]}}, agent)

    def process(self, pid, start, status):
        """The entry Claude Code keeps for the process running this session."""
        entry = self.board.home / ".claude" / "sessions" / f"{self.id}.json"
        entry.parent.mkdir(parents=True, exist_ok=True)
        entry.write_text(
            json.dumps(
                {"pid": pid, "procStart": start, "sessionId": self.id, "status": status, "name": self.title}
            ),
            encoding="utf-8",
        )

    def live(self, status):
        self.process(os.getpid(), process_start(os.getpid()), status)


@pytest.fixture
def session(board):
    """Make a session in <HOME>/projects/<project>."""

    def make(session_id="s-shop", project="shop", title="Pick the database"):
        return Session(board, session_id, project, title)

    return make


@pytest.fixture
def gone_process():
    """(pid, start) of a process that has ended."""
    process = subprocess.Popen([sys.executable, "-c", "import sys; sys.stdin.read()"], stdin=subprocess.PIPE)
    start = process_start(process.pid)
    process.stdin.close()
    process.wait(timeout=60)
    return process.pid, start


# The extension.


@pytest.fixture
def run_extension(board):
    """Run extension.js in a window holding `folders` and `tabs`; what it asked of the editor.

    A step sends one message from the page, or writes a request as another window would, then waits until
    each thing named in `until` has happened (extension_driver.js)."""
    node = shutil.which("node")
    if node is None:
        pytest.fail("node is not on the PATH: the extension runs under it")
    share = board.home / ".local" / "share" / "claude-status-board"
    share.mkdir(parents=True)
    (share / "config.json").write_text(json.dumps({"reader": str(RECORDS)}), encoding="utf-8")
    board.records.mkdir(parents=True, exist_ok=True)

    def run(*steps, folders=(), tabs=()):
        job = {
            "extension": str(EXTENSION / "extension.js"),
            "request": str(board.records.parent / "request.json"),
            "folders": [str(folder) for folder in folders],
            "tabs": list(tabs),
            "steps": list(steps),
        }
        result = subprocess.run(
            [node, str(HERE / "extension_driver.js")],
            cwd=str(board.home),
            env={**os.environ, "VSCODE_IPC_HOOK_CLI": WINDOW},
            input=json.dumps(job),
            text=True,
            capture_output=True,
            check=False,
            timeout=120,
        )
        assert result.returncode == 0, result.stderr
        return json.loads(result.stdout)

    return run


# The page.


def _pinned_playwright():
    """The Playwright requirement the visual audit pins."""
    for path in sorted((REPO / "skills" / "ship").glob("*.py")):
        found = re.search(r"playwright==[\d.]+", path.read_text(encoding="utf-8"))
        if found:
            return found.group(0)
    return pytest.fail("no pinned Playwright under skills/ship")


@pytest.fixture
def page_html(run_extension):
    """The HTML the extension gives the editor for the panel."""
    return run_extension()["html"]


@pytest.fixture
def run_page(page_html, tmp_path):
    """Show `data` (the `list` shape) on the panel's page in Chromium.

    `select` is the text of a row to click, `pick` the text of an option to click after it. With
    `press_all`, every control of the selected row is pressed, each on a fresh page."""

    def run(data, select=None, pick=None, press_all=False):
        job = {"html": page_html, "data": data, "select": select, "pick": pick, "press_all": press_all}
        result = subprocess.run(
            ["uv", "run", "--no-project", "--with", _pinned_playwright(), "python", str(HERE / "page_driver.py")],
            cwd=str(tmp_path),
            env={**os.environ, "HOME": REAL_HOME},
            input=json.dumps(job),
            text=True,
            capture_output=True,
            check=False,
            timeout=300,
        )
        assert result.returncode == 0, result.stderr
        return json.loads(result.stdout)

    return run
