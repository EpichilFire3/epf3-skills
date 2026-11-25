"""Harness for /setup-tools: a temporary main checkout of fake tools, inside a temporary home folder.

Spec merge-epf3-tools, Behaviour 15 to 18 and Failure 37, 38, 40, 41, 44. Technical constraint:
automated tests run against a temporary home folder and fake tools, never the real Claude Code
settings, the Windows registry or an editor.

The seam is the command /setup-tools runs, `python3 skills/setup-tools/tools.py [<tool>]`, with its
output and the state it leaves in <HOME>/.local/share/claude-<tool>/ (config.json, the installed
marker, and tool-stamp beside it). The program finds the main checkout from its own file's real
path (ledger, Bundle), so each test builds a git repository whose primary working tree holds a copy
of skills/setup-tools/ and a tools/ folder of fake tools with a README tool table, and runs that
copy from a folder outside the repository.

A fake tool's install.py writes config.json holding the real path of the installer that ran, so
"the installer runs from the main checkout" is observed as a value. Its uninstall.py deletes the
tool's whole data folder, as the bundle states the real uninstallers do. Two fake tools have
installers that fail: one refuses the machine, one writes its config and then fails.
"""

import shutil
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
SKILL_PARTS = ("skills", "setup-tools")
# tools.py takes the default-branch rule from guard-git, loaded from the checkout's own skills
# folder (ledger, Ship fix wave 1), so every temporary main checkout carries a copy of it.
GUARD_GIT_PARTS = ("skills", "ship", "hooks", "guard-git.py")
# tools.py finds the per-machine record of tools through guard-limits' state dir, loaded from the
# checkout's own skills folder (ledger, Ship fix wave 1, bundle correction), so every temporary main
# checkout carries a copy of it too.
GUARD_LIMITS_PARTS = ("skills", "setup-skills", "hooks", "guard-limits.py")
# tools.py takes the main checkout from the shared paths definition, loaded from the checkout's own
# skills folder beside guard-limits (spec, Behaviour 5: one shared definition; ledger 177, Bundle,
# round 1), so every temporary main checkout carries a copy of it too.
PATHS_PARTS = ("skills", "setup-skills", "hooks", "paths.py")
LOADER_PARTS = ("skills", "setup-skills", "shared", "skill_loader.py")
IGNORE = shutil.ignore_patterns("__pycache__")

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

# The stamp an earlier install left, which no current tree hash equals.
EARLIER_STAMP = "0123456789abcdef0123456789abcdef01234567\n"
EARLIER_CONFIG = '{"installer": "an earlier install"}'

INSTALLER_OK = """import json
import os
import pathlib

data = pathlib.Path(os.environ["HOME"], ".local", "share", "claude-__TOOL__")
data.mkdir(parents=True, exist_ok=True)
config = {"installer": os.path.realpath(__file__)}
(data / "config.json").write_text(json.dumps(config), encoding="utf-8")
print("__TOOL__: installed")
"""

INSTALLER_UNSUPPORTED = """import sys

print("__TOOL__: this machine is not supported")
print("__TOOL__: nothing was installed", file=sys.stderr)
sys.exit(1)
"""

INSTALLER_FAILS_AFTER_CONFIG = """import json
import os
import pathlib
import sys

data = pathlib.Path(os.environ["HOME"], ".local", "share", "claude-__TOOL__")
data.mkdir(parents=True, exist_ok=True)
config = {"installer": os.path.realpath(__file__)}
(data / "config.json").write_text(json.dumps(config), encoding="utf-8")
print("__TOOL__: config written, then the install failed")
print("__TOOL__: step two failed", file=sys.stderr)
sys.exit(3)
"""

UNINSTALLER = """import os
import pathlib
import shutil

shutil.rmtree(pathlib.Path(os.environ["HOME"], ".local", "share", "claude-__TOOL__"), ignore_errors=True)
print("__TOOL__: uninstalled")
"""

# name -> (one line on what it does, installer source)
FAKE_TOOLS = {
    "fake-notify": ("Fake notifier that records where its installer ran", INSTALLER_OK),
    "fake-cap": ("Fake input cap that records where its installer ran", INSTALLER_OK),
    "fake-unsupported": ("Fake tool whose installer refuses this machine", INSTALLER_UNSUPPORTED),
    "fake-half-install": ("Fake tool whose installer fails after writing its config", INSTALLER_FAILS_AFTER_CONFIG),
}

README_HEAD = "# Tools\n\nFake tools for the /setup-tools tests.\n\n| Tool | What it does |\n|---|---|\n"


