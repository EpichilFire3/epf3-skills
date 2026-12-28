"""The vibe setup's two hard stops share a project with the git hooks it already had.

Spec upstream-adoption, Behaviour 32; ticket UA-05, criteria 2, 3 and 7, and ruling (2) of the
ledger's round 2: the repo's own core.hooksPath points at an epf3 folder that runs the two stops and
then every hook the project had, from .git/hooks or from the folder core.hooksPath named before, with
arguments, stdin and exit codes passed on. The earlier value comes back on --remove (and on moving
up: test_vibe_and_the_full_setup.py). When another tool resets core.hooksPath, a new session and a
second /setup-skills vibe say the stops are off and how to turn them on.

The project's hooks here write down what git handed them: one line with the hook's name and its
arguments, a path cut to its last part, then what came on stdin.
"""

import re

import pytest

RECORDER = """#!/bin/sh
{{
  printf '%s' '{name}'
  for word in "$@"; do printf ' %s' "${{word##*/}}"; done
  printf '\\n'
  cat
}} >> '{log}'
exit {code}
"""

# What another tool can do to core.hooksPath: `husky install` sets .husky/_.
RESETS = {
    "another_folder": ("config", "core.hooksPath", ".husky/_"),
    "unset": ("config", "--unset", "core.hooksPath"),
}

STOPS_OFF = re.compile(r"\bhard stops\b.*\boff\b", re.IGNORECASE)


@pytest.fixture(params=["git_hooks", "hooks_path"])
def hooks_folder(request, machine, plain_repo):
    """The folder a project with no epf3 setup keeps its hooks in: git's own, or one it names."""
    if request.param == "git_hooks":
        folder = plain_repo / ".git" / "hooks"
    else:
        folder = plain_repo / ".githooks"
        machine.git(plain_repo, "config", "core.hooksPath", ".githooks")
    folder.mkdir(exist_ok=True)
    return folder


@pytest.fixture
def own_hook(machine, hooks_folder):
    """Give the project a hook of its own that records its call and exits with `code`."""

    def write(name, code=0):
        path = hooks_folder / name
        path.write_text(RECORDER.format(name=name, log=machine.tmp / "own-hooks.log", code=code), encoding="utf-8")
        path.chmod(0o755)

    return write


@pytest.fixture
def recorded(machine):
    """The lines the project's hooks wrote down, in order."""

    def read():
        log = machine.tmp / "own-hooks.log"
        return log.read_text(encoding="utf-8").splitlines() if log.exists() else []

    return read


# The project's own hooks still run.


def test_the_projects_commit_hooks_run_with_their_arguments(machine, plain_repo, own_hook, recorded, described):
    for name in ("pre-commit", "prepare-commit-msg", "commit-msg", "post-commit"):
        own_hook(name)
    machine.setup(plain_repo, "--vibe")
    machine.stage(plain_repo, "app.py", "VALUE = 1\n")

    result = machine.shell(plain_repo, "git commit -m wip")

    assert recorded() == [
        "pre-commit",
        "prepare-commit-msg COMMIT_EDITMSG message",
        "commit-msg COMMIT_EDITMSG",
        "post-commit",
    ], described(result)


def test_the_projects_push_hook_gets_its_arguments_and_stdin(machine, plain_repo, own_hook, recorded, described):
    own_hook("pre-push")
    machine.setup(plain_repo, "--vibe")
    old = machine.head(plain_repo)
    machine.commit_without_hooks(plain_repo, "app.py", "VALUE = 1\n")
    new = machine.head(plain_repo)

    result = machine.shell(plain_repo, "git push origin main")

    assert recorded() == [
        "pre-push origin origin.git",
        f"refs/heads/main {new} refs/heads/main {old}",
    ], described(result)


def test_a_project_hook_the_stops_do_not_use_runs(machine, plain_repo, own_hook, recorded, described):
    own_hook("post-checkout")
    machine.setup(plain_repo, "--vibe")
    tip = machine.head(plain_repo)

    result = machine.shell(plain_repo, "git switch feature")

    assert recorded() == [f"post-checkout {tip} {tip} 1"], described(result)


@pytest.mark.parametrize("name", ["pre-commit", "commit-msg"])
def test_a_commit_the_projects_own_hook_refuses_is_not_made(machine, plain_repo, own_hook, described, name):
    own_hook(name, code=1)
    machine.setup(plain_repo, "--vibe")
    before = machine.head(plain_repo)
    machine.stage(plain_repo, "app.py", "VALUE = 1\n")

    result = machine.shell(plain_repo, "git commit -m wip")

    assert (result.returncode != 0, machine.head(plain_repo)) == (True, before), described(result)


def test_a_push_the_projects_own_hook_refuses_is_not_made(machine, plain_repo, own_hook, described):
    own_hook("pre-push", code=1)
    machine.setup(plain_repo, "--vibe")
    before = machine.git(plain_repo, "ls-remote", "origin", "refs/heads/main")
    machine.commit_without_hooks(plain_repo, "app.py", "VALUE = 1\n")

    result = machine.shell(plain_repo, "git push origin main")

    after = machine.git(plain_repo, "ls-remote", "origin", "refs/heads/main")
    assert (result.returncode != 0, after) == (True, before), described(result)


