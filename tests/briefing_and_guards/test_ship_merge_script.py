"""ship performs a ticket's merge and its push through one script.

Spec upstream-adoption, Behaviour 7; ticket UA-01, criterion 8. The script's contract (ledger,
Bundle, skills/ship/merge.py): `python3 merge.py <n> <branch> <target>` merges the branch with
--no-ff and the message of <n>.merge.md in a detached worktree at origin/<target>, records that
worktree in the ticket's ship ledger and pushes the target. It pushes main or development only, the
default branch only in a main-only repo, never forced and never past a hook. Exit 0: merged and
pushed, the merge SHA printed. Exit 3: the target moved. Exit 1: anything else, nothing pushed.

Each test runs the script in a temporary main checkout with a bare origin on disk. The ticket is 7,
its branch feat/7-widget is local only, and development is one commit ahead of main.
"""

import importlib.util
import re
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

REPO = Path(__file__).resolve().parents[2]
MERGE = REPO / "skills" / "ship" / "merge.py"

BRANCH = "feat/7-widget"
MESSAGE = "Merge feat/7-widget: add the widget\n\nAdds the widget file.\n\nCloses: #7"

SEPARATE_MERGE = re.compile(r"\bgit\b[^|;&]*\smerge\s")
SEPARATE_PUSH = re.compile(r"\bgit\b[^|;&]*\spush\s.*HEAD:")

_spec = importlib.util.spec_from_file_location(
    "briefing_and_guards_ship_reader", REPO / "tests" / "cleanup_policy" / "conftest.py"
)
ship_reader = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ship_reader)


def _commit_file(git, root, name, text, message):
    (root / name).write_text(text, encoding="utf-8")
    git(root, "add", name)
    git(root, "commit", "-q", "-m", message)


@pytest.fixture
def make_ship_repo(tmp_path, main_checkout, paths_module, git):
    """The repository ship merges ticket 7 in, its origin at `origin_path` under the test's folder."""

    def make(origin_path="origin.git"):
        root = main_checkout
        origin = tmp_path / origin_path
        origin.mkdir(parents=True)
        git(origin, "init", "-q", "--bare", "-b", "main")
        git(root, "remote", "add", "origin", str(origin))
        git(root, "checkout", "-q", "-b", BRANCH)
        _commit_file(git, root, "widget.txt", "widget\n", "add the widget")
        git(root, "checkout", "-q", "-b", "development", "main")
        _commit_file(git, root, "other.txt", "other\n", "other work")
        git(root, "checkout", "-q", "main")
        git(root, "branch", "release", "main")
        git(root, "push", "-q", "origin", "main", "development", "release")
        ship = Path(paths_module.get_work_dir(str(root), "ship"))
        ship.mkdir(parents=True)
        ledger = ship / "7.md"
        ledger.write_text(f"# ship #7\n\nStatus: ready\nTicket: #7\nBranch: {BRANCH}\n", encoding="utf-8")
        (ship / "7.merge.md").write_text(MESSAGE + "\n", encoding="utf-8")
        return SimpleNamespace(root=root, origin=origin, ledger=ledger)

    return make


@pytest.fixture
def merge():
    """Run the merge script for ticket 7 from the main checkout; returns the finished process."""

    def run(repo, target):
        return subprocess.run(
            [sys.executable, str(MERGE), "7", BRANCH, target],
            cwd=str(repo.root),
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            check=False,
            timeout=120,
        )

    return run


def _write_hook(root, name, script):
    hook = root / ".git" / "hooks" / name
    hook.parent.mkdir(parents=True, exist_ok=True)
    hook.write_text(script, encoding="utf-8")
    hook.chmod(0o755)


def _shown(result):
    return f"exit {result.returncode}\n{result.stdout}\n{result.stderr}"


def test_merge_script_pushes_a_merge_commit_of_the_branch_to_the_target(make_ship_repo, merge, git):
    repo = make_ship_repo()
    parents = [git(repo.origin, "rev-parse", "development"), git(repo.root, "rev-parse", BRANCH)]

    result = merge(repo, "development")

    assert git(repo.origin, "log", "-1", "--format=%P", "development").split() == parents, _shown(result)


def test_merge_commit_carries_the_message_ship_wrote(make_ship_repo, merge, git):
    repo = make_ship_repo()

    result = merge(repo, "development")

    assert git(repo.origin, "log", "-1", "--format=%B", "development") == MESSAGE, _shown(result)


