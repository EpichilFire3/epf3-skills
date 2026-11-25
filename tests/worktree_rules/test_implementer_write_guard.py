"""The implementer writes only inside its worktree, plus its own ledger and its worker sidecar.

Spec epf3-root, Behaviour 8: a guard on the file-writing tools (Edit, Write, NotebookEdit) allows
exactly two files outside the worktree, the ledger and that ticket's worker sidecar, at the
absolute paths handed over in the main checkout (Behaviour 7). Given an implementer in a worktree
handed ledger L, when it writes L or the ticket's worker sidecar file, the write succeeds; when it
writes any other path outside its worktree with a file-writing tool, the guard blocks it and names
the path. Data flow "Ledger written from a worktree". Ticket ER-01, criterion 7.

The seam is skills/implement-tests/hooks/guard-implementer-tests.py, a PreToolUse hook, run with
the hook JSON on stdin. The worktree is <main>/.worktrees/fix-100-x on branch fix/100-x, so the
ticket is 100; the ledger is 100.md and the worker sidecar 100.workers (worker.md), both in the
implement working folder of the main checkout, under the working root (<main>/.epf3/implement/,
from paths.py; spec Behaviour 1: sidecar files keep their names relative to the folder). The guard's docstring (bundle): from the main checkout, which is where an
Agent subagent without isolation starts, its worktrees are every worktree under the worktree root
and its ledgers those of the tickets they hold; from inside a linked worktree, that one alone.

The journal-less cases above run that cwd fallback. The scope the real pipeline takes is the
dispatch's: journal.py (hook mode) records, under the agent id, the ledger the prompt handed over;
the guard takes the worktree holding the branch that ledger's header names (`Branch:`), and the
ledger and its sidecar (the ledger's stem and `.workers`) are the two files outside it. The
dispatch-scoped cases write that journal line through journal.py itself and run the guard with the
cwd the main checkout.
"""

from pathlib import Path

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
    "other-ticket-sidecar": ("Write", lambda tree: tree.implement_dir / "101.workers"),
    "test-author-ledger": ("Write", lambda tree: tree.author_dir / "100.md"),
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
    "unheld-ticket-ledger": lambda tree: tree.implement_dir / "102.md",
}


@pytest.mark.parametrize("case", sorted(FROM_MAIN_OUTSIDE), ids=sorted(FROM_MAIN_OUTSIDE))
def test_implementer_from_the_main_checkout_write_outside_the_worktrees_is_denied(
    implementer_call, verdict, implementer_tree, case
):
    tree = implementer_tree

    result = implementer_call("Write", FROM_MAIN_OUTSIDE[case](tree), tree.main, tree.main)

    assert verdict(result) == REFUSED


@pytest.fixture
def spaced_tree(make_main, add_worktree, paths_module):
    """A main checkout whose folder name holds spaces and an accented letter, with worktree
    fix-100-x and ledger 100 in its implement working folder (paths.py)."""
    main = make_main("main checkout café")
    worktree = add_worktree(main, "fix-100-x", "fix/100-x")
    ledger = Path(paths_module.get_work_dir(str(main), "implement")) / "100.md"
    ledger.parent.mkdir(parents=True)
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


@pytest.fixture
def dispatched_tree(implementer_tree, hand_ledger_to_implementer):
    """The implementer_tree world after the dispatch that handed the implementer ledger 100, whose
    header names branch fix/100-x, journaled under the agent's id."""
    tree = implementer_tree
    tree.ledger.write_text(
        "# implement #100\n\nStatus: in progress\nTicket: #100\nBranch: fix/100-x\n", encoding="utf-8"
    )
    hand_ledger_to_implementer(tree.main, tree.ledger)
    return tree


@pytest.mark.parametrize("tool_name", ["Write", "Edit"])
def test_dispatched_implementer_from_the_main_checkout_writes_its_ledger(
    implementer_call, verdict, dispatched_tree, tool_name
):
    tree = dispatched_tree

    result = implementer_call(tool_name, tree.ledger, tree.main, tree.main)

    assert verdict(result) == ALLOWED


def test_dispatched_implementer_from_the_main_checkout_writes_its_worker_sidecar(
    implementer_call, verdict, dispatched_tree
):
    tree = dispatched_tree

    result = implementer_call("Write", tree.sidecar, tree.main, tree.main)

    assert verdict(result) == ALLOWED


@pytest.mark.parametrize("tool_name", sorted(INSIDE), ids=sorted(INSIDE))
def test_dispatched_implementer_from_the_main_checkout_writes_inside_its_worktree(
    implementer_call, verdict, dispatched_tree, tool_name
):
    tree = dispatched_tree

    result = implementer_call(tool_name, INSIDE[tool_name](tree), tree.main, tree.main)

    assert verdict(result) == ALLOWED


