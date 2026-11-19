"""Harness for tools/weekly-warning's patch.py and uninstall.py, run as programs in a temporary home.

Ticket #121, Weekly-limit warning only from 95%. The seams here are the tool's scripts run as
programs from this checkout: `patch.py` (hook mode, `--check`) and `uninstall.py`. All take their
paths from HOME, so each test points HOME at a temporary folder and nothing reaches the real Claude
Code. Installing from a main checkout, and the hook wiring it leaves in ~/.claude/settings.json, are
tested with the other tools in tests/tool_install.

Paths (ledger, Bundle, Seams): versions under <HOME>/.local/share/claude/versions/<major.minor.patch>,
the temp file suffix `.claude-weekly-warning.tmp`.

The real binary is about 340 MB and machine-specific, so a small file stands in for it (ledger,
Bundle, Seams). The stand-in is an executable /bin/sh script that prints its version and exits,
followed by JavaScript text holding the gate once. The shell stops at `exit 0`, so the bytes after
it are never run, and a patched stand-in that still answers `--version` shows the edit kept the
file whole and executable.
"""

import os
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
TOOL_PARTS = ("tools", "weekly-warning")

# The stock gate bytes a Claude Code binary carries (patch.py module docstring).
STOCK_GATE = b"if(e.utilization!==void 0&&e.utilization<Ae)return null;"

# JavaScript text that holds no warning gate at all.
NO_GATE = b"if(e.utilization!==void 0)return e;"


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
    monkeypatch.setenv("PYTHONDONTWRITEBYTECODE", "1")
    for name in ("XDG_DATA_HOME", "XDG_STATE_HOME"):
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
def no_gate():
    return NO_GATE


@pytest.fixture
def run_tool(home, elsewhere):
    """Run tools/weekly-warning/<script>.py from this checkout, hook payload on stdin."""

    def run(script, *args):
        path = REPO.joinpath(*TOOL_PARTS, f"{script}.py")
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
