"""/vibe gives one session of a project with no epf3 setup the advice and the hard stops, and leaves nothing.

Spec upstream-adoption, Behaviour 35, 32 and Failure 55 and 65; ticket UA-05, criteria 8 and 9. Seams:
vibe.py session, what /vibe prints; vibe.py guard, the PreToolUse hook the user's /vibe skill turns on
for its session; and Claude's own git commands in the form /vibe tells it to write,
`git -c core.hooksPath="<session hooks folder>" ...` (ledger, Bundle, round 1, answers 4 and 5).
"""

import json
import re

import pytest

ALLOWED = (0, "allow")
REFUSED = (0, "deny")


# The command is the user's, not the project's.


def test_setup_gives_the_user_the_vibe_command_with_its_guard(machine, session_repo):
    text = (machine.config / "skills" / "vibe" / "SKILL.md").read_text(encoding="utf-8")

    frontmatter = text.split("\n---", 1)[0]
    assert ("PreToolUse" in frontmatter, re.search(r"vibe\.py\W+guard\b", frontmatter) is None) == (True, False)


# Criterion 8: the advice.


def test_vibe_gives_the_session_the_code_and_ui_rules(machine, session_repo, described):
    result = machine.vibe_session(session_repo)

    carried = [m for m in ("# Core profile", "# Goal profile: frontend visual") if m in result.stdout]
    assert carried == ["# Core profile", "# Goal profile: frontend visual"], described(result)


def test_vibe_tells_claude_the_form_that_carries_the_hard_stops(machine, session_repo, described):
    result = machine.vibe_session(session_repo)

    assert f'core.hooksPath="{machine.session_hooks}"' in result.stdout, described(result)


# Criterion 8: Claude's own commits and pushes meet the two stops.


@pytest.mark.parametrize(
    "command",
    ["git commit -m wip", "git merge feature", "git push origin main", "git push --force origin main", "git pull"],
    ids=["commit", "merge", "push", "force_push", "pull"],
)
def test_a_vibe_session_refuses_a_git_command_without_the_hard_stops(machine, session_repo, command):
    assert machine.vibe_guard(session_repo, command) == REFUSED


@pytest.mark.parametrize("command", ["commit --no-verify -m wip", "push --no-verify origin main"], ids=["commit", "push"])
def test_a_vibe_session_refuses_a_git_command_that_skips_the_hard_stops(machine, session_repo, command):
    assert machine.vibe_guard(session_repo, machine.in_vibe_session(command)) == REFUSED


@pytest.mark.parametrize("command", ["commit -m wip", "push origin main"], ids=["commit", "push"])
def test_a_vibe_session_lets_a_git_command_with_the_hard_stops_run(machine, session_repo, command):
    assert machine.vibe_guard(session_repo, machine.in_vibe_session(command)) == ALLOWED


@pytest.mark.parametrize("command", ["git status", "ls"], ids=["git_status", "ls"])
def test_a_vibe_session_lets_any_other_command_run(machine, session_repo, command):
    assert machine.vibe_guard(session_repo, command) == ALLOWED


def test_claudes_commit_of_a_secret_in_a_vibe_session_is_refused_naming_the_file(
    machine, session_repo, fake_secret, described, refusal_names
):
    before = machine.head(session_repo)
    machine.stage(session_repo, "k.py", fake_secret)

    result = machine.shell(session_repo, machine.in_vibe_session("commit -m wip"), "claude")

    assert (result.returncode != 0, refusal_names(result, "k.py"), machine.head(session_repo)) == (
        True,
        True,
        before,
    ), described(result)


def test_claudes_other_commits_in_a_vibe_session_are_recorded_as_written(machine, session_repo, described):
    machine.stage(session_repo, "app.py", "VALUE = 1\n")

    result = machine.shell(session_repo, machine.in_vibe_session("commit -m wip"), "claude")

    assert (result.returncode, machine.git(session_repo, "log", "-1", "--format=%B")) == (0, "wip"), described(result)


