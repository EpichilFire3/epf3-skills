"""The guards of one tool call run in one process, and a crash in one leaves the others deciding.

Spec upstream-adoption, Behaviour 3: guards for the same event run in one process, with a time limit
longer than the longest any of them has today, and each guard's verdict is what it was before.
Failure 55: a guard that crashes denies nothing, and the other guards still decide. Ticket UA-01,
criteria 3 and 4.

The limits before the ticket: 5 or 10 seconds for the settings-file guards; the guards wired in the
agents' frontmatter set none and had Claude Code's default, 600 seconds. An entry with no timeout
has that default.
"""

import os
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
JOURNAL = REPO / "skills" / "recover" / "hooks" / "journal.py"

ALLOWED = (0, "allow")
REFUSED = (0, "deny")
DEFAULT_LIMIT_S = 600

GUARD_GIT = "ship/hooks/guard-git.py"
GUARD_TEST_AUTHOR = "implement-tests/hooks/guard-test-author.py"

FORCE_PUSH = {"command": "git push --force origin main"}

OLD_WIRING = {
    "hooks": {
        "PreToolUse": [
            {
                "matcher": "Bash",
                "hooks": [
                    {
                        "type": "command",
                        "command": '"python3" "$CLAUDE_PROJECT_DIR/.claude/skills/ship/hooks/guard-git.py"',
                        "timeout": 10,
                    }
                ],
            },
            {
                "matcher": "Agent",
                "hooks": [
                    {
                        "type": "command",
                        "command": '"python3" "$CLAUDE_PROJECT_DIR/.claude/skills/setup-skills/hooks/guard-dispatch.py"',
                        "timeout": 5,
                    }
                ],
            },
        ]
    }
}

# How a guard script can crash: in its main(), while it loads, or because it does not compile.
CRASHES = {
    "in_main": 'def main():\n    raise RuntimeError("crash under test")\n\n\nif __name__ == "__main__":\n    main()\n',
    "on_load": 'raise RuntimeError("crash under test")\n',
    "syntax_error": "def main(:\n",
}


@pytest.mark.parametrize("tool_name", ["Read", "Grep", "Write", "Bash", "Agent"])
def test_a_tool_call_starts_one_guard_process(write_settings, hooks_fired, tool_name):
    settings = write_settings({})

    commands = [entry["command"] for entry in hooks_fired(settings, "PreToolUse", tool_name)]
    assert [command.count("setup-skills/hooks/guards.py") for command in commands] == [1], commands


@pytest.mark.parametrize("tool_name", ["Bash", "Agent"])
def test_setup_over_the_old_wiring_leaves_one_guard_process(write_settings, hooks_fired, tool_name):
    settings = write_settings(OLD_WIRING)

    commands = [entry["command"] for entry in hooks_fired(settings, "PreToolUse", tool_name)]
    assert [command.count("setup-skills/hooks/guards.py") for command in commands] == [1], commands


@pytest.mark.parametrize("role", ["implementer", "test-author"])
def test_agent_frontmatter_starts_no_guard_process_of_its_own(role):
    frontmatter = (REPO / "agents" / f"{role}.md").read_text(encoding="utf-8").split("\n---", 1)[0]

    assert (f"name: {role}" in frontmatter, "PreToolUse" in frontmatter) == (True, False)


@pytest.mark.parametrize("tool_name", ["Read", "Bash", "Agent"])
def test_the_shared_guard_limit_is_longer_than_10_seconds(write_settings, hooks_fired, tool_name):
    settings = write_settings({})

    limits = [entry.get("timeout", DEFAULT_LIMIT_S) for entry in hooks_fired(settings, "PreToolUse", tool_name)]
    assert (limits != [], [limit for limit in limits if limit <= 10]) == (True, [])


@pytest.mark.parametrize("tool_name", ["Read", "Write"])
def test_the_shared_guard_limit_is_longer_than_the_agent_guards_default(write_settings, hooks_fired, tool_name):
    settings = write_settings({})

    limits = [entry.get("timeout", DEFAULT_LIMIT_S) for entry in hooks_fired(settings, "PreToolUse", tool_name)]
    assert (limits != [], [limit for limit in limits if limit <= 600]) == (True, [])


def _plain_dispatch(root):
    return {
        "description": "summary",
        "prompt": "Summarise the open tickets.",
        "subagent_type": "general-purpose",
    }


