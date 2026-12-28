"""Harness for the testers at ship: the tester script, its guard and the text that dispatches them.

Spec upstream-adoption, Behaviour 27 (rule 10, testers) and 46 to 49, Failure 57 to 59 and 66; ticket
#219. Seams (ledger, Bundle):

- `python3 skills/ship/tester.py` as a program: serve, wait and stop as ship runs them, and the actions a
  tester runs. Observed: exit codes, printed output, files in --run, and what fixtures/preview.py records
  (its process group, the EPF3_SLOTS it saw, the paths it served).
- `python3 skills/ship/hooks/guard-tester.py`, the PreToolUse hook, with the hook input on stdin.
- `python3 skills/setup-skills/hooks/guards.py`, which runs that guard for agent_type ui-tester (ticket #217).
- skills/ship/*.md and agents/ui-tester.md, read as instructions.

The script runs from a temporary copy of skills/, whose skills/one-shot/preflight.py has the floors
MEM_FAIL_GB and DISK_FAIL_GB set by the test: 0 on ordinary runs, so a busy machine fails no test, and more
than any laptop has for a machine that is short. The environment, the free port, the browser check and the
clean-up of a left-over preview are tests/visual_audit/conftest.py's, the Markdown and definition readers
tests/parallel_full_run's and tests/ticket_orchestrator's, each loaded by path.
"""

import importlib.util
import json
import os
import re
import shlex
import shutil
import signal
import subprocess
import sys
from pathlib import Path
from typing import NamedTuple

import pytest

REPO = Path(__file__).resolve().parents[2]
TESTS = REPO / "tests"
PREVIEW = Path(__file__).resolve().parent / "fixtures" / "preview.py"
GUARD = REPO / "skills" / "ship" / "hooks" / "guard-tester.py"
GUARDS = REPO / "skills" / "setup-skills" / "hooks" / "guards.py"
SHIP_DIR = REPO / "skills" / "ship"
UI_TESTER = REPO / "agents" / "ui-tester.md"

START_TIMEOUT_S = 900
ACTION_TIMEOUT_S = 180
SESSION_ID = "tester-guard-test-session"


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


_audit = _load("ship_testers_audit_harness", TESTS / "visual_audit" / "conftest.py")
_reader = _load("ship_testers_markdown_reader", TESTS / "parallel_full_run" / "conftest.py")
_definitions = _load("ship_testers_definition_reader", TESTS / "ticket_orchestrator" / "conftest.py")
_event_model = _load("ship_testers_event_model", TESTS / "hook_event_model.py")

needs_chromium = _audit.needs_chromium
unit_matches = _reader.unit_matches


# The tester script.


def _copy_skills(base, mem_floor_gb, disk_floor_gb):
    """A copy of skills/ with preflight's two floors set, each with the warning level assigned on its line;
    returns the copy's tester.py."""
    skills = base / "skills"
    shutil.copytree(REPO / "skills", skills, ignore=shutil.ignore_patterns("__pycache__"))
    preflight = skills / "one-shot" / "preflight.py"
    text = preflight.read_text(encoding="utf-8")
    for resource, value in (("MEM", mem_floor_gb), ("DISK", disk_floor_gb)):
        names = f"{resource}_WARN_GB, {resource}_FAIL_GB"
        text, count = re.subn(rf"^{names} = .*$", f"{names} = {value}, {value}", text, flags=re.MULTILINE)
        if count != 1:
            raise RuntimeError(f"preflight.py assigns `{names}` {count} times, the harness needs exactly one")
    preflight.write_text(text, encoding="utf-8")
    return skills / "ship" / "tester.py"


class Finished(NamedTuple):
    returncode: int
    output: str


