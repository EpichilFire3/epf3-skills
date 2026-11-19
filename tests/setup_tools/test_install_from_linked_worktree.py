"""/setup-tools <tool> typed in a linked worktree runs the installer from the main checkout and is not
refused.

Spec merge-epf3-tools, Behaviour 16: /setup-tools <tool> runs that tool's installer from the main
checkout, wherever the command was typed, and then writes the tool stamp (the tree hash of its
folder at the main checkout's HEAD). Failure 40: /setup-tools typed in a linked worktree is not
refused, because it runs the installer from the main checkout.

The command run is the linked worktree's own copy of tools.py, typed from inside the worktree. The
worktree is one commit ahead with a change to tools/fake-notify, so a stamp or an installer taken
from the worktree is told apart from one taken from the main checkout.
"""

import json


def test_install_typed_in_a_linked_worktree_runs_the_main_checkout_installer(
    checkout, linked_worktree, run_setup_tools, data_dir
):
    run_setup_tools(linked_worktree, "fake-notify", cwd=linked_worktree)

    config = json.loads((data_dir("fake-notify") / "config.json").read_text(encoding="utf-8"))
    assert config == {"installer": str(checkout / "tools" / "fake-notify" / "install.py")}


def test_install_typed_in_a_linked_worktree_stamps_the_main_checkout_tree_hash(
    checkout, linked_worktree, run_setup_tools, data_dir, tree_hash
):
    expected = tree_hash(checkout, "fake-notify")

    run_setup_tools(linked_worktree, "fake-notify", cwd=linked_worktree)

    assert (data_dir("fake-notify") / "tool-stamp").read_text(encoding="utf-8").strip() == expected
