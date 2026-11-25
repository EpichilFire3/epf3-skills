"""Setup turns off Claude Code's bundled /ship and /steward in the repo's local settings.

Ticket #174, What to build: setup.py writes "skillOverrides": {"ship-local": "off", "steward": "off"}
into the repo's .claude/settings.local.json on install and on sync, merged with what is there: other
skillOverrides entries and other keys are kept, a re-run changes nothing, and the prune path removes
only these two entries. Setup's report names the override in one line, and its gap check flags a
repo whose settings lack it.

Seams (ledger, Bundle and Bundle round 1): `python3 setup.py <repo>` and `python3 setup.py --remove
<repo>`, run end to end; session-brief.py gaps(root) -> list[str] for the gap check. Every setup run
gets an environment built from scratch: a temporary HOME, CLAUDE_CONFIG_DIR and XDG_CACHE_HOME, and
a PATH holding only git and python3, so no Claude Code CLI, Node.js, prek or gh is there to reach the
machine or the network.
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
BRIEF_PATH = REPO / "skills" / "setup-skills" / "hooks" / "session-brief.py"
GIT_BIN = shutil.which("git")

OVERRIDE = {"ship-local": "off", "steward": "off"}
USER_KEYS = {
    "outputStyle": "Explanatory",
    "statusLine": {"type": "command", "command": "echo epf3-test-status"},
}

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

REPORT_NAMES_OVERRIDE = r"skillOverrides|(?<![\w-])ship-local(?![\w-])"
GAP_NAMES_OVERRIDE = r"skillOverrides|(?<![\w-])ship-local(?![\w-])|(?<![\w-])steward(?![\w-])"


@pytest.fixture
def machine(tmp_path, monkeypatch):
    """The environment every setup run and the gap check see: nothing of the real machine."""
    home = tmp_path / "home"
    config = home / ".claude"
    config.mkdir(parents=True)
    cache = tmp_path / "cache"
    cache.mkdir()
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    (bin_dir / "git").symlink_to(GIT_BIN)
    (bin_dir / "python3").symlink_to(os.path.realpath(sys.executable))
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
    """A clean GitHub-origin repo with one tracked file and one commit."""
    root = tmp_path / "repo"
    _git(machine, "init", "-q", "-b", "main", str(root))
    _git(machine, "-C", str(root), "remote", "add", "origin", "git@github.com:example-owner/example-repo.git")
    (root / "app.py").write_text("")
    _git(machine, "-C", str(root), "add", "app.py")
    _git(machine, "-C", str(root), "commit", "-q", "-m", "start")
    return root.resolve()


@pytest.fixture
def brief(machine):
    """session-brief.py loaded by its path, after the environment is isolated."""
    spec = importlib.util.spec_from_file_location("epf3_session_brief_skill_overrides", BRIEF_PATH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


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


def _install(env, repo):
    return _setup(env, repo)


def _remove(env, repo):
    return _setup(env, repo, "--remove")


def _settings_path(repo):
    return repo / ".claude" / "settings.local.json"


def _write_settings(repo, settings):
    path = _settings_path(repo)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(settings, indent=2) + "\n", encoding="utf-8")


def _read_settings(repo):
    return json.loads(_settings_path(repo).read_text(encoding="utf-8"))


def _output(completed):
    return f"exit {completed.returncode}\nstdout:\n{completed.stdout}\nstderr:\n{completed.stderr}"


def _with_overrides(repo, overrides):
    """Replace the installed settings' skillOverrides with `overrides`."""
    settings = _read_settings(repo)
    _write_settings(repo, {**settings, "skillOverrides": overrides})


def _without_overrides(repo):
    """Drop skillOverrides from the installed settings, as an install from before the ticket left it."""
    settings = _read_settings(repo)
    _write_settings(repo, {key: value for key, value in settings.items() if key != "skillOverrides"})


def _override_gaps(lines):
    return [line for line in lines if re.search(GAP_NAMES_OVERRIDE, line)]


# AC1: the override is written and merged.


def test_install_into_a_repo_with_no_settings_file_writes_ship_local_and_steward_off(machine, repo):
    completed = _install(machine, repo)

    assert _read_settings(repo).get("skillOverrides") == {"ship-local": "off", "steward": "off"}, _output(
        completed
    )


@pytest.mark.parametrize(
    ("before", "expected"),
    [
        (
            {"outputStyle": "Explanatory"},
            {"ship-local": "off", "steward": "off"},
        ),
        (
            {"skillOverrides": {}},
            {"ship-local": "off", "steward": "off"},
        ),
        (
            {"skillOverrides": {"my-own-skill": "off"}},
            {"my-own-skill": "off", "ship-local": "off", "steward": "off"},
        ),
        (
            {"skillOverrides": {"another-skill": "on", "my-own-skill": "off"}},
            {"another-skill": "on", "my-own-skill": "off", "ship-local": "off", "steward": "off"},
        ),
    ],
    ids=["key_missing", "empty_object", "one_other_entry", "two_other_entries"],
)
def test_install_merges_ship_local_and_steward_off_into_skill_overrides(machine, repo, before, expected):
    _write_settings(repo, before)

    completed = _install(machine, repo)

    assert _read_settings(repo).get("skillOverrides") == expected, _output(completed)


def test_install_keeps_the_settings_keys_that_were_there_before(machine, repo):
    _write_settings(repo, {**USER_KEYS, "skillOverrides": {"my-own-skill": "off"}})

    completed = _install(machine, repo)

    settings = _read_settings(repo)
    assert {key: settings.get(key) for key in USER_KEYS} == {
        "outputStyle": "Explanatory",
        "statusLine": {"type": "command", "command": "echo epf3-test-status"},
    }, _output(completed)