# Outside the handed worktree, ledger and sidecar. Another worktree under .worktrees/ is writable
# in the journal-less fallback, so only the dispatch scope denies it.
DISPATCHED_OUTSIDE = {
    "another-worktree": ("Edit", lambda tree: tree.other_worktree / "src" / "app.py"),
    "other-ticket-ledger": ("Write", lambda tree: tree.other_ledger),
    "other-ticket-sidecar": ("Write", lambda tree: tree.implement_dir / "101.workers"),
    "test-author-ledger": ("Write", lambda tree: tree.author_dir / "100.md"),
    "main-checkout-source": ("Write", lambda tree: tree.main / "src" / "app.py"),
    "main-checkout-notebook": ("NotebookEdit", lambda tree: tree.main / "analysis.ipynb"),
}


@pytest.mark.parametrize("case", sorted(DISPATCHED_OUTSIDE), ids=sorted(DISPATCHED_OUTSIDE))
def test_dispatched_implementer_write_outside_its_scope_is_denied(
    implementer_call, verdict, dispatched_tree, case
):
    tree = dispatched_tree
    tool_name, target = DISPATCHED_OUTSIDE[case]

    result = implementer_call(tool_name, target(tree), tree.main, tree.main)

    assert verdict(result) == REFUSED


@pytest.mark.parametrize("case", sorted(DISPATCHED_OUTSIDE), ids=sorted(DISPATCHED_OUTSIDE))
def test_dispatched_implementer_write_outside_its_scope_names_the_path(
    implementer_call, refusal_reason, dispatched_tree, case
):
    tree = dispatched_tree
    tool_name, target = DISPATCHED_OUTSIDE[case]
    path = str(target(tree))

    result = implementer_call(tool_name, path, tree.main, tree.main)

    assert path in refusal_reason(result)


@pytest.fixture
def untyped_branch_tree(implementer_tree, add_worktree, hand_ledger_to_implementer):
    """The implementer_tree world plus worktree hotfix-login on branch hotfix-login, which is not
    shaped <type>/<n>-, and ledger 200 whose header names it, handed to the implementer. Ticket 100
    and ticket 101 stay held by their own worktrees."""
    tree = implementer_tree
    tree.untyped_worktree = add_worktree(tree.main, "hotfix-login", "hotfix-login")
    tree.untyped_ledger = tree.implement_dir / "200.md"
    tree.untyped_ledger.write_text(
        "# implement #200\n\nStatus: in progress\nTicket: #200\nBranch: hotfix-login\n", encoding="utf-8"
    )
    hand_ledger_to_implementer(tree.main, tree.untyped_ledger)
    return tree


def test_dispatched_implementer_on_an_untyped_branch_writes_its_ledger(
    implementer_call, verdict, untyped_branch_tree
):
    tree = untyped_branch_tree

    result = implementer_call("Write", tree.untyped_ledger, tree.main, tree.main)

    assert verdict(result) == ALLOWED


def test_dispatched_implementer_on_an_untyped_branch_writes_its_worker_sidecar(
    implementer_call, verdict, untyped_branch_tree
):
    tree = untyped_branch_tree

    result = implementer_call("Write", tree.implement_dir / "200.workers", tree.main, tree.main)

    assert verdict(result) == ALLOWED


def test_dispatched_implementer_on_an_untyped_branch_writes_inside_its_worktree(
    implementer_call, verdict, untyped_branch_tree
):
    tree = untyped_branch_tree

    result = implementer_call("Write", tree.untyped_worktree / "src" / "app.py", tree.main, tree.main)

    assert verdict(result) == ALLOWED


UNTYPED_OUTSIDE = {
    "ticket-worktree": lambda tree: tree.worktree / "src" / "app.py",
    "ticket-ledger": lambda tree: tree.ledger,
    "main-checkout-source": lambda tree: tree.main / "src" / "app.py",
}


@pytest.mark.parametrize("case", sorted(UNTYPED_OUTSIDE), ids=sorted(UNTYPED_OUTSIDE))
def test_dispatched_implementer_on_an_untyped_branch_write_outside_its_scope_is_denied_naming_the_path(
    implementer_call, verdict, refusal_reason, untyped_branch_tree, case
):
    tree = untyped_branch_tree
    path = str(UNTYPED_OUTSIDE[case](tree))

    result = implementer_call("Write", path, tree.main, tree.main)

    assert (verdict(result), path in refusal_reason(result)) == (REFUSED, True)
