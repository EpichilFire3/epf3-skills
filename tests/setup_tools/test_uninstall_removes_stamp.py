"""A tool installed through /setup-tools is removed by its own uninstaller, which takes the tool stamp
with it.

Spec merge-epf3-tools, Behaviour 18: a tool is removed by running its own uninstaller, which also
deletes its tool stamp, so /sync-skills stops treating it as an installed tool. Data flow "Tool
stamp", step 5: the uninstaller deletes the data folder, stamp included. The bundle states the real
uninstallers delete the whole data folder; the fake tool's uninstall.py does the same (conftest.py).
What this observes of /setup-tools is that it keeps the stamp and the installed marker where the
uninstaller's removal reaches them, leaving no trace under the home folder.
"""

import subprocess
import sys

import pytest


@pytest.fixture
def run_uninstaller(elsewhere):
    def run(root, tool):
        return subprocess.run(
            [sys.executable, str(root / "tools" / tool / "uninstall.py")],
            cwd=str(elsewhere),
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            check=False,
            timeout=120,
        )

    return run


def test_uninstaller_removes_the_tool_stamp_written_by_setup_tools(
    checkout, home, run_setup_tools, run_uninstaller, tree_hash
):
    stamp = tree_hash(checkout, "fake-notify")
    run_setup_tools(checkout, "fake-notify")

    run_uninstaller(checkout, "fake-notify")

    carrying_the_stamp = [
        str(path.relative_to(home))
        for path in home.rglob("*")
        if path.is_file() and stamp in path.read_text(encoding="utf-8", errors="replace")
    ]
    assert carrying_the_stamp == []


def test_uninstaller_leaves_the_tool_not_installed(checkout, home, run_setup_tools, run_uninstaller):
    run_setup_tools(checkout, "fake-notify")

    run_uninstaller(checkout, "fake-notify")

    assert sorted(str(path.relative_to(home)) for path in home.rglob("config.json")) == []
