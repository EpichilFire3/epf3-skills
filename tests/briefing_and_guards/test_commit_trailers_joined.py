"""A commit whose trailers are split by blank lines is accepted, its trailers joined into one block.

Spec upstream-adoption, Behaviour 4; ticket UA-01, criterion 5. Git reads only the last paragraph of
a message as trailers, so its own trailer listing shows whether they are one block.

The seam is a real `git commit` in a temporary repository holding the installed config template
(skills/ship/hooks/pre-commit-config.yaml), whose commit-msg hook runs the template's join-trailers
and commit-trailer hooks through prek, in the order the template lists them.
"""

import shutil
import subprocess
from pathlib import Path

import pytest

TEMPLATE = Path(__file__).resolve().parents[2] / "skills" / "ship" / "hooks" / "pre-commit-config.yaml"

COMMIT_MSG_HOOK = """#!/bin/sh
exec prek run join-trailers commit-trailer --config .pre-commit-config.yaml \\
  --hook-stage commit-msg --commit-msg-filename "$1"
"""

SUBJECT = "feat(guards): run the guards in one process"
BODY = "One process starts for each call.\n\nThe limit is longer than before."
REFS = "Refs: #217"
CO_AUTHOR = "Co-Authored-By: Sam Example <sam@example.invalid>"
REVIEWER = "Reviewed-by: Kim Example <kim@example.invalid>"


@pytest.fixture
def repo(tmp_path, git_clean_env, git):
    root = tmp_path / "repo"
    root.mkdir()
    git(root, "init", "-q", "-b", "main")
    shutil.copy2(TEMPLATE, root / ".pre-commit-config.yaml")
    git(root, "add", ".pre-commit-config.yaml")
    git(root, "commit", "-q", "-m", "base")
    return root


@pytest.fixture
def commit(tmp_path, repo):
    """Commit an empty change with `message`, the commit-msg hook on; returns the finished process."""

    def run(message):
        hooks = tmp_path / "hooks"
        hooks.mkdir()
        hook = hooks / "commit-msg"
        hook.write_text(COMMIT_MSG_HOOK, encoding="utf-8")
        hook.chmod(0o755)
        message_file = tmp_path / "message.txt"
        message_file.write_text(message, encoding="utf-8")
        return subprocess.run(
            [
                "git",
                "-c",
                "user.name=epf3 test",
                "-c",
                "user.email=epf3-test@example.invalid",
                "-c",
                "commit.gpgsign=false",
                "-c",
                f"core.hooksPath={hooks}",
                "commit",
                "--allow-empty",
                "-F",
                str(message_file),
            ],
            cwd=str(repo),
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            check=False,
            timeout=300,
        )

    return run


@pytest.mark.parametrize(
    ("trailers", "expected"),
    [
        (f"{REFS}\n\n{CO_AUTHOR}", [CO_AUTHOR, REFS]),
        (f"{CO_AUTHOR}\n\n{REFS}", [CO_AUTHOR, REFS]),
        (f"{REFS}\n\n\n{CO_AUTHOR}", [CO_AUTHOR, REFS]),
        (f"{REFS}\n\n{REVIEWER}\n\n{CO_AUTHOR}", [CO_AUTHOR, REFS, REVIEWER]),
        (f"{REFS}\n{CO_AUTHOR}", [CO_AUTHOR, REFS]),
    ],
    ids=["ticket_first", "ticket_last", "two_blank_lines", "three_trailers", "already_one_block"],
)
def test_commit_with_trailers_split_by_blank_lines_has_one_trailer_block(repo, commit, git, trailers, expected):
    result = commit(f"{SUBJECT}\n\n{BODY}\n\n{trailers}\n")

    block = git(repo, "log", "-1", "--format=%(trailers:only=true)")
    assert (result.returncode, sorted(block.splitlines())) == (0, expected), result.stdout + result.stderr


def test_joining_the_trailers_leaves_the_body_as_written(repo, commit, git):
    result = commit(f"{SUBJECT}\n\n{BODY}\n\n{REFS}\n\n{CO_AUTHOR}\n")

    message = git(repo, "log", "-1", "--format=%B")
    assert message.startswith(f"{SUBJECT}\n\n{BODY}\n\n"), result.stdout + result.stderr


def test_commit_without_a_ticket_trailer_is_still_refused(repo, commit, git):
    result = commit(f"{SUBJECT}\n\n{BODY}\n\n{REVIEWER}\n\n{CO_AUTHOR}\n")

    assert (result.returncode != 0, git(repo, "log", "--format=%s")) == (True, "base"), result.stdout