def test_vibe_setup_does_not_edit_the_projects_hooks(machine, plain_repo, hooks_folder, own_hook, described):
    for name in ("pre-commit", "pre-push"):
        own_hook(name)
    before = {path.name: path.read_bytes() for path in hooks_folder.iterdir()}

    result = machine.setup(plain_repo, "--vibe")

    assert {path.name: path.read_bytes() for path in hooks_folder.iterdir()} == before, described(result)


# The two stops hold there too.


def test_a_secret_is_refused_in_a_project_with_its_own_commit_hook(
    machine, plain_repo, own_hook, fake_secret, described, refusal_names
):
    own_hook("pre-commit")
    machine.setup(plain_repo, "--vibe")
    before = machine.head(plain_repo)
    machine.stage(plain_repo, "k.py", fake_secret)

    result = machine.shell(plain_repo, "git commit -m wip")

    assert (result.returncode != 0, refusal_names(result, "k.py"), machine.head(plain_repo)) == (True, True, before), (
        described(result)
    )


def test_a_force_push_over_main_is_refused_in_a_project_with_its_own_push_hook(
    machine, plain_repo, own_hook, described, refusal_names
):
    own_hook("pre-push")
    machine.setup(plain_repo, "--vibe")
    before = machine.git(plain_repo, "ls-remote", "origin", "refs/heads/main")
    machine.rewrite_tip(plain_repo)

    result = machine.shell(plain_repo, "git push --force origin main")

    after = machine.git(plain_repo, "ls-remote", "origin", "refs/heads/main")
    assert (result.returncode != 0, refusal_names(result, "main"), after) == (True, True, before), described(result)


# Removing the setup puts core.hooksPath back, after a second run of the setup too.


@pytest.mark.parametrize("runs", [1, 2], ids=["set_up_once", "set_up_twice"])
@pytest.mark.parametrize("earlier", [".githooks", ""], ids=["own_folder", "unset"])
def test_removing_the_vibe_setup_puts_the_earlier_hooks_path_back(machine, plain_repo, described, earlier, runs):
    if earlier:
        machine.git(plain_repo, "config", "core.hooksPath", earlier)
    for _ in range(runs):
        machine.setup(plain_repo, "--vibe")
    while_set_up = machine.hooks_path(plain_repo)

    result = machine.setup(plain_repo, "--remove")

    assert (while_set_up == earlier, machine.hooks_path(plain_repo)) == (False, earlier), described(result)


# Another tool resets core.hooksPath.


@pytest.mark.parametrize("reset", sorted(RESETS))
def test_a_new_session_says_the_stops_are_off_and_how_to_turn_them_on(machine, vibe_repo, reset):
    machine.git(vibe_repo, *RESETS[reset])

    texts = machine.startup_texts(vibe_repo, "startup")

    telling = [text for text in texts if STOPS_OFF.search(text) and "/setup-skills vibe" in text]
    assert len(telling) > 0, [text[:300] for text in texts]


def test_a_session_told_the_stops_are_off_still_gets_the_rules_within_the_limit(machine, vibe_repo):
    machine.git(vibe_repo, *RESETS["another_folder"])

    texts = machine.startup_texts(vibe_repo, "startup")

    markers = ("# Core profile", "# Goal profile: frontend visual")
    carried = [marker for marker in markers if any(marker in text for text in texts)]
    too_long = [len(text) for text in texts if len(text) > 10_000]
    assert (carried, too_long) == (["# Core profile", "# Goal profile: frontend visual"], [])


def test_a_new_session_does_not_call_the_stops_off_while_they_are_on(machine, vibe_repo):
    texts = machine.startup_texts(vibe_repo, "startup")

    assert (len(texts), [text[:300] for text in texts if STOPS_OFF.search(text)]) == (2, [])


@pytest.mark.parametrize("reset", sorted(RESETS))
def test_a_second_vibe_setup_says_the_stops_were_off(machine, vibe_repo, described, reset):
    machine.git(vibe_repo, *RESETS[reset])

    result = machine.setup(vibe_repo, "--vibe")

    assert STOPS_OFF.search(result.stdout), described(result)


@pytest.mark.parametrize("reset", sorted(RESETS))
def test_a_second_vibe_setup_turns_the_stops_on_again(machine, vibe_repo, described, refusal_names, reset):
    machine.git(vibe_repo, *RESETS[reset])
    machine.setup(vibe_repo, "--vibe")
    before = machine.git(vibe_repo, "ls-remote", "origin", "refs/heads/main")
    machine.rewrite_tip(vibe_repo)

    result = machine.shell(vibe_repo, "git push --force origin main")

    after = machine.git(vibe_repo, "ls-remote", "origin", "refs/heads/main")
    assert (result.returncode != 0, refusal_names(result, "main"), after) == (True, True, before), described(result)


def test_a_second_vibe_setup_does_not_call_the_stops_off_while_they_are_on(machine, vibe_repo, described):
    result = machine.setup(vibe_repo, "--vibe")

    assert (result.returncode, STOPS_OFF.search(result.stdout)) == (0, None), described(result)
