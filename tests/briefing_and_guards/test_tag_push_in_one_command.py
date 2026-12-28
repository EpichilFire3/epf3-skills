"""The git guard reads a tag created earlier in the same command as a tag, not a branch.

Spec upstream-adoption, Behaviour 5; ticket UA-01, criterion 6. The tag does not exist yet when the
guard runs, before the command. Every other push of a name that is not a long-lived branch stays
refused, and nothing is ever force-pushed.

The seam is skills/ship/hooks/guard-git.py, a PreToolUse hook on Bash, run with the hook JSON on
stdin in a repository with a bare origin and one ticket branch, feat/9-widget.
"""

from pathlib import Path

import pytest

GUARD_GIT = Path(__file__).resolve().parents[2] / "skills" / "ship" / "hooks" / "guard-git.py"

ALLOWED = (0, "allow")
REFUSED = (0, "deny")


@pytest.fixture
def pushing_repo(tmp_path, main_checkout, git):
    origin = tmp_path / "origin.git"
    origin.mkdir()
    git(origin, "init", "-q", "--bare", "-b", "main")
    git(main_checkout, "remote", "add", "origin", str(origin))
    git(main_checkout, "push", "-q", "origin", "main")
    git(main_checkout, "branch", "feat/9-widget")
    return main_checkout


@pytest.mark.parametrize(
    "command",
    [
        "git tag v1.2.3 && git push origin v1.2.3",
        'git tag -a v1.2.3 -m "Release 1.2.3" && git push origin v1.2.3',
        "git tag v1.2.3 HEAD && git push origin v1.2.3",
        "git tag v1.2.3\ngit push origin v1.2.3",
    ],
    ids=["lightweight", "annotated", "at_a_commit", "on_its_own_line"],
)
def test_push_of_a_tag_the_command_created_is_allowed(run_guard, verdict, pushing_repo, command):
    result = run_guard(GUARD_GIT, pushing_repo, "Bash", {"command": command})

    assert verdict(result) == ALLOWED, result.stdout


@pytest.mark.parametrize(
    "command",
    [
        "git push origin v1.2.3",
        "git push origin v1.2.3 && git tag v1.2.3",
        "git tag -l v1.2.3 && git push origin v1.2.3",
        "git tag v1.2.3 && git push origin feat/9-widget",
        "git tag v1.2.3 && git push origin v1.2.3 feat/9-widget",
        "git tag feat/9-widget && git push origin feat/9-widget",
        "git tag v1.2.3 && git push --force origin v1.2.3",
    ],
    ids=[
        "no_tag_created",
        "tag_created_after_the_push",
        "tag_only_listed",
        "ticket_branch_after_a_tag",
        "ticket_branch_beside_the_tag",
        "tag_named_like_a_branch",
        "forced",
    ],
)
def test_push_that_is_not_of_a_tag_created_earlier_is_denied(run_guard, verdict, pushing_repo, command):
    result = run_guard(GUARD_GIT, pushing_repo, "Bash", {"command": command})

    assert verdict(result) == REFUSED, result.stdout + result.stderr
