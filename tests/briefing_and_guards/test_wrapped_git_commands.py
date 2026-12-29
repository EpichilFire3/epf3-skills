"""The git guard judges the git command that really runs behind a keyword, a wrapper or a nested shell.

Ticket #225, criteria 1 to 6. A denied git command gets the denial the plain command gets, an allowed
one goes through, and so does a command that only mentions such text or that the guard cannot read.

The seam is skills/ship/hooks/guard-git.py, a PreToolUse hook on Bash, run with the hook JSON on
stdin in a repository with a bare origin, on the ticket branch feat/9-widget. The guard only reads
the commands; none of them runs.
"""

from pathlib import Path

import pytest

GUARD_GIT = Path(__file__).resolve().parents[2] / "skills" / "ship" / "hooks" / "guard-git.py"

ALLOWED = (0, "allow")
REFUSED = (0, "deny")

FORCE_PUSH = "git push --force origin main"
SKIPPING_COMMIT = "git commit --no-verify -m wip"

# In each form, %s is where the git command stands.
KEYWORDS = {
    "if": "if %s; then echo done; fi",
    "then": "if true; then %s; fi",
    "elif": "if false; then echo no; elif %s; then echo done; fi",
    "else": "if false; then echo no; else %s; fi",
    "while": "while %s; do echo again; done",
    "until": "until %s; do echo again; done",
    "do": "for turn in 1 2; do %s; done",
    "not": "! %s",
}

WRAPPERS = {
    "time": "time %s",
    "timeout": "timeout 60 %s",
    "command": "command %s",
    "exec": "exec %s",
    "nice": "nice %s",
    "nohup": "nohup %s",
    "setsid": "setsid %s",
    "stdbuf": "stdbuf -oL %s",
    "sudo": "sudo %s",
    "env": "env %s",
    "xargs": "true | xargs %s",
}

WRAPPERS_WITH_OPTIONS = {
    "time_flag": "time -p %s",
    "timeout_separate_values": "timeout -k 5 -s KILL 60 %s",
    "timeout_attached_value": "timeout --signal=KILL 1m %s",
    "command_flag": "command -p %s",
    "exec_separate_value": "exec -a pusher %s",
    "nice_separate_value": "nice -n 5 %s",
    "nice_attached_value": "nice --adjustment=5 %s",
    "setsid_flag": "setsid --wait %s",
    "stdbuf_two_attached_values": "stdbuf -oL -eL %s",
    "stdbuf_separate_value": "stdbuf -o L %s",
    "sudo_flag_then_separate_value": "sudo -E -u root %s",
    "sudo_attached_value": "sudo --user=root %s",
    "env_options_then_assignment": "env -i -u HOME GIT_TRACE=0 %s",
    "env_end_of_options": "env -- %s",
    "xargs_separate_values": "true | xargs -n 1 -P 4 %s",
    "xargs_replacement": "true | xargs -I {} %s",
}

NESTED_SHELLS = {
    "bash_double_quotes": 'bash -c "%s"',
    "bash_single_quotes": "bash -c '%s'",
    "sh": "sh -c '%s'",
    "clustered_flags": "bash -lc '%s'",
    "flag_before": "bash -x -c '%s'",
    "option_with_value_before": "bash -o pipefail -c '%s'",
    "arguments_after": "bash -c '%s' name first",
    "second_command_of_the_string": "bash -c 'echo start; %s'",
}

COMBINATIONS = {
    "the_tickets_example": "then sudo timeout 60 %s",
    "keyword_and_two_wrappers": "if true; then sudo timeout 60 %s; fi",
    "two_keywords": "while ! %s; do echo again; done",
    "keywords_wrapper_and_assignment": "if ! timeout -k 5 60 env GIT_TRACE=0 %s; then echo no; fi",
    "three_wrappers": "nohup nice -n 5 setsid %s",
    "wrapper_and_shell": "sudo -u root bash -c '%s'",
    "keyword_in_a_shell": "bash -c 'if true; then %s; fi'",
    "wrapper_in_a_shell": "sh -c 'timeout 60 %s'",
    "shell_in_a_shell": "bash -c \"sh -c '%s'\"",
}


