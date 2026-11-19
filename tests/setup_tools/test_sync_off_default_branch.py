"""When the main checkout is not on the default branch, the tool step of /sync-skills reinstalls no
tool and writes no tool stamp.

Spec merge-epf3-tools, Failure 41: a stamp written from a work branch would not describe the default
branch. The default branch is guard-git's rule, as for /setup-tools (test_off_default_branch.py): the
branch origin/HEAD names when the repository has one, else main and master both count; a detached
HEAD is not on the default branch. The spec gives no wording for the report saying reinstalls were
skipped, so that is not asserted (ledger, Ruling).
"""

import json

import pytest

EARLIER_STAMP = "0123456789abcdef0123456789abcdef01234567\n"
EARLIER_CONFIG = '{"installer": "an earlier install"}'

ORIGIN_HEAD_TRUNK = [
    ("remote", "add", "origin", "/nonexistent/epf3-skills.git"),
    ("update-ref", "refs/remotes/origin/trunk", "HEAD"),
    ("symbolic-ref", "refs/remotes/origin/HEAD", "refs/remotes/origin/trunk"),
]

OFF_DEFAULT = [
    [("checkout", "-q", "-b", "work")],
    [("checkout", "-q", "--detach")],
    ORIGIN_HEAD_TRUNK,
]
OFF_DEFAULT_IDS = ["work-branch", "detached-head", "on-main-while-origin-head-names-trunk"]

# (branch the repository is created on, git commands run after)
OTHER_DEFAULTS = [
    ("master", []),
    ("main", [*ORIGIN_HEAD_TRUNK, ("checkout", "-q", "-b", "trunk")]),
]
OTHER_DEFAULT_IDS = ["on-master-with-no-origin", "on-trunk-named-by-origin-head"]


@pytest.mark.parametrize("commands", OFF_DEFAULT, ids=OFF_DEFAULT_IDS)
def test_off_default_branch_sync_does_not_reinstall(commands, checkout, git, installed_tool, run_setup_tools):
    folder = installed_tool("fake-notify")
    for command in commands:
        git(checkout, *command)

    run_setup_tools(checkout, "sync")

    assert (folder / "config.json").read_text(encoding="utf-8") == EARLIER_CONFIG


@pytest.mark.parametrize("commands", OFF_DEFAULT, ids=OFF_DEFAULT_IDS)
def test_off_default_branch_sync_leaves_the_tool_stamp_as_it_was(
    commands, checkout, git, installed_tool, run_setup_tools
):
    folder = installed_tool("fake-notify")
    for command in commands:
        git(checkout, *command)

    run_setup_tools(checkout, "sync")

    assert (folder / "tool-stamp").read_text(encoding="utf-8") == EARLIER_STAMP


@pytest.mark.parametrize("commands", OFF_DEFAULT, ids=OFF_DEFAULT_IDS)
def test_off_default_branch_sync_writes_no_tool_stamp(commands, checkout, git, data_dir, run_setup_tools):
    folder = data_dir("fake-notify")
    folder.mkdir(parents=True)
    (folder / "config.json").write_text(EARLIER_CONFIG, encoding="utf-8")
    for command in commands:
        git(checkout, *command)

    run_setup_tools(checkout, "sync")

    assert (folder / "tool-stamp").exists() is False


@pytest.mark.parametrize(("branch", "commands"), OTHER_DEFAULTS, ids=OTHER_DEFAULT_IDS)
def test_sync_reinstalls_on_a_default_branch_other_than_main(
    branch, commands, make_checkout, git, installed_tool, run_setup_tools
):
    checkout = make_checkout(branch=branch)
    folder = installed_tool("fake-notify")
    for command in commands:
        git(checkout, *command)

    run_setup_tools(checkout, "sync")

    assert json.loads((folder / "config.json").read_text(encoding="utf-8")) == {
        "installer": str(checkout / "tools" / "fake-notify" / "install.py")
    }
