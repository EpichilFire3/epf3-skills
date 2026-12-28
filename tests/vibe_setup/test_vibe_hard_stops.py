"""In a project with the vibe setup only a staged secret and a force-push over main are stopped.

Spec upstream-adoption, Behaviour 31 and 32, Failure 55 and 65 and the data flow "Commit in vibe
mode"; ticket UA-05, criteria 2 to 5, the Demo and ruling (1) of the ledger's round 2. The seam is git itself, run from a shell as a
person types it or as Claude Code's Bash tool runs it, with the real secret scanner.
"""

from pathlib import Path

import pytest

VIBE = Path(__file__).resolve().parents[2] / "skills" / "vibe" / "vibe.py"

# How the script a git hook runs can crash: while it loads, because it does not compile, or because
# it is gone.
CRASHES = {
    "raises": 'raise RuntimeError("crash under test")\n',
    "syntax_error": "def main(:\n",
    "script_gone": None,
}


@pytest.fixture
def crash_git_hook(machine):
    """Point an installed git hook at a script that crashes, in place of vibe.py."""

    def crash(repo, hook, how):
        script = machine.tmp / "crashing.py"
        if CRASHES[how] is not None:
            script.write_text(CRASHES[how], encoding="utf-8")
        path = repo / ".git" / "epf3-hooks" / hook
        path.write_text(path.read_text(encoding="utf-8").replace(str(VIBE), str(script)), encoding="utf-8")

    return crash


@pytest.fixture
def remote_allows_any_deletion(machine):
    """Let a bare repository delete its default branch too, so that only the stop can refuse it."""

    def allow(origin):
        machine.git(origin, "config", "receive.denyDeleteCurrent", "ignore")

    return allow


@pytest.fixture
def repo_without_main(machine, remote_allows_any_deletion):
    """Build a vibe project with no main, here or on its remote, whose default branch is `default`."""

    def build(default):
        origin = machine.tmp / "default-origin.git"
        origin.mkdir()
        machine.git(origin, "init", "-q", "--bare", "-b", default)
        remote_allows_any_deletion(origin)
        root = machine.make_repo("own-default", str(origin), branch=default)
        machine.git(root, "push", "-q", "origin", default, "feature")
        machine.setup(root, "--vibe")
        return root

    return build


# Criterion 2: nothing is demanded of a commit, and it is recorded as written.


@pytest.mark.parametrize(
    ("branch", "message", "who"),
    [
        ("main", "wip", "terminal"),
        ("main", "wip", "claude"),
        ("Just_Playing", "WIP!! no ticket, no format", "claude"),
    ],
    ids=["on_main_terminal", "on_main_claude", "any_branch_name"],
)
def test_a_commit_in_a_vibe_project_is_recorded_as_written(machine, vibe_repo, described, branch, message, who):
    machine.git(vibe_repo, "switch", "-q", "-C", branch)
    machine.stage(vibe_repo, "app.py", "VALUE = 1\n")

    result = machine.shell(vibe_repo, f"git commit -m '{message}'", who)

    assert (result.returncode, machine.git(vibe_repo, "log", "-1", "--format=%B")) == (0, message), described(result)


# Criterion 3: a commit that holds a secret.


@pytest.mark.parametrize(
    ("name", "who"),
    [("k.py", "terminal"), ("k.py", "claude"), ("my keys/prod key.py", "terminal")],
    ids=["terminal", "claude", "path_with_spaces"],
)
def test_a_commit_holding_a_secret_is_refused_naming_the_file(
    machine, vibe_repo, fake_secret, described, refusal_names, name, who
):
    before = machine.head(vibe_repo)
    machine.stage(vibe_repo, name, fake_secret)

    result = machine.shell(vibe_repo, "git commit -m wip", who)

    assert (result.returncode != 0, refusal_names(result, name), machine.head(vibe_repo)) == (True, True, before), (
        described(result)
    )


def test_a_merge_commit_bringing_a_secret_is_refused_naming_the_file(
    machine, vibe_repo, fake_secret, described, refusal_names
):
    machine.git(vibe_repo, "switch", "-q", "feature")
    machine.commit_without_hooks(vibe_repo, "k.py", fake_secret)
    machine.git(vibe_repo, "switch", "-q", "main")
    before = machine.head(vibe_repo)

    result = machine.shell(vibe_repo, "git merge --no-ff --no-edit feature")

    assert (result.returncode != 0, refusal_names(result, "k.py"), machine.head(vibe_repo)) == (True, True, before), (
        described(result)
    )


