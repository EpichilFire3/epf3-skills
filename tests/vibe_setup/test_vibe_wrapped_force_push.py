"""Vibe mode still refuses Claude's force-push over main behind a keyword, a wrapper or a nested shell.

Ticket #225, criterion 8: the vibe setup and the full setup share one reading of these forms. The
seams are git itself in a project with the vibe setup, run as Claude Code's Bash tool runs it, and
vibe.py guard, the hook /vibe turns on for its session, which only reads the command.
"""

import pytest

ALLOWED = (0, "allow")
REFUSED = (0, "deny")


@pytest.mark.parametrize(
    "command",
    [
        "if true; then git push --force origin main; fi",
        "timeout 60 git push --force origin main",
        "echo main | xargs git push --force origin",
        "bash -c 'git push --force origin main'",
        "if true; then env GIT_TRACE=0 sh -c 'git push --force origin main'; fi",
    ],
    ids=["keyword", "wrapper", "xargs", "nested_shell", "combination"],
)
def test_claudes_wrapped_force_push_over_main_is_refused_in_a_vibe_project(
    machine, vibe_repo, described, refusal_names, command
):
    before = machine.git(vibe_repo, "ls-remote", "origin", "refs/heads/main")
    machine.rewrite_tip(vibe_repo)

    result = machine.shell(vibe_repo, command, "claude")

    after = machine.git(vibe_repo, "ls-remote", "origin", "refs/heads/main")
    assert (result.returncode != 0, refusal_names(result, "main"), after) == (True, True, before), described(result)


@pytest.mark.parametrize(
    "command",
    [
        "if true; then git push --force origin main; fi",
        "while ! git push --force origin main; do echo again; done",
        "sudo -u root git push --force origin main",
        "timeout -k 5 60 git push --force origin main",
        "true | xargs -n 1 git push --force origin main",
        "bash -c 'git push --force origin main'",
        "sh -c 'git push --force origin main'",
        "if true; then sudo timeout 60 git push --force origin main; fi",
    ],
    ids=["then", "while_not", "sudo", "timeout", "xargs", "bash", "sh", "combination"],
)
def test_a_vibe_session_refuses_a_wrapped_force_push_without_the_hard_stops(machine, session_repo, command):
    assert machine.vibe_guard(session_repo, command) == REFUSED


@pytest.mark.parametrize(
    "command",
    [
        "if true; then git status; fi",
        "sudo timeout 60 git status",
        "bash -c 'git status'",
        "echo then git push --force origin main",
    ],
    ids=["keyword", "wrappers", "nested_shell", "only_mentioned"],
)
def test_a_vibe_session_lets_a_wrapped_harmless_command_run(machine, session_repo, command):
    assert machine.vibe_guard(session_repo, command) == ALLOWED