def test_merge_script_exits_0_and_prints_the_merge_commit(make_ship_repo, merge, git):
    repo = make_ship_repo()

    result = merge(repo, "development")

    pushed = git(repo.origin, "rev-parse", "development")
    assert (result.returncode, pushed[:7] in result.stdout) == (0, True), _shown(result)


def test_merge_script_leaves_the_main_checkout_as_it_was(make_ship_repo, merge, git):
    repo = make_ship_repo()
    commit = git(repo.root, "rev-parse", "main")

    result = merge(repo, "development")

    state = (
        git(repo.root, "symbolic-ref", "--short", "HEAD"),
        git(repo.root, "rev-parse", "HEAD"),
        git(repo.root, "status", "--porcelain", "--untracked-files=no"),
    )
    assert (result.returncode, state) == (0, ("main", commit, "")), _shown(result)


def test_merge_script_records_its_worktree_in_the_ship_ledger(make_ship_repo, merge, git):
    repo = make_ship_repo()

    result = merge(repo, "development")

    recorded = re.findall(r"^Worktree: merge (.+)$", repo.ledger.read_text(encoding="utf-8"), re.MULTILINE)
    listed = git(repo.root, "worktree", "list", "--porcelain").splitlines()
    assert [f"worktree {path}" in listed for path in recorded] == [True], _shown(result)


def test_merge_script_pushes_main_in_a_main_only_repo(make_ship_repo, merge, git):
    repo = make_ship_repo("github.com/EpichilFire3/epf3-skills.git")
    parents = [git(repo.origin, "rev-parse", "main"), git(repo.root, "rev-parse", BRANCH)]

    result = merge(repo, "main")

    assert git(repo.origin, "log", "-1", "--format=%P", "main").split() == parents, _shown(result)


def test_conflicting_merge_exits_1_with_nothing_pushed(make_ship_repo, merge, git):
    repo = make_ship_repo()
    git(repo.root, "checkout", "-q", "development")
    _commit_file(git, repo.root, "widget.txt", "another widget\n", "a widget of its own")
    git(repo.root, "push", "-q", "origin", "development")
    git(repo.root, "checkout", "-q", "main")
    before = git(repo.origin, "rev-parse", "development")

    result = merge(repo, "development")

    assert (result.returncode, git(repo.origin, "rev-parse", "development")) == (1, before), _shown(result)


def test_push_onto_a_target_that_moved_exits_3_and_keeps_the_other_commit(make_ship_repo, merge, git, tmp_path):
    repo = make_ship_repo()
    other = tmp_path / "other-clone"
    git(tmp_path, "clone", "-q", "-b", "development", str(repo.origin), str(other))
    _commit_file(git, other, "late.txt", "late\n", "landed during the merge")
    landed = git(other, "rev-parse", "HEAD")
    # The other commit lands between the script's merge and its push: git runs commit-msg in between.
    _write_hook(
        repo.root,
        "commit-msg",
        "#!/bin/sh\n"
        "unset GIT_DIR GIT_WORK_TREE GIT_INDEX_FILE GIT_COMMON_DIR GIT_PREFIX\n"
        f'exec git -C "{other}" push -q origin HEAD:refs/heads/development\n',
    )

    result = merge(repo, "development")

    assert (result.returncode, git(repo.origin, "rev-parse", "development")) == (3, landed), _shown(result)


@pytest.mark.parametrize("target", ["main", "release"], ids=["default_branch", "another_branch"])
def test_merge_script_refuses_a_target_ship_may_not_push(make_ship_repo, merge, git, target):
    repo = make_ship_repo()
    before = git(repo.origin, "rev-parse", target)

    result = merge(repo, target)

    assert (result.returncode, git(repo.origin, "rev-parse", target)) == (1, before), _shown(result)


def test_push_a_hook_refuses_exits_1_with_nothing_pushed(make_ship_repo, merge, git):
    repo = make_ship_repo()
    before = git(repo.origin, "rev-parse", "development")
    _write_hook(repo.root, "pre-push", "#!/bin/sh\necho refused under test >&2\nexit 1\n")

    result = merge(repo, "development")

    assert (result.returncode, git(repo.origin, "rev-parse", "development")) == (1, before), _shown(result)


def test_ship_merges_through_the_script_alone():
    step = ship_reader.ship_step_raw(12)

    separate = [
        line
        for line in ship_reader.fenced_lines(step)
        if SEPARATE_MERGE.search(line) or SEPARATE_PUSH.search(line)
    ]
    assert ("merge.py" in step, separate) == (True, [])
