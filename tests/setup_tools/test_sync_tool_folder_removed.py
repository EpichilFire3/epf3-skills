"""When an installed tool's folder no longer exists at the main checkout's HEAD, the tool step of
/sync-skills leaves the tool untouched, writes no tool stamp, and names the tool in the report.

Spec merge-epf3-tools, Failure 46: sync does not clean it up, because the tool's uninstaller was
removed with its folder. The tool is installed through /setup-tools (a stamp on disk, conftest.py
up_to_date_tool), then its folder is removed in a commit, with its row in the tool table either kept
or removed too. "Untouched" is observed as every file in the tool's data folder byte for byte as it
was. The spec gives no wording for "its hooks point at missing scripts", so only the tool name is
asserted (ledger, Ruling).
"""

import pytest

ROW_KEPT = [True, False]
ROW_KEPT_IDS = ["folder-removed-row-kept", "folder-and-row-removed"]


def _contents(folder):
    return {str(path.relative_to(folder)): path.read_bytes() for path in sorted(folder.rglob("*")) if path.is_file()}


@pytest.fixture
def remove_tool_folder(git):
    """Remove tools/<tool> in a commit; drop its tool-table row too unless row_kept."""

    def remove(root, tool, row_kept):
        git(root, "rm", "-r", "-q", f"tools/{tool}")
        readme = root / "tools" / "README.md"
        prefix = f"| [{tool}]("
        lines = readme.read_text(encoding="utf-8").splitlines(keepends=True)
        kept = [line for line in lines if row_kept or not line.startswith(prefix)]
        readme.write_text("".join(kept), encoding="utf-8")
        git(root, "add", "-A")
        git(root, "commit", "-q", "-m", f"remove {tool}")

    return remove


@pytest.mark.parametrize("row_kept", ROW_KEPT, ids=ROW_KEPT_IDS)
def test_sync_leaves_a_tool_whose_folder_left_head_untouched(
    row_kept, checkout, up_to_date_tool, remove_tool_folder, run_setup_tools
):
    folder = up_to_date_tool(checkout, "fake-notify")
    remove_tool_folder(checkout, "fake-notify", row_kept)
    before = _contents(folder)

    run_setup_tools(checkout, "sync")

    assert _contents(folder) == before


@pytest.mark.parametrize("row_kept", ROW_KEPT, ids=ROW_KEPT_IDS)
def test_sync_report_names_a_tool_whose_folder_left_head(
    row_kept, checkout, up_to_date_tool, remove_tool_folder, run_setup_tools, output
):
    up_to_date_tool(checkout, "fake-notify")
    remove_tool_folder(checkout, "fake-notify", row_kept)

    result = run_setup_tools(checkout, "sync")

    assert "fake-notify" in output(result)
