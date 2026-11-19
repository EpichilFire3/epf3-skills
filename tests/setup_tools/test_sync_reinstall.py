"""The tool step of /sync-skills reinstalls each installed tool whose tool stamp differs from the tree
hash of its folder at the main checkout's HEAD, without asking, and writes the new tool stamp.

Spec merge-epf3-tools, Behaviour 19 to 21 and 23. The comparison runs even when nothing was pulled,
because work merged on the main checkout never arrives through a pull: a local merge is the case
here, in a checkout with no remote. An installed tool with no tool stamp counts as out of date, and
a second sync straight after does not reinstall it. Failure 45: the tool step still runs when the
skills setup step reports a problem, modelled as a broken skill link (ledger, Ruling).

Seam: `python3 skills/setup-tools/tools.py sync` (ledger, Bundle). A reinstall is observed as the
fake installer rewriting config.json with the real path of the installer that ran (conftest.py).
"""

import json
import os

import pytest

EARLIER_STAMP = "0123456789abcdef0123456789abcdef01234567\n"
EARLIER_CONFIG = '{"installer": "an earlier install"}'

DIFFERING_STAMPS = ["", "\n", EARLIER_STAMP, "not a tree hash\n"]
DIFFERING_STAMP_IDS = ["empty-file", "newline-only", "earlier-tree-hash", "not-a-hash"]


def _config(folder):
    return json.loads((folder / "config.json").read_text(encoding="utf-8"))


def _stamp(folder):
    return (folder / "tool-stamp").read_text(encoding="utf-8").strip()


def _installer(root, tool):
    return {"installer": str(root / "tools" / tool / "install.py")}


@pytest.fixture
def merge_locally(git):
    """Change a tool's folder on a topic branch and merge it into main on the main checkout."""

    def merge(root, tool):
        git(root, "checkout", "-q", "-b", "topic")
        (root / "tools" / tool / "notes.txt").write_text("changed in a locally merged commit\n", encoding="utf-8")
        git(root, "commit", "-q", "-am", f"change {tool}")
        git(root, "checkout", "-q", "main")
        git(root, "merge", "-q", "--no-ff", "-m", "merge topic", "topic")

    return merge


@pytest.fixture
def stamp_missing(data_dir):
    """An installed tool with no tool stamp: its config file only."""

    def install(tool):
        folder = data_dir(tool)
        folder.mkdir(parents=True)
        (folder / "config.json").write_text(EARLIER_CONFIG, encoding="utf-8")
        return folder

    return install


def test_sync_reinstalls_a_tool_whose_folder_changed_in_a_local_merge(
    checkout, up_to_date_tool, merge_locally, run_setup_tools, data_dir
):
    up_to_date_tool(checkout, "fake-notify")
    merge_locally(checkout, "fake-notify")

    run_setup_tools(checkout, "sync")

    assert _config(data_dir("fake-notify")) == _installer(checkout, "fake-notify")


def test_sync_writes_the_new_tool_stamp_after_a_local_merge(
    checkout, up_to_date_tool, merge_locally, run_setup_tools, data_dir, tree_hash
):
    up_to_date_tool(checkout, "fake-notify")
    merge_locally(checkout, "fake-notify")
    expected = tree_hash(checkout, "fake-notify")

    run_setup_tools(checkout, "sync")

    assert _stamp(data_dir("fake-notify")) == expected


def test_sync_report_names_the_tool_reinstalled_after_a_local_merge(
    checkout, up_to_date_tool, merge_locally, run_setup_tools, output
):
    up_to_date_tool(checkout, "fake-notify")
    merge_locally(checkout, "fake-notify")

    result = run_setup_tools(checkout, "sync")

    assert "fake-notify" in output(result)