# id -> (tool, input for the project root, caller or None for the main thread, verdict before)
VERDICTS = {
    "main-reads-source": ("Read", lambda root: {"file_path": f"{root}/src/app.py"}, None, ALLOWED),
    "main-writes-a-test": (
        "Write",
        lambda root: {"file_path": f"{root}/tests/test_app.py", "content": "VALUE = 1\n"},
        None,
        ALLOWED,
    ),
    "main-git-status": ("Bash", lambda root: {"command": "git status"}, None, ALLOWED),
    "main-force-push": ("Bash", lambda root: FORCE_PUSH, None, REFUSED),
    "main-plain-dispatch": ("Agent", _plain_dispatch, None, ALLOWED),
    "main-dispatch-in-own-worktree": (
        "Agent",
        lambda root: {**_plain_dispatch(root), "isolation": "worktree"},
        None,
        REFUSED,
    ),
    "test-author-reads-source": ("Read", lambda root: {"file_path": f"{root}/src/app.py"}, "test-author", REFUSED),
    "test-author-reads-a-test": (
        "Read",
        lambda root: {"file_path": f"{root}/tests/test_app.py"},
        "test-author",
        ALLOWED,
    ),
    "test-author-shell": ("Bash", lambda root: {"command": "git status"}, "test-author", REFUSED),
    "implementer-writes-unbound": (
        "Write",
        lambda root: {"file_path": f"{root}/src/app.py", "content": "VALUE = 2\n"},
        "implementer",
        REFUSED,
    ),
}


@pytest.mark.parametrize("case", sorted(VERDICTS), ids=sorted(VERDICTS))
def test_a_call_gets_the_verdict_its_guard_gave_before(ask_guards, verdict, link_skills, main_checkout, case):
    root = link_skills(main_checkout)
    tool_name, tool_input, caller, expected = VERDICTS[case]

    result = ask_guards(root, tool_name, tool_input(root), caller)

    assert verdict(result) == expected, result.stdout + result.stderr


def test_a_dispatched_implementer_still_writes_in_its_worktree(ask_guards, verdict, link_skills, dispatched_tree):
    root = link_skills(dispatched_tree.main)
    target = dispatched_tree.worktree / "src" / "app.py"

    result = ask_guards(root, "Write", {"file_path": str(target), "content": "VALUE = 2\n"}, "implementer")

    assert verdict(result) == ALLOWED, result.stdout


@pytest.fixture
def paused_project(dispatched_tree, link_skills, session_id):
    """The dispatched world after the user paused its session."""
    root = link_skills(dispatched_tree.main)
    subprocess.run(
        [sys.executable, str(JOURNAL), "pause"],
        cwd=str(root),
        env={
            **os.environ,
            "CLAUDE_PROJECT_DIR": str(root),
            "CLAUDE_CODE_SESSION_ID": session_id,
        },
        capture_output=True,
        text=True,
        check=True,
        timeout=60,
    )
    return root


def test_a_dispatch_in_a_paused_session_is_still_refused(ask_guards, verdict, paused_project):
    result = ask_guards(paused_project, "Agent", _plain_dispatch(paused_project))

    assert verdict(result) == REFUSED, result.stdout + result.stderr


@pytest.fixture
def project_with_crash(main_checkout, copy_skills):
    """A project whose installed guard `relative` crashes the way `crash` names."""

    def make(relative, crash):
        root = copy_skills(main_checkout)
        (root / ".claude" / "skills" / relative).write_text(CRASHES[crash], encoding="utf-8")
        return root

    return make


# Two guards watch a test-author's shell call: guard-git.py denies the force push and
# guard-test-author.py denies any shell, so with either one crashed the other still denies.
@pytest.mark.parametrize(
    ("crashed", "crash"),
    [
        (GUARD_GIT, "in_main"),
        (GUARD_GIT, "on_load"),
        (GUARD_GIT, "syntax_error"),
        (GUARD_TEST_AUTHOR, "in_main"),
    ],
    ids=["git_guard_in_main", "git_guard_on_load", "git_guard_syntax_error", "author_guard_in_main"],
)
def test_a_deny_stands_when_another_guard_crashes(ask_guards, verdict, project_with_crash, crashed, crash):
    root = project_with_crash(crashed, crash)

    result = ask_guards(root, "Bash", FORCE_PUSH, "test-author")

    assert verdict(result) == REFUSED, result.stdout + result.stderr


@pytest.mark.parametrize("crash", sorted(CRASHES), ids=sorted(CRASHES))
def test_a_call_goes_through_when_its_only_objecting_guard_crashes(ask_guards, verdict, project_with_crash, crash):
    root = project_with_crash(GUARD_GIT, crash)

    result = ask_guards(root, "Bash", FORCE_PUSH)

    assert verdict(result) == ALLOWED, result.stdout + result.stderr
