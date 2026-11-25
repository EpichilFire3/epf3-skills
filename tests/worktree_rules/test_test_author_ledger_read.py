"""The test-author's guard allows its ledger by the ledger's path, not by a folder name.

Spec epf3-root, Behaviour 5: every check that recognises a working folder by its folder name as
one path component (the test-author guard's allowance for its own ledger) recognises it by its
path under the working root instead; the read of the ledger stays allowed. Behaviour 7: ledgers
live in the main checkout, never inside a worktree. Ticket ER-01, criterion 3.

The seam is skills/implement-tests/hooks/guard-test-author.py, a PreToolUse hook, run with the
hook JSON on stdin. The ledger folder is the implement-tests working folder of the main checkout,
under the working root, <main>/.epf3/implement-tests/ (paths.py). A deny prints permissionDecision "deny"; an allow prints nothing.
"""

from pathlib import Path

import pytest

ALLOWED = (0, "allow")
REFUSED = (0, "deny")


@pytest.fixture
def author_tree(main_checkout, add_worktree, make_main, paths_module):
    """The main checkout with its ledger 177 written in the implement-tests working folder (under
    the working root, from paths.py), a linked worktree, and a second repository."""
    ledger_dir = Path(paths_module.get_work_dir(str(main_checkout), "implement-tests"))
    ledger_dir.mkdir(parents=True)
    ledger = ledger_dir / "177.md"
    ledger.write_text("# implement-tests #177\n\nStatus: dispatched\n", encoding="utf-8")
    worktree = add_worktree(main_checkout, "feat-177-x", "feat/177-x")
    other_repo = make_main("other-checkout")
    return main_checkout, ledger, worktree, other_repo


@pytest.mark.parametrize("tool_name", ["Read", "Write", "Edit"])
def test_test_author_reaches_its_ledger_in_the_main_checkout(author_guard_call, verdict, author_tree, tool_name):
    main, ledger, _, _ = author_tree

    result = author_guard_call(tool_name, ledger, main, main)

    assert verdict(result) == ALLOWED


def test_test_author_reads_its_ledger_from_a_linked_worktree(author_guard_call, verdict, author_tree):
    main, ledger, worktree, _ = author_tree

    result = author_guard_call("Read", ledger, worktree, main)

    assert verdict(result) == ALLOWED


# A file at the ledger folder's path below some other root (`folder` is that path relative to the
# main checkout, under the working root), which is not the main checkout's working folder.
DECOYS = {
    "nested-in-main": lambda main, worktree, other, folder: (main / "docs" / folder / "177.md", main),
    "inside-worktree": lambda main, worktree, other, folder: (worktree / folder / "177.md", worktree),
    "other-repo": lambda main, worktree, other, folder: (other / folder / "177.md", main),
}


@pytest.mark.parametrize("decoy", sorted(DECOYS), ids=sorted(DECOYS))
def test_test_author_read_of_a_folder_named_like_its_ledger_folder_elsewhere_is_denied(
    author_guard_call, verdict, author_tree, decoy
):
    main, ledger, worktree, other_repo = author_tree
    target, cwd = DECOYS[decoy](main, worktree, other_repo, ledger.parent.relative_to(main))
    target.parent.mkdir(parents=True)
    target.write_text("# not the ledger\n", encoding="utf-8")

    result = author_guard_call("Read", target, cwd, main)

    assert verdict(result) == REFUSED
