"""/setup-tools <tool> runs the tool's installer from the main checkout and writes its tool stamp;
on an installed tool it reinstalls and rewrites the stamp.

Spec merge-epf3-tools, Behaviour 16: given a tool that is not installed, when the user runs
/setup-tools <tool>, then the tool is an installed tool and its tool stamp equals the tree hash of
its folder at the main checkout's HEAD. Behaviour 17: on an installed tool it reinstalls and
rewrites the tool stamp. Technical constraints: the installed marker is the tool's config file in
its data folder; the stamp sits beside it and is the git tree hash of that tool's own folder.

The fake installer writes config.json holding the real path of the installer that ran.
"""

import json


def _config(folder):
    return json.loads((folder / "config.json").read_text(encoding="utf-8"))


def _stamp(folder):
    return (folder / "tool-stamp").read_text(encoding="utf-8").strip()


def test_first_install_makes_the_tool_an_installed_tool(checkout, run_setup_tools, data_dir):
    run_setup_tools(checkout, "fake-notify")

    assert _config(data_dir("fake-notify")) == {
        "installer": str(checkout / "tools" / "fake-notify" / "install.py")
    }


def test_first_install_writes_the_tree_hash_of_the_tool_folder_as_its_stamp(
    checkout, run_setup_tools, data_dir, tree_hash
):
    expected = tree_hash(checkout, "fake-notify")

    run_setup_tools(checkout, "fake-notify")

    assert _stamp(data_dir("fake-notify")) == expected


def test_stamp_is_the_tree_hash_at_head_when_the_tool_folder_has_uncommitted_edits(
    checkout, run_setup_tools, data_dir, tree_hash
):
    expected = tree_hash(checkout, "fake-notify")
    (checkout / "tools" / "fake-notify" / "notes.txt").write_text("edited, not committed\n", encoding="utf-8")

    run_setup_tools(checkout, "fake-notify")

    assert _stamp(data_dir("fake-notify")) == expected


def test_install_from_a_checkout_path_with_spaces_and_unicode_runs_its_installer(
    make_checkout, run_setup_tools, data_dir
):
    checkout = make_checkout(folder="epf3 skills ü")

    run_setup_tools(checkout, "fake-notify")

    assert _config(data_dir("fake-notify")) == {
        "installer": str(checkout / "tools" / "fake-notify" / "install.py")
    }


def test_installing_one_tool_leaves_the_other_tool_not_installed(checkout, run_setup_tools, data_dir):
    run_setup_tools(checkout, "fake-notify")

    assert data_dir("fake-cap").exists() is False


def test_reinstall_runs_the_installer_again(checkout, installed_tool, run_setup_tools, data_dir):
    installed_tool("fake-notify")

    run_setup_tools(checkout, "fake-notify")

    assert _config(data_dir("fake-notify")) == {
        "installer": str(checkout / "tools" / "fake-notify" / "install.py")
    }


def test_reinstall_rewrites_the_tool_stamp(checkout, installed_tool, run_setup_tools, data_dir, tree_hash):
    installed_tool("fake-notify")
    expected = tree_hash(checkout, "fake-notify")

    run_setup_tools(checkout, "fake-notify")

    assert _stamp(data_dir("fake-notify")) == expected