def test_rerun_on_an_installed_repo_writes_the_override_its_settings_lack(machine, repo):
    _install(machine, repo)
    _without_overrides(repo)

    completed = _install(machine, repo)

    assert _read_settings(repo).get("skillOverrides") == {"ship-local": "off", "steward": "off"}, _output(
        completed
    )


# AC2: a re-run changes nothing, and the install leaves git status alone.


def test_second_install_leaves_a_fresh_repos_settings_byte_identical(machine, repo):
    _install(machine, repo)
    first = _settings_path(repo).read_bytes()

    completed = _install(machine, repo)

    assert _settings_path(repo).read_bytes() == first, _output(completed)


def test_second_install_leaves_merged_user_settings_byte_identical(machine, repo):
    _write_settings(repo, {**USER_KEYS, "skillOverrides": {"another-skill": "on", "my-own-skill": "off"}})
    _install(machine, repo)
    first = _settings_path(repo).read_bytes()

    completed = _install(machine, repo)

    assert _settings_path(repo).read_bytes() == first, _output(completed)


def test_install_leaves_git_status_unchanged(machine, repo):
    completed = _install(machine, repo)

    status = _git(machine, "-C", str(repo), "status", "--porcelain", "--untracked-files=all")
    # B14: Install changes no tracked file except its own marked region in .gitignore, left uncommitted.
    other_paths = [line[3:] for line in status.splitlines() if line[3:] != ".gitignore"]
    assert other_paths == [], _output(completed)


# AC4: the report names the override in one line.


def test_install_report_names_the_override_in_one_line(machine, repo):
    completed = _install(machine, repo)

    lines = [line for line in completed.stdout.splitlines() if re.search(REPORT_NAMES_OVERRIDE, line)]
    assert len(lines) == 1, _output(completed)


# AC3: prune removes only the two entries.


def test_remove_drops_the_two_entries_and_keeps_another_skill_overrides_entry(machine, repo):
    _write_settings(repo, {**USER_KEYS, "skillOverrides": {"my-own-skill": "off"}})
    _install(machine, repo)

    completed = _remove(machine, repo)

    assert _read_settings(repo).get("skillOverrides") == {"my-own-skill": "off"}, _output(completed)


def test_remove_drops_the_skill_overrides_it_emptied(machine, repo):
    _write_settings(repo, USER_KEYS)
    _install(machine, repo)

    completed = _remove(machine, repo)

    assert "skillOverrides" not in _read_settings(repo), _output(completed)


# AC4: the gap check flags an installed repo whose settings lack the override.


def test_gap_check_names_an_installed_repo_whose_settings_have_no_skill_overrides(machine, repo, brief):
    _install(machine, repo)
    _without_overrides(repo)

    found = brief.gaps(repo)

    assert _override_gaps(found) != [], f"gaps: {found!r}"


@pytest.mark.parametrize(
    "overrides",
    [
        {},
        {"steward": "off"},
        {"ship-local": "off"},
        {"my-own-skill": "off"},
    ],
    ids=["empty_object", "steward_only", "ship_local_only", "other_entry_only"],
)
def test_gap_check_names_an_installed_repo_whose_skill_overrides_lack_an_entry(
    machine, repo, brief, overrides
):
    _install(machine, repo)
    _with_overrides(repo, overrides)

    found = brief.gaps(repo)

    assert _override_gaps(found) != [], f"gaps: {found!r}"


@pytest.mark.parametrize(
    "before",
    [
        USER_KEYS,
        {"skillOverrides": {"my-own-skill": "off"}},
    ],
    ids=["user_keys_only", "other_entry"],
)
def test_gap_check_is_silent_on_the_override_for_an_installed_repo_that_has_it(machine, repo, brief, before):
    _write_settings(repo, before)
    _install(machine, repo)

    found = brief.gaps(repo)

    assert _override_gaps(found) == [], f"gaps: {found!r}"


# disableBundledSkills (#169): the overrides switch the bundled /ship off but leave it the name.


def test_install_writes_disable_bundled_skills_true(machine, repo):
    completed = _install(machine, repo)

    assert _read_settings(repo).get("disableBundledSkills") is True, _output(completed)


def test_install_keeps_a_disable_bundled_skills_value_the_user_set(machine, repo):
    _write_settings(repo, {**USER_KEYS, "disableBundledSkills": False})

    completed = _install(machine, repo)

    assert _read_settings(repo).get("disableBundledSkills") is False, _output(completed)


def test_remove_drops_disable_bundled_skills_setup_added(machine, repo):
    _write_settings(repo, USER_KEYS)
    _install(machine, repo)

    completed = _remove(machine, repo)

    assert "disableBundledSkills" not in _read_settings(repo), _output(completed)


def test_remove_keeps_disable_bundled_skills_the_user_set(machine, repo):
    _write_settings(repo, {**USER_KEYS, "disableBundledSkills": True})
    _install(machine, repo)

    completed = _remove(machine, repo)

    assert _read_settings(repo).get("disableBundledSkills") is True, _output(completed)


def test_gap_check_names_an_installed_repo_without_disable_bundled_skills(machine, repo, brief):
    _install(machine, repo)
    settings = _read_settings(repo)
    _write_settings(repo, {k: v for k, v in settings.items() if k != "disableBundledSkills"})

    found = brief.gaps(repo)

    assert [line for line in found if "disableBundledSkills" in line] != [], f"gaps: {found!r}"


def test_gap_check_is_silent_on_disable_bundled_skills_when_present(machine, repo, brief):
    _install(machine, repo)

    found = brief.gaps(repo)

    assert [line for line in found if "disableBundledSkills" in line] == [], f"gaps: {found!r}"
