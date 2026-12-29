"""Harness for the startup briefing, the shared guard process and the refusals it no longer makes.

Spec upstream-adoption, Behaviour 1 to 7 and Failure 55; ticket UA-01. The seams:

- skills/setup-skills/hooks/session-brief.py, a SessionStart hook run twice, with no argument (the
  rules text) and with --runs (the runs text);
- skills/setup-skills/hooks/guards.py, the one PreToolUse hook, run from a project's
  .claude/skills, and the settings skills/setup-skills/setup.py writes;
- the guards guard-git.py and guard-test-author.py run alone;
- skills/ship/merge.py and the commit-msg hooks of skills/ship/hooks/pre-commit-config.yaml.

The temporary main checkout, its worktrees and the implementer's dispatched world are
tests/worktree_rules/conftest.py's, loaded by path and re-exported.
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
TESTS = REPO / "tests"
SKILLS = REPO / "skills"

SETUP = SKILLS / "setup-skills" / "setup.py"
SESSION_BRIEF = SKILLS / "setup-skills" / "hooks" / "session-brief.py"
GUARDS_IN_PROJECT = ".claude/skills/setup-skills/hooks/guards.py"


def _load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


harness = _load(TESTS / "worktree_rules" / "conftest.py", "briefing_and_guards_worktree_harness")
model = harness.model
SESSION_ID = harness.SESSION_ID

git_clean_env = harness.git_clean_env
git = harness.git
make_main = harness.make_main
main_checkout = harness.main_checkout
add_worktree = harness.add_worktree
paths_module = harness.paths_module
implementer_tree = harness.implementer_tree
hand_ledger_to_implementer = harness.hand_ledger_to_implementer
dispatched_tree = harness.dispatched_tree
verdict = harness.verdict
refusal_reason = harness.refusal_reason


@pytest.fixture
def event_model():
    """tests/hook_event_model.py, the shared model every hook input is taken from."""
    return model


@pytest.fixture
def session_id():
    """The session every guarded tool call and every implementer dispatch happens in."""
    return SESSION_ID


@pytest.fixture
def hook_env(tmp_path, monkeypatch, git_clean_env):
    """HOME, the state dir and Claude Code's config dir in temporary folders, git's own config cut
    off, a committer for the git commands a script under test runs, and no ssh."""
    folders = {
        "HOME": "hook-home",
        "XDG_STATE_HOME": "hook-state",
        "CLAUDE_CONFIG_DIR": "hook-claude-config",
        "EPF3_CLEANROOM_HOME": "hook-cleanroom",
    }
    for variable, folder in folders.items():
        (tmp_path / folder).mkdir()
        monkeypatch.setenv(variable, str(tmp_path / folder))
    for name in ("CLAUDE_PROJECT_DIR", "CLAUDE_PID", "CLAUDE_CODE_SESSION_ID", "EPF3_HOOKS"):
        monkeypatch.delenv(name, raising=False)
    for role in ("AUTHOR", "COMMITTER"):
        monkeypatch.setenv(f"GIT_{role}_NAME", "epf3 test")
        monkeypatch.setenv(f"GIT_{role}_EMAIL", "epf3-test@example.invalid")
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", "/dev/null")
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    monkeypatch.setenv("GIT_SSH_COMMAND", "false")
    return tmp_path / "hook-home"


@pytest.fixture
def run_guard(hook_env):
    """Run a PreToolUse hook script on one tool call made in `root`, by the main thread or by an
    agent of type `agent_type`; returns the finished process."""

    def run(script, root, tool_name, tool_input, agent_type=None):
        agent = {
            True: {},
            False: {"agent_type": agent_type, "agent_id": f"{agent_type}-under-test"},
        }[agent_type is None]
        hook_input = model.tool_call(SESSION_ID, root, tool_name, tool_input, **agent)
        return harness._run_script(script, hook_input, root, root)

    return run


@pytest.fixture
def ask_guards(run_guard):
    """Run the shared guard process installed in the project `root` on one tool call."""

    def ask(root, tool_name, tool_input, agent_type=None):
        return run_guard(root / GUARDS_IN_PROJECT, root, tool_name, tool_input, agent_type)

    return ask


@pytest.fixture
def link_skills():
    """Install the skills into a project the way setup does: one link per skill."""

    def link(root):
        installed = root / ".claude" / "skills"
        installed.mkdir(parents=True)
        for skill in SKILLS.iterdir():
            (installed / skill.name).symlink_to(skill)
        return root

    return link


@pytest.fixture
def copy_skills():
    """Install a real copy of the skills into a project, so a test can replace one guard's script."""

    def copy(root):
        ignored = shutil.ignore_patterns("__pycache__", "node_modules")
        shutil.copytree(SKILLS, root / ".claude" / "skills", ignore=ignored)
        return root

    return copy


@pytest.fixture
def write_settings(tmp_path, hook_env):
    """Run setup's write_settings on a project whose settings file holds `before`; returns the
    settings it wrote."""

    def write(before):
        setup = _load(SETUP, "briefing_and_guards_setup")
        project = tmp_path / "wired-project"
        common = tmp_path / "wired-git-common"
        (project / ".claude").mkdir(parents=True)
        common.mkdir()
        path = project / ".claude" / "settings.local.json"
        path.write_text(json.dumps(before), encoding="utf-8")
        setup.write_settings(project, common, "python3", {})
        return json.loads(path.read_text(encoding="utf-8"))

    return write


def _watches(matcher, subject):
    return matcher in (None, "", "*") or re.fullmatch(matcher, subject) is not None


@pytest.fixture
def hooks_fired():
    """The hook entries of `event` whose group's matcher matches `subject` (a tool name, or a
    session start's source): each one is a process Claude Code starts."""

    def fired(settings, event, subject):
        return [
            entry
            for group in settings.get("hooks", {}).get(event, [])
            if _watches(group.get("matcher"), subject)
            for entry in group["hooks"]
        ]

    return fired


@pytest.fixture
def github_repo(main_checkout, git):
    """A main checkout whose origin is on GitHub, which the briefing needs to speak at all."""
    git(main_checkout, "remote", "add", "origin", "git@github.com:example-owner/example-repo.git")
    return main_checkout


def _hook_text(stdout):
    """The text a SessionStart hook hands the session: its stdout, plain or in hook JSON."""
    if stdout.lstrip().startswith("{"):
        return json.loads(stdout)["hookSpecificOutput"]["additionalContext"]
    return stdout


@pytest.fixture
def briefing(github_repo):
    """The text session-brief.py gives a session starting in the project, for the given arguments."""

    def read(*args):
        result = subprocess.run(
            [sys.executable, str(SESSION_BRIEF), *args],
            input=json.dumps(model.session_start("briefing-test-session", github_repo, "startup")),
            cwd=str(github_repo),
            env={**os.environ, "CLAUDE_PROJECT_DIR": str(github_repo)},
            capture_output=True,
            text=True,
            check=False,
            timeout=120,
        )
        return _hook_text(result.stdout)

    return read