def test_sync_from_a_linked_worktree_stamps_the_main_checkout_tree_hash(
    checkout, linked_worktree, installed_tool, run_setup_tools, data_dir, tree_hash
):
    installed_tool("fake-notify")
    expected = tree_hash(checkout, "fake-notify")

    run_setup_tools(linked_worktree, "sync")

    assert _stamp(data_dir("fake-notify")) == expected


def test_sync_from_a_linked_worktree_runs_the_installer_from_the_main_checkout(
    checkout, linked_worktree, installed_tool, run_setup_tools, data_dir
):
    installed_tool("fake-notify")

    run_setup_tools(linked_worktree, "sync")

    assert _config(data_dir("fake-notify")) == _installer(checkout, "fake-notify")


def test_sync_reinstalls_an_installed_tool_with_no_tool_stamp(checkout, stamp_missing, run_setup_tools, data_dir):
    stamp_missing("fake-notify")

    run_setup_tools(checkout, "sync")

    assert _config(data_dir("fake-notify")) == _installer(checkout, "fake-notify")


def test_sync_writes_the_tree_hash_as_the_stamp_of_a_tool_that_had_none(
    checkout, stamp_missing, run_setup_tools, data_dir, tree_hash
):
    stamp_missing("fake-notify")
    expected = tree_hash(checkout, "fake-notify")

    run_setup_tools(checkout, "sync")

    assert _stamp(data_dir("fake-notify")) == expected


def test_second_sync_does_not_reinstall_a_tool_the_first_sync_stamped(checkout, stamp_missing, run_setup_tools):
    folder = stamp_missing("fake-notify")
    run_setup_tools(checkout, "sync")
    (folder / "config.json").write_text(EARLIER_CONFIG, encoding="utf-8")

    run_setup_tools(checkout, "sync")

    assert (folder / "config.json").read_text(encoding="utf-8") == EARLIER_CONFIG


@pytest.mark.parametrize("stamp", DIFFERING_STAMPS, ids=DIFFERING_STAMP_IDS)
def test_sync_reinstalls_an_installed_tool_whose_stamp_differs(stamp, checkout, stamp_missing, run_setup_tools):
    folder = stamp_missing("fake-notify")
    (folder / "tool-stamp").write_text(stamp, encoding="utf-8")

    run_setup_tools(checkout, "sync")

    assert _config(folder) == _installer(checkout, "fake-notify")


def test_sync_reinstalls_a_tool_stamped_with_another_tools_tree_hash(
    checkout, stamp_missing, run_setup_tools, tree_hash
):
    folder = stamp_missing("fake-notify")
    (folder / "tool-stamp").write_text(tree_hash(checkout, "fake-cap") + "\n", encoding="utf-8")

    run_setup_tools(checkout, "sync")

    assert _config(folder) == _installer(checkout, "fake-notify")


def test_sync_reinstalls_from_a_checkout_path_with_spaces_and_unicode(
    make_checkout, installed_tool, run_setup_tools, data_dir
):
    checkout = make_checkout(folder="epf3 skills ü")
    installed_tool("fake-notify")

    run_setup_tools(checkout, "sync")

    assert _config(data_dir("fake-notify")) == _installer(checkout, "fake-notify")


def test_sync_does_not_install_a_tool_that_has_a_stamp_but_no_config(checkout, data_dir, run_setup_tools):
    folder = data_dir("fake-notify")
    folder.mkdir(parents=True)
    (folder / "tool-stamp").write_text(EARLIER_STAMP, encoding="utf-8")

    run_setup_tools(checkout, "sync")

    assert (folder / "config.json").exists() is False


def test_sync_reinstalls_when_the_skill_links_are_broken(
    checkout, tmp_path, home, installed_tool, run_setup_tools, data_dir
):
    skills = home / ".claude" / "skills"
    skills.mkdir(parents=True)
    os.symlink(tmp_path / "no-such-skill", skills / "ship")
    installed_tool("fake-notify")

    run_setup_tools(checkout, "sync")

    assert _config(data_dir("fake-notify")) == _installer(checkout, "fake-notify")