def _git(*args):
    return subprocess.run([*GIT, *args], check=True, capture_output=True, text=True).stdout.strip()


def _write_fake_tools(tools):
    rows = []
    for name, (description, installer) in FAKE_TOOLS.items():
        folder = tools / name
        folder.mkdir(parents=True)
        (folder / "install.py").write_text(installer.replace("__TOOL__", name), encoding="utf-8")
        (folder / "uninstall.py").write_text(UNINSTALLER.replace("__TOOL__", name), encoding="utf-8")
        (folder / "notes.txt").write_text(f"notes for {name}\n", encoding="utf-8")
        rows.append(f"| [{name}]({name}/) | {description} |\n")
    (tools / "README.md").write_text(README_HEAD + "".join(rows), encoding="utf-8")


@pytest.fixture
def home(tmp_path, monkeypatch):
    path = tmp_path / "home"
    path.mkdir()
    monkeypatch.setenv("HOME", str(path))
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", "/dev/null")
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    monkeypatch.setenv("PYTHONDONTWRITEBYTECODE", "1")
    # XDG_STATE_HOME cleared, so the state dir is <HOME>/.local/state/epf3 inside the temporary home
    # and no test reaches the real one (ledger, Ship fix wave 1, bundle correction).
    for name in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_COMMON_DIR", "XDG_DATA_HOME", "XDG_STATE_HOME"):
        monkeypatch.delenv(name, raising=False)
    return path


@pytest.fixture
def elsewhere(tmp_path):
    """A folder outside every repository, where the command is typed unless a test says otherwise."""
    path = tmp_path / "elsewhere"
    path.mkdir()
    return path


@pytest.fixture
def git():
    """Run git in a repository; returns its stripped stdout."""

    def run(root, *args):
        return _git("-C", str(root), *args)

    return run


@pytest.fixture
def make_checkout(tmp_path, home):
    """Build a main checkout: a git repository's primary working tree with skills/setup-tools/,
    skills/ship/hooks/guard-git.py, skills/setup-skills/hooks/guard-limits.py and
    skills/setup-skills/hooks/paths.py, all copied from this repository.

    tools: "fake" lays down the fake tools and their README table, "real" copies this repository's
    tools/ folder (README included), "none" leaves the tools folder out.
    """

    def make(folder="epf3-skills", branch="main", tools="fake"):
        root = tmp_path / folder
        shutil.copytree(REPO.joinpath(*SKILL_PARTS), root.joinpath(*SKILL_PARTS), ignore=IGNORE)
        root.joinpath(*GUARD_GIT_PARTS).parent.mkdir(parents=True)
        shutil.copy2(REPO.joinpath(*GUARD_GIT_PARTS), root.joinpath(*GUARD_GIT_PARTS))
        root.joinpath(*GUARD_LIMITS_PARTS).parent.mkdir(parents=True)
        shutil.copy2(REPO.joinpath(*GUARD_LIMITS_PARTS), root.joinpath(*GUARD_LIMITS_PARTS))
        shutil.copy2(REPO.joinpath(*PATHS_PARTS), root.joinpath(*PATHS_PARTS))
        root.joinpath(*LOADER_PARTS).parent.mkdir(parents=True)
        shutil.copy2(REPO.joinpath(*LOADER_PARTS), root.joinpath(*LOADER_PARTS))
        layouts = {
            "fake": lambda: _write_fake_tools(root / "tools"),
            "real": lambda: shutil.copytree(REPO / "tools", root / "tools", ignore=IGNORE),
            "none": lambda: None,
        }
        layouts[tools]()
        _git("init", "-q", "-b", branch, str(root))
        _git("-C", str(root), "add", "-A")
        _git("-C", str(root), "commit", "-q", "-m", "tools")
        return root.resolve()

    return make


@pytest.fixture
def checkout(make_checkout):
    return make_checkout()


@pytest.fixture
def linked_worktree(tmp_path, checkout):
    """A linked worktree of `checkout` on branch feature, one commit ahead that changes tools/fake-notify.

    So the worktree's tree hash for tools/fake-notify differs from the main checkout's.
    """
    path = tmp_path / "linked-worktree"
    _git("-C", str(checkout), "worktree", "add", "-q", "-b", "feature", str(path))
    (path / "tools" / "fake-notify" / "notes.txt").write_text("changed on a work branch\n", encoding="utf-8")
    _git("-C", str(path), "commit", "-q", "-am", "change fake-notify on a work branch")
    return path.resolve()


