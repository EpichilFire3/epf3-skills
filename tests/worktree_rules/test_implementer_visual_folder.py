"""The implementer's write guard allows its own visual folder beside its ledger and worker sidecar.

Spec frontend-visual-suite, Behaviour 8: "The audit's output goes to the implementer's own visual
folder in the implement working folder, which joins its ledger and worker sidecar as the paths it may
write outside its worktree." Ticket FVS-02, criterion 6.

The seam is skills/implement-tests/hooks/guard-implementer-tests.py, a PreToolUse hook, run with the
hook JSON on stdin through this package's implementer_call. Its contract (bundle): what it may write
outside the worktree is "its ledger, that ticket's worker sidecar (the ledger's stem and `.workers`)
and that ticket's visual folder (the ledger's stem and `.visual`, where the visual audit writes), all
in the working folder of the main checkout"; an agent with no binding has every write denied; every
deny names the path. Ticket 100's ledger is 100.md in the implement working folder, so its visual
folder is 100.visual beside it. Ruling 5 in the ledger: only a file directly in the folder is
asserted allowed.
"""

import pytest

ALLOWED = (0, "allow")
REFUSED = (0, "deny")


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


def test_dispatched_implementer_writes_in_its_visual_folder(implementer_call, verdict, dispatched_tree):
    tree = dispatched_tree

    result = implementer_call("Write", tree.implement_dir / "100.visual" / "audit.md", tree.main, tree.main)

    assert verdict(result) == ALLOWED


# Near misses of ticket 100's visual folder, each outside the implementer's scope.
BESIDE_THE_VISUAL_FOLDER = {
    "other-ticket-visual-folder": lambda tree: tree.implement_dir / "101.visual" / "audit.md",
    "folder-name-with-a-suffix": lambda tree: tree.implement_dir / "100.visual-old" / "audit.md",
    "visual-folder-in-the-test-author-folder": lambda tree: tree.author_dir / "100.visual" / "audit.md",
    "visual-folder-at-the-main-checkout-root": lambda tree: tree.main / "100.visual" / "audit.md",
    "dotdot-out-of-the-visual-folder": lambda tree: f"{tree.implement_dir}/100.visual/../101.md",
}

NAMED = [
    "other-ticket-visual-folder",
    "folder-name-with-a-suffix",
    "visual-folder-in-the-test-author-folder",
    "visual-folder-at-the-main-checkout-root",
]


@pytest.mark.parametrize("case", sorted(BESIDE_THE_VISUAL_FOLDER), ids=sorted(BESIDE_THE_VISUAL_FOLDER))
def test_dispatched_implementer_write_beside_its_visual_folder_is_denied(
    implementer_call, verdict, dispatched_tree, case
):
    tree = dispatched_tree

    result = implementer_call("Write", BESIDE_THE_VISUAL_FOLDER[case](tree), tree.main, tree.main)

    assert verdict(result) == REFUSED


@pytest.mark.parametrize("case", NAMED, ids=NAMED)
def test_dispatched_implementer_write_beside_its_visual_folder_names_the_path(
    implementer_call, refusal_reason, dispatched_tree, case
):
    tree = dispatched_tree
    path = str(BESIDE_THE_VISUAL_FOLDER[case](tree))

    result = implementer_call("Write", path, tree.main, tree.main)

    assert path in refusal_reason(result)


def test_undispatched_implementer_write_to_the_visual_folder_is_denied(implementer_call, verdict, implementer_tree):
    tree = implementer_tree

    result = implementer_call("Write", tree.implement_dir / "100.visual" / "audit.md", tree.worktree, tree.main)

    assert verdict(result) == REFUSED