def test_a_secret_left_out_of_the_commit_does_not_stop_it(machine, vibe_repo, fake_secret, described):
    (vibe_repo / "README.md").write_text(fake_secret, encoding="utf-8")
    machine.stage(vibe_repo, "app.py", "VALUE = 1\n")

    result = machine.shell(vibe_repo, "git commit -m wip")

    assert (result.returncode, machine.git(vibe_repo, "log", "-1", "--format=%B")) == (0, "wip"), described(result)


# Criterion 3: a force-push over main.


@pytest.mark.parametrize(
    ("push", "who"),
    [
        ("git push --force origin main", "terminal"),
        ("git push --force origin main", "claude"),
        ("git push --force-with-lease origin main", "terminal"),
        ("git push origin +main", "terminal"),
        ("git push --force origin HEAD:main", "terminal"),
    ],
    ids=["terminal", "claude", "with_lease", "plus_refspec", "head_onto_main"],
)
def test_a_force_push_over_main_is_refused(machine, vibe_repo, described, refusal_names, push, who):
    before = machine.git(vibe_repo, "ls-remote", "origin", "refs/heads/main")
    machine.rewrite_tip(vibe_repo)

    result = machine.shell(vibe_repo, push, who)

    after = machine.git(vibe_repo, "ls-remote", "origin", "refs/heads/main")
    assert (result.returncode != 0, refusal_names(result, "main"), after) == (True, True, before), described(result)


def test_a_force_push_over_main_commits_never_fetched_is_refused(machine, vibe_repo, described, refusal_names):
    colleague = machine.tmp / "colleague"
    machine.git(machine.tmp, "clone", "-q", str(machine.tmp / "origin.git"), str(colleague))
    machine.commit_without_hooks(colleague, "theirs.txt", "theirs\n")
    machine.git(colleague, "push", "-q", "origin", "main")
    before = machine.git(vibe_repo, "ls-remote", "origin", "refs/heads/main")
    machine.commit_without_hooks(vibe_repo, "mine.txt", "mine\n")

    result = machine.shell(vibe_repo, "git push --force origin main")

    after = machine.git(vibe_repo, "ls-remote", "origin", "refs/heads/main")
    assert (result.returncode != 0, refusal_names(result, "main"), after) == (True, True, before), described(result)


# Ruling (1), round 2: the protected branch is main, or the default branch of a repo with no main, and
# deleting it is refused too.


@pytest.mark.parametrize("push", ["git push origin --delete main", "git push origin :main"], ids=["delete", "refspec"])
def test_a_push_that_deletes_main_is_refused(
    machine, vibe_repo, described, refusal_names, remote_allows_any_deletion, push
):
    remote_allows_any_deletion(machine.tmp / "origin.git")
    before = machine.git(vibe_repo, "ls-remote", "origin", "refs/heads/main")

    result = machine.shell(vibe_repo, push)

    after = machine.git(vibe_repo, "ls-remote", "origin", "refs/heads/main")
    assert (result.returncode != 0, refusal_names(result, "main"), after) == (True, True, before), described(result)


@pytest.mark.parametrize("push", ["git push --force origin", "git push origin --delete"], ids=["force", "delete"])
@pytest.mark.parametrize("default", ["master", "trunk"])
def test_the_default_branch_of_a_repo_without_main_is_protected(
    machine, repo_without_main, described, refusal_names, default, push
):
    root = repo_without_main(default)
    before = machine.git(root, "ls-remote", "origin", f"refs/heads/{default}")
    machine.rewrite_tip(root)

    result = machine.shell(root, f"{push} {default}")

    after = machine.git(root, "ls-remote", "origin", f"refs/heads/{default}")
    assert (result.returncode != 0, refusal_names(result, default), after) == (True, True, before), described(result)


def test_a_force_push_of_another_branch_goes_through_in_a_repo_without_main(machine, repo_without_main, described):
    root = repo_without_main("trunk")
    machine.git(root, "switch", "-q", "feature")
    machine.rewrite_tip(root)

    result = machine.shell(root, "git push --force origin feature")

    pushed = machine.git(root, "ls-remote", "origin", "refs/heads/feature").split()[0]
    assert (result.returncode, pushed) == (0, machine.head(root)), described(result)


