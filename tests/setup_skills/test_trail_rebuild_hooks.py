"""Setup installs the trail map rebuild as a post-merge hook beside post-commit, reports each, and removes both.

Ticket #194, acceptance criteria 1 and 3, with criterion 1 read as the ledger's Divergence resolution
reads it: "one line per hook whenever setup reports that hook (to be added, replaced, or a clash). A
hook already in place, unchanged, gets no line." Criterion 2 (a merge leaves `trail build --check` in
sync "within a few seconds") is an ambiguous row in the ledger: the hook builds in the background and
nothing here may sleep or poll.

Seams (ledger Bundle and Bundle, round 1): `python3 setup.py <repo>`, `--check` and `--remove` run end
to end in an environment built from scratch (temporary HOME, CLAUDE_CONFIG_DIR and XDG_CACHE_HOME, a
PATH holding only git, python3 and node), observed through `.git/hooks/<name>` and stdout. The trail
wiring runs only with a ready trail-code under $XDG_CACHE_HOME/epf3/trail-code; the machine's built
copy is linked there. The manifest is <git common dir>/epf3-install.json; the version before this
change recorded its one hook as `trail_hook` (a path string), this version records `trail_hooks`.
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
SETUP_PATH = REPO / "skills" / "setup-skills" / "setup.py"
GIT_BIN = shutil.which("git")
NODE_BIN = shutil.which("node")
TRAIL_READY_COPY = Path(os.environ.get("XDG_CACHE_HOME") or (Path.home() / ".cache")) / "epf3" / "trail-code"

_spec = importlib.util.spec_from_file_location("epf3_setup_skills_setup_trail_hooks", SETUP_PATH)
setup = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(setup)

GIT = (
    GIT_BIN,
    "-c",
    "user.name=epf3 test",
    "-c",
    "user.email=epf3-test@example.invalid",
    "-c",
    "commit.gpgsign=false",
    "-c",
    "init.defaultBranch=main",
)

HOOKS = ["post-commit", "post-merge"]
FOREIGN_HOOK = "#!/bin/sh\necho the repo's own merge hook\n"
HOOK_NAME = re.compile(r"\bpost-(?:commit|merge)\b")
REPORT_LINE = re.compile(r"^  (\S.{17}) +(\S.*)$")


@pytest.fixture
def machine(tmp_path, monkeypatch):
    """The environment every setup run sees: nothing of the real machine but git, python3, node and trail-code."""
    if NODE_BIN is None:
        pytest.fail("node is not on the PATH: the trail wiring and its hooks run it")
    if not (TRAIL_READY_COPY / "dist" / "bin" / "trail.js").is_file():
        pytest.fail(f"no built trail-code at {TRAIL_READY_COPY}: setup wires no trail hook without one")
    home = tmp_path / "home"
    config = home / ".claude"
    config.mkdir(parents=True)
    cache = tmp_path / "cache"
    (cache / "epf3").mkdir(parents=True)
    (cache / "epf3" / "trail-code").symlink_to(TRAIL_READY_COPY)
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    (bin_dir / "git").symlink_to(GIT_BIN)
    (bin_dir / "python3").symlink_to(os.path.realpath(sys.executable))
    (bin_dir / "node").symlink_to(os.path.realpath(NODE_BIN))
    env = {
        "HOME": str(home),
        "CLAUDE_CONFIG_DIR": str(config),
        "XDG_CACHE_HOME": str(cache),
        "PATH": str(bin_dir),
        "GIT_CONFIG_GLOBAL": "/dev/null",
        "GIT_CONFIG_NOSYSTEM": "1",
        "PYTHONDONTWRITEBYTECODE": "1",
        "EPF3_FRONTEND": "0",
        "LANG": "C.UTF-8",
    }
    for name in (
        "GIT_DIR",
        "GIT_WORK_TREE",
        "GIT_INDEX_FILE",
        "GIT_COMMON_DIR",
        "CLAUDE_PROJECT_DIR",
        "CLAUDE_CODE_SUBAGENT_MODEL",
        "EPF3_HOOKS",
        "EPF3_FORCE_COPY",
    ):
        monkeypatch.delenv(name, raising=False)
    for name, value in env.items():
        monkeypatch.setenv(name, value)
    return env


def _git(env, *args):
    return subprocess.run(
        [*GIT, *args], env=env, check=True, capture_output=True, text=True, timeout=60
    ).stdout


@pytest.fixture
def repo(tmp_path, machine):
    """A clean GitHub-origin repo with one tracked README.md and one commit."""
    root = tmp_path / "repo"
    _git(machine, "init", "-q", "-b", "main", str(root))
    _git(machine, "-C", str(root), "remote", "add", "origin", "git@github.com:example-owner/example-repo.git")
    (root / "README.md").write_text("example\n")
    _git(machine, "-C", str(root), "add", "README.md")
    _git(machine, "-C", str(root), "commit", "-q", "-m", "start")
    return root.resolve()


def _setup(env, repo, *args):
    return subprocess.run(
        [sys.executable, str(SETUP_PATH), *args, str(repo)],
        cwd=str(repo),
        env=env,
        capture_output=True,
        text=True,
        check=False,
        timeout=600,
    )


def _output(completed):
    return f"exit {completed.returncode}\nstdout:\n{completed.stdout}\nstderr:\n{completed.stderr}"


def _hook(repo, name):
    return repo / ".git" / "hooks" / name


def _write_hook(repo, name, text):
    path = _hook(repo, name)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    path.chmod(0o755)


def _report_lines(stdout):
    """The report lines of the bundle's shape: two spaces, a status word padded to 18 columns, then the text.

    A repo heading (the checkout's name, two spaces, its path) is not one: its path can hold a hook name.
    """
    found = []
    for line in stdout.splitlines():
        match = REPORT_LINE.match(line)
        if match and "  " not in match.group(1).rstrip():
            found.append(line)
    return found


def _hooks_per_line(stdout):
    """For each report line naming a trail hook in its text, the sorted hook names it carries; the lines sorted."""
    per_line = [sorted(set(HOOK_NAME.findall(REPORT_LINE.match(line).group(2)))) for line in _report_lines(stdout)]
    return sorted(names for names in per_line if names)


def _lines_naming(stdout, name):
    return [line for line in _report_lines(stdout) if name in HOOK_NAME.findall(REPORT_LINE.match(line).group(2))]


@pytest.fixture
def set_up_before_this_change(machine, repo):
    """A repo as the version before this change left it: the marked post-commit hook only, recorded as `trail_hook`."""
    _setup(machine, repo)
    _hook(repo, "post-merge").unlink()
    manifest_path = repo / ".git" / "epf3-install.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest.pop("trail_hooks", None)
    manifest["trail_hook"] = str(_hook(repo, "post-commit"))
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return repo


@pytest.fixture
def set_up(machine, repo):
    """A repo this version has set up: both hooks in place and current."""
    _setup(machine, repo)
    return repo


@pytest.fixture
def foreign_post_merge(repo):
    """A repo whose post-merge hook is its own, not ours, before any setup."""
    _write_hook(repo, "post-merge", FOREIGN_HOOK)
    return repo


# AC1: re-setup writes post-merge with the same marked script as post-commit, both executable.


def test_resetup_writes_post_merge_with_the_post_commit_script(machine, set_up_before_this_change):
    repo = set_up_before_this_change

    completed = _setup(machine, repo)

    assert _hook(repo, "post-merge").read_bytes() == _hook(repo, "post-commit").read_bytes(), _output(completed)


def test_resetup_post_merge_hook_carries_the_trail_mark(machine, set_up_before_this_change):
    repo = set_up_before_this_change

    completed = _setup(machine, repo)

    lines = _hook(repo, "post-merge").read_text(encoding="utf-8").splitlines()
    assert lines[1].startswith(setup.TRAIL_HOOK_MARK), _output(completed)


@pytest.mark.parametrize("name", HOOKS)
def test_resetup_leaves_each_trail_hook_executable(machine, set_up_before_this_change, name):
    repo = set_up_before_this_change

    completed = _setup(machine, repo)

    assert os.access(_hook(repo, name), os.X_OK) is True, _output(completed)


# AC1 with the Divergence resolution: --check gives each reported hook its own line, an unchanged one none.


def test_check_reports_each_missing_hook_on_its_own_line(machine, repo):
    completed = _setup(machine, repo, "--check")

    assert _hooks_per_line(completed.stdout) == [["post-commit"], ["post-merge"]], _output(completed)


def test_check_reports_an_out_of_date_post_merge_hook_on_its_own_line(machine, set_up):
    repo = set_up
    _write_hook(repo, "post-merge", f"#!/bin/sh\n{setup.TRAIL_HOOK_MARK}\necho an older rebuild\n")

    completed = _setup(machine, repo, "--check")

    assert _hooks_per_line(completed.stdout) == [["post-merge"]], _output(completed)


def test_check_reports_a_foreign_post_merge_hook_on_its_own_line(machine, foreign_post_merge):
    repo = foreign_post_merge

    completed = _setup(machine, repo, "--check")

    assert _hooks_per_line(completed.stdout) == [["post-commit"], ["post-merge"]], _output(completed)


def test_check_names_no_hook_already_in_place(machine, set_up):
    repo = set_up

    completed = _setup(machine, repo, "--check")

    assert _hooks_per_line(completed.stdout) == [], _output(completed)


@pytest.mark.parametrize("name", HOOKS)
def test_check_writes_no_trail_hook(machine, repo, name):
    completed = _setup(machine, repo, "--check")

    assert _hook(repo, name).exists() is False, _output(completed)


# AC3: --remove after re-setup deletes both marked hooks; a foreign post-merge is a clash, left alone.


@pytest.mark.parametrize("name", HOOKS)
def test_remove_after_resetup_deletes_each_marked_hook(machine, set_up_before_this_change, name):
    repo = set_up_before_this_change
    _setup(machine, repo)

    completed = _setup(machine, repo, "--remove")

    assert _hook(repo, name).exists() is False, _output(completed)


def test_setup_reports_a_foreign_post_merge_hook_as_a_clash(machine, foreign_post_merge):
    repo = foreign_post_merge

    completed = _setup(machine, repo)

    assert ["clash" in line.lower() for line in _lines_naming(completed.stdout, "post-merge")] == [True], _output(
        completed
    )


def test_setup_leaves_a_foreign_post_merge_hook_unchanged(machine, foreign_post_merge):
    repo = foreign_post_merge

    completed = _setup(machine, repo)

    assert _hook(repo, "post-merge").read_text(encoding="utf-8") == "#!/bin/sh\necho the repo's own merge hook\n", (
        _output(completed)
    )


def test_remove_leaves_a_foreign_post_merge_hook_unchanged(machine, foreign_post_merge):
    repo = foreign_post_merge
    _setup(machine, repo)

    completed = _setup(machine, repo, "--remove")

    assert _hook(repo, "post-merge").read_text(encoding="utf-8") == "#!/bin/sh\necho the repo's own merge hook\n", (
        _output(completed)
    )