def _cases(forms):
    return pytest.mark.parametrize("form", forms.values(), ids=forms.keys())


@pytest.fixture
def ticket_repo(tmp_path, main_checkout, git):
    origin = tmp_path / "origin.git"
    origin.mkdir()
    git(origin, "init", "-q", "--bare", "-b", "main")
    git(main_checkout, "remote", "add", "origin", str(origin))
    git(main_checkout, "push", "-q", "origin", "main")
    git(main_checkout, "switch", "-q", "-c", "feat/9-widget")
    return main_checkout


@pytest.fixture
def ask(run_guard, ticket_repo):
    """Run the git guard on one Bash command; returns the finished process."""

    def run(command):
        return run_guard(GUARD_GIT, ticket_repo, "Bash", {"command": command})

    return run


@pytest.fixture
def plain_reason(ask, refusal_reason):
    """The reason the guard gives for refusing a command as it stands, in no form."""

    def read(command):
        return refusal_reason(ask(command))

    return read


# Criteria 1 to 4: the denial of the plain command.


@_cases(KEYWORDS)
def test_a_force_push_behind_a_keyword_gets_the_plain_denial(ask, plain_reason, verdict, refusal_reason, form):
    expected = plain_reason(FORCE_PUSH)

    result = ask(form % FORCE_PUSH)

    assert (verdict(result), refusal_reason(result)) == (REFUSED, expected), result.stdout + result.stderr


@_cases(WRAPPERS)
def test_a_force_push_behind_a_wrapper_gets_the_plain_denial(ask, plain_reason, verdict, refusal_reason, form):
    expected = plain_reason(FORCE_PUSH)

    result = ask(form % FORCE_PUSH)

    assert (verdict(result), refusal_reason(result)) == (REFUSED, expected), result.stdout + result.stderr


@_cases(WRAPPERS_WITH_OPTIONS)
def test_a_force_push_behind_a_wrapper_with_options_gets_the_plain_denial(
    ask, plain_reason, verdict, refusal_reason, form
):
    expected = plain_reason(FORCE_PUSH)

    result = ask(form % FORCE_PUSH)

    assert (verdict(result), refusal_reason(result)) == (REFUSED, expected), result.stdout + result.stderr


@_cases(NESTED_SHELLS)
def test_a_force_push_in_a_nested_shell_gets_the_plain_denial(ask, plain_reason, verdict, refusal_reason, form):
    expected = plain_reason(FORCE_PUSH)

    result = ask(form % FORCE_PUSH)

    assert (verdict(result), refusal_reason(result)) == (REFUSED, expected), result.stdout + result.stderr


@_cases(COMBINATIONS)
def test_a_force_push_behind_combined_forms_gets_the_plain_denial(ask, plain_reason, verdict, refusal_reason, form):
    expected = plain_reason(FORCE_PUSH)

    result = ask(form % FORCE_PUSH)

    assert (verdict(result), refusal_reason(result)) == (REFUSED, expected), result.stdout + result.stderr


@pytest.mark.parametrize(
    "form",
    ["if true; then %s; fi", "sudo -u root %s", "bash -c '%s'"],
    ids=["keyword", "wrapper", "nested_shell"],
)
def test_a_commit_that_skips_the_hooks_gets_the_plain_denial_when_wrapped(
    ask, plain_reason, verdict, refusal_reason, form
):
    expected = plain_reason(SKIPPING_COMMIT)

    result = ask(form % SKIPPING_COMMIT)

    assert (verdict(result), refusal_reason(result)) == (REFUSED, expected), result.stdout + result.stderr


# Criterion 4, second half of the ticket's Demo: an allowed git command goes through.