@pytest.mark.parametrize("default", ["master", "develop"])
def test_a_force_push_over_a_default_branch_goes_through_when_main_exists(machine, vibe_repo, described, default):
    origin = machine.tmp / "origin.git"
    machine.git(vibe_repo, "switch", "-q", "-c", default)
    machine.git(vibe_repo, "push", "-q", "origin", default)
    machine.git(origin, "symbolic-ref", "HEAD", f"refs/heads/{default}")
    machine.rewrite_tip(vibe_repo)

    result = machine.shell(vibe_repo, f"git push --force origin {default}")

    pushed = machine.git(origin, "rev-parse", f"refs/heads/{default}")
    assert (result.returncode, pushed) == (0, machine.head(vibe_repo)), described(result)


def test_a_push_that_deletes_another_branch_goes_through(machine, vibe_repo, described):
    result = machine.shell(vibe_repo, "git push origin --delete feature")

    left = machine.git(machine.tmp / "origin.git", "for-each-ref", "--format=%(refname)")
    assert (result.returncode, left) == (0, "refs/heads/main"), described(result)


# Criterion 4: every other push goes through.


@pytest.mark.parametrize("who", ["terminal", "claude"])
def test_a_force_push_of_another_branch_goes_through(machine, vibe_repo, described, who):
    machine.git(vibe_repo, "switch", "-q", "feature")
    machine.rewrite_tip(vibe_repo)

    result = machine.shell(vibe_repo, "git push --force origin feature", who)

    pushed = machine.git(machine.tmp / "origin.git", "rev-parse", "refs/heads/feature")
    assert (result.returncode, pushed) == (0, machine.head(vibe_repo)), described(result)


@pytest.mark.parametrize("who", ["terminal", "claude"])
def test_a_push_of_main_without_force_goes_through(machine, vibe_repo, described, who):
    machine.commit_without_hooks(vibe_repo, "app.py", "VALUE = 1\n")

    result = machine.shell(vibe_repo, "git push origin main", who)

    pushed = machine.git(machine.tmp / "origin.git", "rev-parse", "refs/heads/main")
    assert (result.returncode, pushed) == (0, machine.head(vibe_repo)), described(result)


def test_the_first_push_of_main_to_an_empty_remote_goes_through(machine, vibe_repo, described):
    empty = machine.tmp / "empty.git"
    empty.mkdir()
    machine.git(empty, "init", "-q", "--bare", "-b", "main")

    result = machine.shell(vibe_repo, f"git push '{empty}' main")

    pushed = machine.git(empty, "for-each-ref", "--format=%(refname) %(objectname)")
    assert (result.returncode, pushed) == (0, f"refs/heads/main {machine.head(vibe_repo)}"), described(result)


# Criterion 5: with no working scanner a commit goes through and says so. The commit holds a secret,
# so only a commit that was not scanned can pass.


@pytest.mark.parametrize("scanner", ["missing", "broken_exit_1", "broken_exit_2"])
def test_a_commit_goes_through_unscanned_and_says_so(machine, plain_repo, fake_secret, described, scanner):
    machine.lose_scanner(scanner)
    machine.setup(plain_repo, "--vibe")
    machine.stage(plain_repo, "k.py", fake_secret)

    result = machine.shell(plain_repo, "git commit -m wip")

    recorded = machine.git(plain_repo, "log", "-1", "--format=%B")
    said = "not scanned" in result.stdout + result.stderr
    assert (result.returncode, recorded, said) == (0, "wip", True), described(result)


# Failure 55: a hook that crashes refuses nothing.


@pytest.mark.parametrize("how", sorted(CRASHES), ids=sorted(CRASHES))
def test_a_commit_goes_through_when_the_commit_hook_crashes(
    machine, vibe_repo, fake_secret, described, crash_git_hook, how
):
    crash_git_hook(vibe_repo, "pre-commit", how)
    machine.stage(vibe_repo, "k.py", fake_secret)

    result = machine.shell(vibe_repo, "git commit -m wip")

    assert (result.returncode, machine.git(vibe_repo, "log", "-1", "--format=%B")) == (0, "wip"), described(result)


def test_a_push_goes_through_when_the_push_hook_crashes(machine, vibe_repo, described, crash_git_hook):
    crash_git_hook(vibe_repo, "pre-push", "raises")
    machine.rewrite_tip(vibe_repo)

    result = machine.shell(vibe_repo, "git push --force origin main")

    pushed = machine.git(machine.tmp / "origin.git", "rev-parse", "refs/heads/main")
    assert (result.returncode, pushed) == (0, machine.head(vibe_repo)), described(result)