@pytest.fixture
def tree_hash(git):
    """The tool stamp oracle: the tree hash of tools/<tool> at a checkout's HEAD."""

    def compute(root, tool):
        return git(root, "rev-parse", f"HEAD:tools/{tool}")

    return compute


@pytest.fixture
def run_setup_tools(elsewhere):
    """Run <root>/skills/setup-tools/tools.py as /setup-tools does; returns the finished process."""

    def run(root, *args, cwd=None):
        script = root.joinpath(*SKILL_PARTS, "tools.py")
        return subprocess.run(
            [sys.executable, str(script), *args],
            cwd=str(cwd or elsewhere),
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            check=False,
            timeout=120,
        )

    return run


@pytest.fixture
def data_dir(home):
    """A tool's data folder, where its config file and tool stamp live."""

    def folder(tool):
        return home / ".local" / "share" / f"claude-{tool}"

    return folder


@pytest.fixture
def installed_tool(data_dir):
    """Lay down an installed tool: its config file and the stamp an earlier install wrote."""

    def install(tool):
        folder = data_dir(tool)
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "config.json").write_text(EARLIER_CONFIG, encoding="utf-8")
        (folder / "tool-stamp").write_text(EARLIER_STAMP, encoding="utf-8")
        return folder

    return install


@pytest.fixture
def home_contents(home):
    """Every path under HOME mapped to its bytes (None for a folder)."""

    def snapshot():
        return {
            str(path.relative_to(home)): path.read_bytes() if path.is_file() else None
            for path in sorted(home.rglob("*"))
        }

    return snapshot


@pytest.fixture
def output():
    """Everything the command printed, stdout then stderr."""

    def combined(result):
        return result.stdout + result.stderr

    return combined


@pytest.fixture
def output_lines(output):
    """The printed lines with runs of whitespace collapsed to one space, as a set."""

    def lines(result):
        return {" ".join(line.split()) for line in output(result).splitlines()}

    return lines


# Fixtures for the tool step of /sync-skills (`tools.py sync`), spec merge-epf3-tools Behaviour 19
# to 26 and Failure 39, 41 to 46. Used by the test_sync_*.py files.

# A failing installer that prints nothing naming its tool, so a report that names the tool is
# observed apart from the installer's own output.
INSTALLER_QUIET_FAIL = """import sys

print("the installer stopped: no supported editor")
print("exit status two", file=sys.stderr)
sys.exit(2)
"""

ADDED_INSTALLERS = {
    "ok": INSTALLER_OK,
    "quiet-fail": INSTALLER_QUIET_FAIL,
}


@pytest.fixture
def add_tool():
    """Add a fake tool to a checkout in a new commit: its folder and a row at the end of the tool
    table in tools/README.md. installer: "ok" or "quiet-fail"."""

    def add(root, name, installer="ok"):
        folder = root / "tools" / name
        folder.mkdir(parents=True)
        (folder / "install.py").write_text(ADDED_INSTALLERS[installer].replace("__TOOL__", name), encoding="utf-8")
        (folder / "uninstall.py").write_text(UNINSTALLER.replace("__TOOL__", name), encoding="utf-8")
        (folder / "notes.txt").write_text(f"notes for {name}\n", encoding="utf-8")
        readme = root / "tools" / "README.md"
        row = f"| [{name}]({name}/) | Fake tool added in a later commit |\n"
        readme.write_text(readme.read_text(encoding="utf-8") + row, encoding="utf-8")
        _git("-C", str(root), "add", "-A")
        _git("-C", str(root), "commit", "-q", "-m", f"add {name}")

    return add


@pytest.fixture
def up_to_date_tool(run_setup_tools, data_dir):
    """An installed tool whose tool stamp is current: installed through /setup-tools <tool>, so the
    stamp is in the program's own form, then its config file replaced by EARLIER_CONFIG, so a later
    reinstall is observed as the config file rewritten by the fake installer."""

    def install(root, tool):
        run_setup_tools(root, tool)
        folder = data_dir(tool)
        (folder / "config.json").write_text(EARLIER_CONFIG, encoding="utf-8")
        return folder

    return install


@pytest.fixture
def known_tools(home):
    """The per-machine record of tools: <state dir>/known-tools, one tool name per line. With
    XDG_STATE_HOME cleared (home fixture) the state dir is <HOME>/.local/state/epf3 (ledger, Ship fix
    wave 1, bundle correction)."""
    return home / ".local" / "state" / "epf3" / "known-tools"
