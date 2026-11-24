"""The implementer writes only inside its worktree, plus its own ledger and its worker sidecar.

Spec epf3-root, Behaviour 8: a guard on the file-writing tools (Edit, Write, NotebookEdit) allows
exactly two files outside the worktree, the ledger and that ticket's worker sidecar, at the
absolute paths handed over in the main checkout (Behaviour 7). Given an implementer in a worktree
handed ledger L, when it writes L or the ticket's worker sidecar file, the write succeeds; when it
writes any other path outside its worktree with a file-writing tool, the guard blocks it and names
the path. Data flow "Ledger written from a worktree". Ticket ER-01, criterion 7.

The seam is skills/implement-tests/hooks/guard-implementer-tests.py, a PreToolUse hook, run with
the hook JSON on stdin. The worktree is <main>/.worktrees/fix-100-x on branch fix/100-x, so the
ticket is 100; the ledger is <main>/.implement/100.md and the worker sidecar <main>/.implement/
100.workers (worker.md). The guard's docstring (bundle): from the main checkout, which is where an
Agent subagent without isolation starts, its worktrees are every worktree under the worktree root
and its ledgers those of the tickets they hold; from inside a linked worktree, that one alone.
"""

import pytest

ALLOWED = (0, "allow")
REFUSED = (0, "deny")


@pytest.mark.parametrize("tool_name", ["Write", "Edit"])
def test_implementer_in_its_worktree_writes_its_ledger(implementer_call, verdict, implementer_tree, tool_name):
    tree = implementer_tree

    result = implementer_call(tool_name, tree.ledger, tree.worktree, tree.main)

    assert verdict(result) == ALLOWED


def test_implementer_in_its_worktree_writes_its_worker_sidecar(implementer_call, verdict, implementer_tree):
    tree = implementer_tree

    result = implementer_call("Write", tree.sidecar, tree.worktree, tree.main)

    assert verdict(result) == ALLOWED


INSIDE = {
    "Write": lambda tree: tree.worktree / "src" / "app.py",
    "NotebookEdit": lambda tree: tree.worktree / "notebooks" / "analysis.ipynb",
}


@pytest.mark.parametrize("tool_name", sorted(INSIDE), ids=sorted(INSIDE))
def test_implementer_in_its_worktree_writes_inside_its_worktree(implementer_call, verdict, implementer_tree, tool_name):
    tree = implementer_tree

    result = implementer_call(tool_name, INSIDE[tool_name](tree), tree.worktree, tree.main)

    assert verdict(result) == ALLOWED


# id -> (tool, target) for a write outside the worktree that is neither L nor the sidecar.
OUTSIDE = {
    "main-checkout-source": ("Write", lambda tree: tree.main / "src" / "app.py"),
    "other-ticket-ledger": ("Write", lambda tree: tree.other_ledger),
    "other-ticket-sidecar": ("Write", lambda tree: tree.main / ".implement" / "101.workers"),
    "test-author-ledger": ("Write", lambda tree: tree.main / ".implement-tests" / "100.md"),
    "outside-every-checkout": ("Write", lambda tree: tree.elsewhere / "notes.txt"),
    "another-worktree": ("Edit", lambda tree: tree.other_worktree / "src" / "app.py"),
    "dotdot-out-of-the-worktree": ("Write", lambda tree: f"{tree.worktree}/../escape.txt"),
    "notebook-in-main-checkout": ("NotebookEdit", lambda tree: tree.main / "analysis.ipynb"),
}


@pytest.mark.parametrize("case", sorted(OUTSIDE), ids=sorted(OUTSIDE))
def test_implementer_write_outside_its_worktree_is_denied(implementer_call, verdict, implementer_tree, case):
    tree = implementer_tree
    tool_name, target = OUTSIDE[case]

    result = implementer_call(tool_name, target(tree), tree.worktree, tree.main)

    assert verdict(result) == REFUSED


@pytest.mark.parametrize(
    "case",
    ["main-checkout-source", "other-ticket-ledger", "outside-every-checkout"],
)
def test_implementer_write_outside_its_worktree_names_the_path(implementer_call, refusal_reason, implementer_tree, case):
    tree = implementer_tree
    tool_name, target = OUTSIDE[case]
    path = str(target(tree))

    result = implementer_call(tool_name, path, tree.worktree, tree.main)

    assert path in refusal_reason(result)


def test_implementer_from_the_main_checkout_writes_inside_a_worktree(implementer_call, verdict, implementer_tree):
    tree = implementer_tree

    result = implementer_call("Write", tree.worktree / "src" / "app.py", tree.main, tree.main)

    assert verdict(result) == ALLOWED


def test_implementer_from_the_main_checkout_writes_the_ledger_of_a_held_ticket(
    implementer_call, verdict, implementer_tree
):
    tree = implementer_tree

    result = implementer_call("Write", tree.ledger, tree.main, tree.main)

    assert verdict(result) == ALLOWED


FROM_MAIN_OUTSIDE = {
    "main-checkout-source": lambda tree: tree.main / "src" / "app.py",
    "unheld-ticket-ledger": lambda tree: tree.main / ".implement" / "102.md",
}


@pytest.mark.parametrize("case", sorted(FROM_MAIN_OUTSIDE), ids=sorted(FROM_MAIN_OUTSIDE))
def test_implementer_from_the_main_checkout_write_outside_the_worktrees_is_denied(
    implementer_call, verdict, implementer_tree, case
):
    tree = implementer_tree

    result = implementer_call("Write", FROM_MAIN_OUTSIDE[case](tree), tree.main, tree.main)

    assert verdict(result) == REFUSED


@pytest.fixture
def spaced_tree(make_main, add_worktree):
    """A main checkout whose folder name holds spaces and an accented letter, with worktree
    fix-100-x and ledger 100."""
    main = make_main("main checkout café")
    worktree = add_worktree(main, "fix-100-x", "fix/100-x")
    ledger = main / ".implement" / "100.md"
    ledger.parent.mkdir()
    ledger.write_text("# implement #100\n", encoding="utf-8")
    return main, worktree, ledger


def test_implementer_in_a_checkout_with_spaces_writes_its_ledger(implementer_call, verdict, spaced_tree):
    main, worktree, ledger = spaced_tree

    result = implementer_call("Write", ledger, worktree, main)

    assert verdict(result) == ALLOWED


def test_implementer_in_a_checkout_with_spaces_write_to_the_main_checkout_is_denied(
    implementer_call, verdict, spaced_tree
):
    main, worktree, _ = spaced_tree

    result = implementer_call("Write", main / "src" / "app.py", worktree, main)

    assert verdict(result) == REFUSED