class TesterServer:
    """One `tester.py serve` in the background and the commands run against it."""

    def __init__(self, base, *preview_args, mem_floor_gb=0, disk_floor_gb=0):
        self.script = _copy_skills(base, mem_floor_gb, disk_floor_gb)
        self.env = _audit._audit_env(base)
        self.run = base / "run"
        self.records = base / "records"
        self.repo = base / "repo"
        self.log = base / "serve.log"
        self.run.mkdir()
        self.repo.mkdir()
        port = _audit._free_port()
        command = shlex.join(
            [sys.executable, str(PREVIEW), "--port", str(port), "--record", str(self.records), *preview_args]
        )
        preview = f"{command}, then http://127.0.0.1:{port}/"
        serve = [sys.executable, str(self.script), "serve", "--preview", preview]
        serve += ["--run", str(self.run), "--repo", str(self.repo)]
        with self.log.open("w", encoding="utf-8") as log:
            self.process = subprocess.Popen(
                serve,
                cwd=str(self.repo),
                env=self.env,
                stdin=subprocess.DEVNULL,
                stdout=log,
                stderr=subprocess.STDOUT,
                start_new_session=True,
            )

    def command(self, action, *args, timeout=ACTION_TIMEOUT_S):
        done = subprocess.run(
            [sys.executable, str(self.script), action, *args, "--run", str(self.run)],
            cwd=str(self.repo),
            env=self.env,
            capture_output=True,
            text=True,
            check=False,
            timeout=timeout,
        )
        return Finished(done.returncode, done.stdout + done.stderr)

    def wait(self):
        return self.command("wait", timeout=START_TIMEOUT_S)

    def wait_until_ready(self):
        ready = self.wait()
        if ready.returncode != 0:
            log = self.log.read_text(encoding="utf-8")
            raise RuntimeError(f"the tester server did not start: {ready.output}\nserve:\n{log[-3000:]}")

    def record(self, name):
        """What the preview recorded under `name`, or "" when it recorded nothing."""
        path = self.records / name
        return path.read_text(encoding="utf-8").strip() if path.is_file() else ""

    def served(self):
        """The paths the preview has served."""
        return self.record("requests").splitlines()

    def end(self):
        """Kill whatever is left of the server and its preview."""
        try:
            os.killpg(self.process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        self.process.wait()
        _audit._stop_left_over(self.records)


@pytest.fixture
def start_server(tmp_path):
    """Start a server of the test's own; whatever it leaves running is killed at the end."""
    servers = []

    def start(*preview_args, **floors):
        server = TesterServer(tmp_path, *preview_args, **floors)
        servers.append(server)
        return server

    yield start

    for server in servers:
        server.end()


@pytest.fixture(scope="session")
def shared_server(tmp_path_factory, needs_chromium):
    """One ready server for every test that only drives pages of its own."""
    server = TesterServer(tmp_path_factory.mktemp("tester-server"))
    try:
        server.wait_until_ready()
        yield server
        server.command("stop")
    finally:
        server.end()


@pytest.fixture
def act(shared_server):
    """Run one action as the tester `name` and return its output; every page used is closed at the end."""
    names = []

    def run(name, action, *args):
        if name not in names:
            names.append(name)
        return shared_server.command(action, *args, "--as", name).output

    yield run

    for name in names:
        shared_server.command("close", "--as", name)


@pytest.fixture
def visit(act):
    """Open a path and look once more: a fault is printed by the action it happened in or by the next one."""

    def output_of(path):
        return act("visitor", "open", path) + "\n" + act("visitor", "look")

    return output_of


@pytest.fixture
def lines_with():
    """The lines of an output matching every pattern, case-insensitive."""

    def found(output, *patterns):
        return [
            line for line in output.splitlines() if all(re.search(p, line, re.IGNORECASE) for p in patterns)
        ]

    return found


# The machine check, in process, on a machine the test describes (ticket #224).

MEMINFO = "/proc/meminfo"
VM_FREE_KB = 64 * 2**20


class MachineCheck:
    """The testers' check and one-shot's, from one copy of skills/ with floors of 1.5 GB memory and 3 GB disk.

    The copy reads a meminfo file with 64 GB available, so the memory of the machine the tests run on never
    decides one."""

    def __init__(self, base):
        self.drive = base / "laptop"
        self.folder = self.drive / "run"
        self.folder.mkdir(parents=True)
        self.tester_path = _copy_skills(base, 1.5, 3)
        skills = self.tester_path.parents[1]
        self.preflight_path = skills / "one-shot" / "preflight.py"
        meminfo = base / "meminfo"
        meminfo.write_text(
            f"MemTotal: {2 * VM_FREE_KB} kB\nMemFree: {VM_FREE_KB} kB\nMemAvailable: {VM_FREE_KB} kB\n",
            encoding="utf-8",
        )
        machine = skills / "setup-skills" / "hooks" / "machine.py"
        if MEMINFO not in machine.read_text(encoding="utf-8"):
            raise RuntimeError(f"machine.py does not name {MEMINFO}, the harness cannot set the memory")
        for path in (machine, self.preflight_path, self.tester_path):
            text = path.read_text(encoding="utf-8")
            path.write_text(text.replace(MEMINFO, str(meminfo)), encoding="utf-8")

    def move_host_drive(self, mount):
        """Name another mount as the Windows drive, in preflight.py only."""
        text = self.preflight_path.read_text(encoding="utf-8")
        text, count = re.subn(r"^HOST_DRIVE = .*$", f"HOST_DRIVE = {mount!r}", text, flags=re.MULTILINE)
        if count != 1:
            raise RuntimeError(f"preflight.py assigns HOST_DRIVE {count} times, the harness needs exactly one")
        self.preflight_path.write_text(text, encoding="utf-8")

    def reason_testers_do_not_start(self):
        """Why testers do not start, or None when they do."""
        return _load("ship_testers_tester_copy", self.tester_path).check_machine(self.folder)

    def environment_rows(self):
        """The rows of one-shot's environment check, each as text."""
        preflight = _load("ship_testers_preflight_copy", self.preflight_path)
        preflight.check_resources(str(self.folder))
        return [str(row) for row in preflight.rows]


@pytest.fixture
def machine_check(tmp_path):
    return MachineCheck(tmp_path)


# The guard.


def _hook_decision(hook, root, tool_name, tool_input):
    """(exit code, decision) of the PreToolUse script `hook` on one tool call of a tester."""
    call = _event_model.tool_call(
        SESSION_ID, root, tool_name, tool_input, agent_id="tester-1", agent_type="ui-tester"
    )
    done = subprocess.run(
        [sys.executable, str(hook)],
        input=json.dumps(call),
        cwd=str(root),
        env={**os.environ, "CLAUDE_PROJECT_DIR": str(root), "PYTHONDONTWRITEBYTECODE": "1"},
        capture_output=True,
        text=True,
        check=False,
        timeout=60,
    )
    printed = done.stdout.strip()
    output = json.loads(printed)["hookSpecificOutput"] if printed else {}
    return done.returncode, output.get("permissionDecision", "allow")


@pytest.fixture
def guard_decision(tmp_path):
    """(exit code, decision) of the guard on one tool call of a tester; "allow" when it prints nothing."""
    root = tmp_path / "project"
    (root / "src").mkdir(parents=True)
    (root / "src" / "app.py").write_text("SECRET = 1\n", encoding="utf-8")

    def run(tool_name, tool_input):
        return _hook_decision(GUARD, root, tool_name, tool_input)

    return run


@pytest.fixture
def guards_decision(tmp_path, guard_decision):
    """The same for guards.py, the one PreToolUse hook, in the project guard_decision sets up."""

    def run(tool_name, tool_input):
        return _hook_decision(GUARDS, tmp_path / "project", tool_name, tool_input)

    return run


@pytest.fixture
def run_folder(tmp_path, guard_decision):
    """The run folder ship gives a tester, inside the project the guard's calls come from."""
    folder = tmp_path / "project" / ".epf3" / "ship" / "219.testers"
    folder.mkdir(parents=True)
    return folder


@pytest.fixture
def script_command(run_folder):
    """The command line agents/ui-tester.md gives a tester, for one action with its arguments."""

    def line(action):
        return f"python3 {SHIP_DIR / 'tester.py'} {action} --run {run_folder} --as first-timer"

    return line


@pytest.fixture
def ui_tester_tools():
    frontmatter, _ = _definitions.read_definition(UI_TESTER)
    return frontmatter["tools"]


# The text.


def _plain_units(*paths):
    """Units of the files, bold markers removed."""
    return [unit.replace("**", "") for path in paths for unit in _reader.units(path.read_text(encoding="utf-8"))]


@pytest.fixture
def testers_units():
    """The units of skills/ship/testers.md."""
    return _plain_units(SHIP_DIR / "testers.md")


@pytest.fixture
def role_units(testers_units):
    """The units of testers.md and of the ui-tester's definition."""
    return testers_units + _plain_units(UI_TESTER)


@pytest.fixture
def ship_units():
    """The units of every Markdown file under skills/ship/."""
    return _plain_units(*sorted(SHIP_DIR.glob("*.md")))
