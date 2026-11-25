"""The one shared definition of the working folders, the worktree root and the main checkout.

Spec epf3-root, Behaviour 2 (the worktree root stays `.worktrees/` at the top of the main
checkout), 5 (one shared definition; "is this path epf3 working material" is a prefix test, not a
list of folder names), 7 (an agent in a worktree finds the main checkout through git's common
directory, and the working folders are the main checkout's) and 19 (worktrees found by what they
hold, from git's worktree list; a detached head has no branch). Ticket ER-01, criteria 2 and 9.

The seam is skills/setup-skills/hooks/paths.py, loaded by path the way the hooks load it, called
on a real temporary main checkout and its linked worktrees under <main>/.worktrees/. Since the
move (ER-04) the folders sit under the working root: <main>/.epf3/implement, implement-tests,
dispatch, diagnose.
"""

from pathlib import Path

import pytest

# skill name -> its working folder below the main checkout: under the working root .epf3/, named
# without a leading dot (spec Behaviour 1).
WORK_DIRS = {
    "implement": ".epf3/implement",
    "implement-tests": ".epf3/implement-tests",
    "dispatch": ".epf3/dispatch",
    "diagnose": ".epf3/diagnose",
}

NAMED_BRANCH_FORMS = {"fix/200-b", "refs/heads/fix/200-b"}


def _listed(result):
    return {Path(path): branch for path, branch in result}


def test_worktree_root_is_dot_worktrees_at_the_top_of_the_main_checkout(paths_module):
    assert paths_module.WORKTREE_ROOT == ".worktrees"


@pytest.mark.parametrize("place", ["worktree-top", "worktree-subfolder", "main-checkout"])
def test_find_main_checkout_from_inside_the_repo_is_the_main_checkout(
    paths_module, main_checkout, add_worktree, place
):
    worktree = add_worktree(main_checkout, "fix-100-x", "fix/100-x")
    starts = {
        "worktree-top": worktree,
        "worktree-subfolder": worktree / "src",
        "main-checkout": main_checkout,
    }

    found = paths_module.find_main_checkout(str(starts[place]))

    assert Path(found) == main_checkout


def test_find_main_checkout_outside_any_repo_is_the_start_folder(paths_module, tmp_path):
    outside = tmp_path / "outside-any-repo"
    outside.mkdir()

    found = paths_module.find_main_checkout(str(outside))

    assert Path(found) == outside


@pytest.mark.parametrize("name", sorted(WORK_DIRS), ids=sorted(WORK_DIRS))
def test_get_work_dir_from_a_linked_worktree_is_in_the_main_checkout(
    paths_module, main_checkout, add_worktree, name
):
    worktree = add_worktree(main_checkout, "fix-100-x", "fix/100-x")

    found = paths_module.get_work_dir(str(worktree), name)

    assert Path(found) == main_checkout / WORK_DIRS[name]


def test_list_worktrees_lists_the_linked_worktrees_and_leaves_the_main_checkout_out(
    paths_module, main_checkout, add_worktree
):
    on_branch = add_worktree(main_checkout, "fix-100-x", "fix/100-x")
    detached = add_worktree(main_checkout, "diagnose-7")

    found = paths_module.list_worktrees(str(main_checkout))

    assert set(_listed(found)) == {on_branch, detached}


def test_list_worktrees_gives_a_detached_head_an_empty_branch(paths_module, main_checkout, add_worktree):
    detached = add_worktree(main_checkout, "merge-12")

    found = paths_module.list_worktrees(str(main_checkout))

    assert _listed(found)[detached] == ""


def test_list_worktrees_shows_the_branch_made_inside_a_detached_worktree(
    paths_module, main_checkout, add_worktree, git
):
    diagnosis = add_worktree(main_checkout, "diagnose-7")
    git(diagnosis, "switch", "-q", "-c", "fix/200-b")

    found = paths_module.list_worktrees(str(main_checkout))

    assert _listed(found)[diagnosis] in NAMED_BRANCH_FORMS


def test_list_worktrees_outside_any_repo_is_none(paths_module, tmp_path):
    outside = tmp_path / "outside-any-repo"
    outside.mkdir()

    found = paths_module.list_worktrees(str(outside))

    assert found is None


WORK_FOLDER_CASES = [
    ("dispatch-folder", ".epf3/dispatch", True),
    ("dispatch-file", ".epf3/dispatch/claims.json", True),
    ("implement-ledger", ".epf3/implement/100.md", True),
    ("implement-tests-ledger", ".epf3/implement-tests/177.md", True),
    ("diagnose-ledger", ".epf3/diagnose/d-7.md", True),
    ("folder-name-below-the-top", "src/.epf3/implement/100.md", False),
    ("longer-name-with-the-same-start", ".epf3-old/notes.md", False),
    ("source-file", "src/app.py", False),
    ("test-file", "tests/test_app.py", False),
]


@pytest.mark.parametrize(
    ("rel", "expected"),
    [(rel, expected) for _, rel, expected in WORK_FOLDER_CASES],
    ids=[case_id for case_id, _, _ in WORK_FOLDER_CASES],
)
def test_is_work_folder_is_a_prefix_test_on_working_folders(paths_module, rel, expected):
    assert paths_module.is_work_folder(rel) is expected
