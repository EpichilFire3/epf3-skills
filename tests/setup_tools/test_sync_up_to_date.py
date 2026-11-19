"""The tool step of /sync-skills does not reinstall an installed tool whose tool stamp matches the tree
hash of its folder at the main checkout's HEAD.

Spec merge-epf3-tools, Behaviour 22. Failure 42: uncommitted edits in a tool's folder do not make the
tool out of date, because the comparison uses committed trees. Failure 43: a change to shared code
alone does not make a tool out of date, because the tool stamp covers only the tool's own folder
(Technical constraints: shared code lives inside a skill folder). A commit to another tool's folder
is the same rule seen from a second side.

The up-to-date tool is arranged through /setup-tools <tool> and its config file then replaced by an
earlier config (conftest.py, up_to_date_tool), so a reinstall would show as a rewritten config.
"""

import pytest

EARLIER_CONFIG = '{"installer": "an earlier install"}'


def _edit_unstaged(root, git):
    (root / "tools" / "fake-notify" / "notes.txt").write_text("edited, not staged\n", encoding="utf-8")


def _edit_staged(root, git):
    (root / "tools" / "fake-notify" / "notes.txt").write_text("edited and staged\n", encoding="utf-8")
    git(root, "add", "tools/fake-notify/notes.txt")


def _add_untracked_file(root, git):
    (root / "tools" / "fake-notify" / "extra.txt").write_text("untracked\n", encoding="utf-8")


def _delete_unstaged(root, git):
    (root / "tools" / "fake-notify" / "notes.txt").unlink()


UNCOMMITTED = [_edit_unstaged, _edit_staged, _add_untracked_file, _delete_unstaged]
UNCOMMITTED_IDS = ["unstaged-edit", "staged-edit", "untracked-file", "unstaged-deletion"]


def _commit_shared_code(root, git):
    shared = root / "skills" / "shared-code"
    shared.mkdir(parents=True)
    (shared / "settings_json.py").write_text("SHARED = 'a shared-code change'\n", encoding="utf-8")
    git(root, "add", "-A")
    git(root, "commit", "-q", "-m", "change shared code only")


def _commit_other_tool(root, git):
    (root / "tools" / "fake-cap" / "notes.txt").write_text("changed in another tool's folder\n", encoding="utf-8")
    git(root, "commit", "-q", "-am", "change fake-cap only")


OUTSIDE_COMMITS = [_commit_shared_code, _commit_other_tool]
OUTSIDE_COMMIT_IDS = ["shared-code-in-a-skill-folder", "another-tools-folder"]


def test_sync_does_not_reinstall_a_tool_whose_stamp_matches(checkout, up_to_date_tool, run_setup_tools):
    folder = up_to_date_tool(checkout, "fake-notify")

    run_setup_tools(checkout, "sync")

    assert (folder / "config.json").read_text(encoding="utf-8") == EARLIER_CONFIG


@pytest.mark.parametrize("change", UNCOMMITTED, ids=UNCOMMITTED_IDS)
def test_sync_does_not_reinstall_a_tool_with_uncommitted_edits(
    change, checkout, git, up_to_date_tool, run_setup_tools
):
    folder = up_to_date_tool(checkout, "fake-notify")
    change(checkout, git)

    run_setup_tools(checkout, "sync")

    assert (folder / "config.json").read_text(encoding="utf-8") == EARLIER_CONFIG


@pytest.mark.parametrize("change", OUTSIDE_COMMITS, ids=OUTSIDE_COMMIT_IDS)
def test_sync_does_not_reinstall_a_tool_after_a_commit_outside_its_folder(
    change, checkout, git, up_to_date_tool, run_setup_tools
):
    folder = up_to_date_tool(checkout, "fake-notify")
    change(checkout, git)

    run_setup_tools(checkout, "sync")

    assert (folder / "config.json").read_text(encoding="utf-8") == EARLIER_CONFIG