@_cases(KEYWORDS)
def test_git_status_behind_a_keyword_goes_through(ask, verdict, form):
    result = ask(form % "git status")

    assert verdict(result) == ALLOWED, result.stdout + result.stderr


@_cases(WRAPPERS)
def test_git_status_behind_a_wrapper_goes_through(ask, verdict, form):
    result = ask(form % "git status")

    assert verdict(result) == ALLOWED, result.stdout + result.stderr


@pytest.mark.parametrize(
    "command",
    [
        "bash -c 'git status'",
        "sh -c 'git status'",
        "if true; then sudo timeout 60 git status; fi",
        "sudo -u root bash -c 'git status'",
    ],
    ids=["bash", "sh", "keyword_and_wrappers", "wrapper_and_shell"],
)
def test_git_status_in_a_nested_shell_or_a_combination_goes_through(ask, verdict, command):
    result = ask(command)

    assert verdict(result) == ALLOWED, result.stdout + result.stderr


@pytest.mark.parametrize(
    "command",
    [
        "if git tag v1.2.3; then git push origin v1.2.3; fi",
        "timeout 60 git tag v1.2.3 && timeout 60 git push origin v1.2.3",
        "bash -c 'git tag v1.2.3 && git push origin v1.2.3'",
    ],
    ids=["keyword", "wrapper", "nested_shell"],
)
def test_a_push_of_a_tag_the_command_created_goes_through_when_wrapped(ask, verdict, command):
    result = ask(command)

    assert verdict(result) == ALLOWED, result.stdout + result.stderr


# Criterion 5: text that only mentions a force push.


@pytest.mark.parametrize(
    "command",
    [
        "echo then git push --force origin main",
        "echo sudo git push --force origin main",
        "echo bash -c 'git push --force origin main'",
        'git commit -m "fix(ship): then git push --force origin main"',
        "git commit -m \"fix(ship): read bash -c 'git push --force origin main'\"",
        'grep -rn "sudo git push --force origin main" docs',
        "git status # then git push --force origin main",
        "cat <<'EOF'\nif true; then git push --force origin main; fi\nEOF",
        "bash -c 'echo then git push --force origin main'",
        "bash notes.sh -c 'git push --force origin main'",
        "command -v git push --force origin main",
    ],
    ids=[
        "echoed_keyword",
        "echoed_wrapper",
        "echoed_shell",
        "commit_message_with_a_keyword",
        "commit_message_with_a_shell",
        "search_pattern",
        "comment",
        "heredoc",
        "echoed_in_a_nested_shell",
        "argument_of_a_script",
        "looked_up_by_command",
    ],
)
def test_a_command_that_only_mentions_a_force_push_goes_through(ask, verdict, command):
    result = ask(command)

    assert verdict(result) == ALLOWED, result.stdout + result.stderr


# What the guard cannot read is left alone.


@pytest.mark.parametrize(
    "command",
    ['bash -c "$SCRIPT"', 'sudo "$TOOL" push --force origin main'],
    ids=["shell_string_in_a_variable", "program_in_a_variable"],
)
def test_a_command_the_guard_cannot_read_goes_through(ask, verdict, command):
    result = ask(command)

    assert verdict(result) == ALLOWED, result.stdout + result.stderr


@pytest.mark.parametrize(
    "command",
    ["then", "sudo", "sudo -u", "timeout 60", "env GIT_TRACE=0", "true | xargs", "bash", "bash -c", "bash -c ''"],
    ids=[
        "keyword",
        "wrapper",
        "option_without_its_value",
        "timeout_duration_only",
        "env_assignment_only",
        "xargs",
        "shell",
        "shell_without_its_string",
        "empty_shell_string",
    ],
)
def test_a_form_with_no_command_goes_through(ask, verdict, command):
    result = ask(command)

    assert (verdict(result), result.stderr) == (ALLOWED, "")
