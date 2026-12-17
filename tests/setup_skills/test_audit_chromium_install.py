"""setup-skills installs Chromium for the visual audit once per machine, in repos that ship a UI.

Expected values come from spec frontend-visual-suite Behaviour 24 (given a repo setup-skills already
detects as shipping a UI, when it installs, then Chromium for the audit's pinned Playwright is present
afterwards, downloaded only when the machine's shared browser cache lacks it) and the ledger Bundle (the
cache is ~/.cache/ms-playwright or the folder PLAYWRIGHT_BROWSERS_PATH names; EPF3_FRONTEND=1 or 0
overrides the UI detection; run end to end the script prints a status line beginning `audit chromium`).

Seam: `python3 skills/setup-skills/setup.py <repo>` end to end, in an environment built from scratch as
tests/setup_skills/test_gitignore_region.py builds it (temporary HOME, CLAUDE_CONFIG_DIR and
XDG_CACHE_HOME, a PATH holding git, python3 and uv). PLAYWRIGHT_BROWSERS_PATH and UV_CACHE_DIR point at
the machine's real caches (ledger ruling: a temporary cache would download Chromium on every run), except
in the non-UI test, whose browser cache is an empty temporary folder.

Failure 10: the test that needs Chromium already in the cache skips where the cache holds none.
"""

import importlib.util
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
UV_BIN = shutil.which("uv")

_spec = importlib.util.spec_from_file_location(
    "setup_skills_audit_browser_probe", REPO / "tests" / "visual_audit" / "conftest.py"
)
probe = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(probe)

REAL_BROWSERS = probe.browser_cache()
REAL_UV_CACHE = (
    Path(os.environ["UV_CACHE_DIR"])
    if os.environ.get("UV_CACHE_DIR")
    else Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache") / "uv"
)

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


@pytest.fixture
def chromium_cached():
    """Skips where the shared browser cache holds no Chromium yet."""
    if not probe.chromium_in(REAL_BROWSERS):
        pytest.skip("Failure 10: no Chromium for the audit in the shared browser cache")


@pytest.fixture
def machine(tmp_path, monkeypatch):
    """The environment of one setup run, for a UI repo (frontend "1") or not ("0"), with a browser cache."""

    def build(frontend, browsers):
        home = tmp_path / "home"
        config = home / ".claude"
        config.mkdir(parents=True)
        cache = tmp_path / "cache"
        cache.mkdir()
        bin_dir = tmp_path / "bin"
        bin_dir.mkdir()
        (bin_dir / "git").symlink_to(GIT_BIN)
        (bin_dir / "python3").symlink_to(os.path.realpath(sys.executable))
        (bin_dir / "uv").symlink_to(UV_BIN)
        env = {
            "HOME": str(home),
            "CLAUDE_CONFIG_DIR": str(config),
            "XDG_CACHE_HOME": str(cache),
            "PATH": str(bin_dir),
            "GIT_CONFIG_GLOBAL": "/dev/null",
            "GIT_CONFIG_NOSYSTEM": "1",
            "PYTHONDONTWRITEBYTECODE": "1",
            "EPF3_FRONTEND": frontend,
            "PLAYWRIGHT_BROWSERS_PATH": str(browsers),
            "UV_CACHE_DIR": str(REAL_UV_CACHE),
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

    return build


def _repo(tmp_path, env):
    """A clean GitHub-origin repo with one tracked README.md and one commit."""
    root = tmp_path / "repo"
    subprocess.run([*GIT, "init", "-q", "-b", "main", str(root)], env=env, check=True, capture_output=True, timeout=60)
    subprocess.run(
        [*GIT, "-C", str(root), "remote", "add", "origin", "git@github.com:example-owner/example-repo.git"],
        env=env,
        check=True,
        capture_output=True,
        timeout=60,
    )
    (root / "README.md").write_text("example\n", encoding="utf-8")
    subprocess.run([*GIT, "-C", str(root), "add", "README.md"], env=env, check=True, capture_output=True, timeout=60)
    subprocess.run(
        [*GIT, "-C", str(root), "commit", "-q", "-m", "start"], env=env, check=True, capture_output=True, timeout=60
    )
    return root.resolve()


def _install(env, repo):
    return subprocess.run(
        [sys.executable, str(SETUP_PATH), str(repo)],
        cwd=str(repo),
        env=env,
        capture_output=True,
        text=True,
        check=False,
        timeout=1200,
    )


def _output(completed):
    return f"exit {completed.returncode}\nstdout:\n{completed.stdout}\nstderr:\n{completed.stderr}"


def _browser_entries(cache):
    """The browser folders of a cache; Playwright's own dot-folders (its install links) left out."""
    return sorted(path.name for path in cache.iterdir() if not path.name.startswith(".")) if cache.is_dir() else []


def test_ui_repo_install_prints_the_audit_chromium_line(tmp_path, machine):
    env = machine("1", REAL_BROWSERS)
    repo = _repo(tmp_path, env)

    completed = _install(env, repo)

    lines = [line for line in completed.stdout.splitlines() if re.match(r"\s*(?:[-*]\s+)?audit chromium\b", line)]
    assert lines != [], _output(completed)


def test_ui_repo_install_leaves_chromium_in_the_shared_cache(tmp_path, machine):
    env = machine("1", REAL_BROWSERS)
    repo = _repo(tmp_path, env)

    completed = _install(env, repo)

    assert probe.chromium_in(REAL_BROWSERS) != [], _output(completed)


def test_ui_repo_install_downloads_nothing_when_the_cache_holds_chromium(tmp_path, machine, chromium_cached):
    env = machine("1", REAL_BROWSERS)
    repo = _repo(tmp_path, env)
    before = _browser_entries(REAL_BROWSERS)

    completed = _install(env, repo)

    assert _browser_entries(REAL_BROWSERS) == before, _output(completed)


def test_non_ui_repo_install_leaves_the_browser_cache_empty(tmp_path, machine):
    browsers = tmp_path / "browsers"
    browsers.mkdir()
    env = machine("0", browsers)
    repo = _repo(tmp_path, env)

    completed = _install(env, repo)

    assert _browser_entries(browsers) == [], _output(completed)