def test_claudes_commit_in_a_vibe_session_goes_through_unscanned_and_says_so(
    machine, session_repo, fake_secret, described
):
    machine.lose_scanner("missing")
    machine.stage(session_repo, "k.py", fake_secret)

    result = machine.shell(session_repo, machine.in_vibe_session("commit -m wip"), "claude")

    said = "not scanned" in result.stdout + result.stderr
    assert (result.returncode, machine.git(session_repo, "log", "-1", "--format=%B"), said) == (0, "wip", True), (
        described(result)
    )


def test_claudes_force_push_over_main_in_a_vibe_session_is_refused(machine, session_repo, described, refusal_names):
    before = machine.git(session_repo, "ls-remote", "origin", "refs/heads/main")
    machine.rewrite_tip(session_repo)

    result = machine.shell(session_repo, machine.in_vibe_session("push --force origin main"), "claude")

    after = machine.git(session_repo, "ls-remote", "origin", "refs/heads/main")
    assert (result.returncode != 0, refusal_names(result, "main"), after) == (True, True, before), described(result)


def test_claudes_force_push_of_another_branch_in_a_vibe_session_goes_through(machine, session_repo, described):
    machine.git(session_repo, "switch", "-q", "feature")
    machine.rewrite_tip(session_repo)

    result = machine.shell(session_repo, machine.in_vibe_session("push --force origin feature"), "claude")

    pushed = machine.git(machine.tmp / "origin.git", "rev-parse", "refs/heads/feature")
    assert (result.returncode, pushed) == (0, machine.head(session_repo)), described(result)


# Criterion 8: nothing is left in the project.


def test_a_vibe_session_leaves_no_new_file_and_no_git_hook(machine, session_repo):
    before = machine.state(session_repo)
    machine.vibe_session(session_repo)
    machine.stage(session_repo, "app.py", "VALUE = 1\n")
    commit = machine.in_vibe_session("commit -q -m wip")
    machine.vibe_guard(session_repo, commit)
    machine.shell(session_repo, commit, "claude")
    machine.shell(session_repo, machine.in_vibe_session("push -q origin main"), "claude")

    after = machine.state(session_repo)

    assert (sorted(after["files"]), after["git hooks"], after["git config"], after["manifests"]) == (
        ["README.md", "app.py"],
        before["git hooks"],
        before["git config"],
        {},
    )


# Failure 55: a guard that cannot do its work refuses nothing. Exit code 2 would refuse the call.


@pytest.mark.parametrize(
    "text",
    ["", "not json", "[]", json.dumps({"tool_name": "Bash", "tool_input": None})],
    ids=["nothing", "not_json", "a_list", "null_tool_input"],
)
def test_the_vibe_guard_refuses_nothing_when_its_input_breaks_it(machine, session_repo, described, text):
    result = machine.vibe_guard_raw(session_repo, text)

    assert (result.returncode == 2, "deny" in result.stdout) == (False, False), described(result)


# Criterion 9: /vibe in a project that has the vibe setup.


def test_vibe_changes_nothing_in_a_vibe_project(machine, vibe_repo, described):
    before = machine.state(vibe_repo)

    result = machine.vibe_session(vibe_repo)

    after = machine.state(vibe_repo)
    assert [part for part in before if after[part] != before[part]] == [], described(result)


def test_vibe_says_vibe_mode_is_already_on_in_a_vibe_project(machine, vibe_repo, described):
    result = machine.vibe_session(vibe_repo)

    reply = " ".join(result.stdout.split()).lower()
    assert ("vibe mode" in reply, "already on" in reply) == (True, True), described(result)


def test_the_vibe_guard_refuses_nothing_in_a_vibe_project(machine, vibe_repo):
    assert machine.vibe_guard(vibe_repo, "git commit -m wip") == ALLOWED
