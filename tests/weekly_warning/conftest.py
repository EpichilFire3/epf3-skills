"""Harness for tools/weekly-warning, run as Claude Code runs it, inside a temporary home folder.

Ticket #121, Weekly-limit warning only from 95%. The seams are the tool's three scripts run as
programs: `patch.py` (hook mode, `--check`), `install.py` and `uninstall.py`. All take their paths
from HOME, so each test points HOME at a temporary folder and nothing reaches the real Claude Code.

Paths (ledger, Bundle, Seams): versions under <HOME>/.local/share/claude/versions/<major.minor.patch>,
settings at <HOME>/.claude/settings.json, the temp file suffix `.claude-weekly-warning.tmp`.

The real binary is about 340 MB and machine-specific, so a small file stands in for it (ledger,
Bundle, Seams). The stand-in is an executable /bin/sh script that prints its version and exits,
followed by JavaScript text holding the gate once. The shell stops at `exit 0`, so the bytes after
it are never run, and a patched stand-in that still answers `--version` shows the edit kept the
file whole and executable.

A real install refuses a linked worktree, and this checkout is one, so install.py and uninstall.py
run from a temporary git repository whose primary working tree holds copies of
tools/weekly-warning and skills/setup-skills/shared.
"""

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
TOOL_PARTS = ("tools", "weekly-warning")
SHARED_PARTS = ("skills", "setup-skills", "shared")
IGNORE = shutil.ignore_patterns("__pycache__")

# The stock gate bytes a Claude Code binary carries (patch.py module docstring).
STOCK_GATE = b"if(e.utilization!==void 0&&e.utilization<Ae)return null;"

# JavaScript text that holds no warning gate at all.
NO_GATE = b"if(e.utilization!==void 0)return e;"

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

OTHER_COMMAND = "/home/someone/bin/format-on-save.sh"
OTHER_GROUP = {"matcher": "Bash", "hooks": [{"type": "command", "command": OTHER_COMMAND}]}


def _git(*args):
    subprocess.run([*GIT, *args], check=True, capture_output=True, text=True)


def _prefix(version):
    return (
        b"#!/bin/sh\n"
        b'echo "' + version.encode("ascii") + b' (Claude Code)"\n'
        b"exit 0\n"
        b"// bundled JavaScript follows\n"
        b"function q(e){var Ae=0.7;"
    )


SUFFIX = b"return e}\nq({utilization:0.5,rateLimitType:\"seven_day\"});\n"


@pytest.fixture
def home(tmp_path, monkeypatch):
    path = tmp_path / "home"
    path.mkdir()
    monkeypatch.setenv("HOME", str(path))
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", "/dev/null")
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    monkeypatch.setenv("PYTHONDONTWRITEBYTECODE", "1")
    for name in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_COMMON_DIR", "XDG_DATA_HOME", "XDG_STATE_HOME"):
        monkeypatch.delenv(name, raising=False)
    return path


@pytest.fixture
def elsewhere(tmp_path):
    """A folder outside every repository, the working directory every script runs from."""
    path = tmp_path / "elsewhere"
    path.mkdir()
    return path


@pytest.fixture
def versions_dir(home):
    """Where Claude Code keeps its native binaries; not created until a test adds a version."""
    return home / ".local" / "share" / "claude" / "versions"


@pytest.fixture
def stand_in_parts():
    """The stand-in binary's bytes before and after its gate, for a version label."""

    def parts(version):
        return _prefix(version), SUFFIX

    return parts


@pytest.fixture
def add_version(versions_dir, stand_in_parts):
    """Install a stand-in binary for `version` holding `gate`; returns its path."""

    def add(version, gate=STOCK_GATE):
        prefix, suffix = stand_in_parts(version)
        versions_dir.mkdir(parents=True, exist_ok=True)
        path = versions_dir / version
        path.write_bytes(prefix + gate + suffix)
        path.chmod(0o755)
        return path

    return add


@pytest.fixture
def stock_gate():
    return STOCK_GATE


@pytest.fixture
def no_gate():
    return NO_GATE


@pytest.fixture
def run_tool(home, elsewhere):
    """Run tools/weekly-warning/<script>.py from a working tree, hook payload on stdin."""

    def run(script, *args, root=REPO):
        path = root.joinpath(*TOOL_PARTS, f"{script}.py")
        return subprocess.run(
            [sys.executable, str(path), *args],
            cwd=str(elsewhere),
            env=dict(os.environ),
            input="{}",
            text=True,
            capture_output=True,
            check=False,
            timeout=120,
        )

    return run


@pytest.fixture
def run_patch(run_tool):
    """Run patch.py from this checkout: no arguments is the hook mode Claude Code runs."""

    def run(*args):
        return run_tool("patch", *args)

    return run


@pytest.fixture
def checkout(tmp_path, home):
    """A git repository's primary working tree holding tools/weekly-warning and the shared folder."""
    root = tmp_path / "epf3-skills"
    shutil.copytree(REPO.joinpath(*TOOL_PARTS), root.joinpath(*TOOL_PARTS), ignore=IGNORE)
    shutil.copytree(REPO.joinpath(*SHARED_PARTS), root.joinpath(*SHARED_PARTS), ignore=IGNORE)
    _git("init", "-q", str(root))
    _git("-C", str(root), "add", "-A")
    _git("-C", str(root), "commit", "-q", "-m", "tools")
    return root.resolve()


@pytest.fixture
def settings_path(home):
    return home / ".claude" / "settings.json"


@pytest.fixture
def write_settings_json(settings_path):
    def write(settings):
        settings_path.parent.mkdir(parents=True, exist_ok=True)
        settings_path.write_text(json.dumps(settings, indent=2), encoding="utf-8")

    return write


@pytest.fixture
def read_settings(settings_path):
    def read():
        return json.loads(settings_path.read_text(encoding="utf-8"))

    return read


@pytest.fixture
def hook_commands():
    """Every hook command in a settings dict as sorted (event, command) pairs."""

    def commands(settings):
        return sorted(
            (event, entry.get("command", ""))
            for event, groups in settings.get("hooks", {}).items()
            for group in groups
            for entry in group.get("hooks", [])
        )

    return commands


@pytest.fixture
def other_group():
    return OTHER_GROUP


@pytest.fixture
def other_command():
    return OTHER_COMMAND
