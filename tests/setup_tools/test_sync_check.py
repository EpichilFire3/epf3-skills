"""/sync-skills check reports which tools would be reinstalled and changes nothing: it does not name new
tools and does not add to the per-machine record of tools.

Spec merge-epf3-tools, Behaviour 26. Seam: `python3 skills/setup-tools/tools.py sync check` (ledger,
Bundle). fake-notify is installed with a stamp no tree hash equals, so a sync would reinstall it; the
other listed tools are not installed and no sync has recorded them, so a sync would name them as new.
"""

import pytest

UNINSTALLED_TOOLS = ["fake-cap", "fake-unsupported", "fake-half-install"]
UNINSTALLED_IDS = ["input-cap", "unsupported", "half-install"]

EARLIER_STAMP = "0123456789abcdef0123456789abcdef01234567\n"


def test_check_reports_the_tool_that_would_be_reinstalled(checkout, installed_tool, run_setup_tools, output):
    installed_tool("fake-notify")

    result = run_setup_tools(checkout, "sync", "check")

    assert "fake-notify" in output(result)


def test_check_changes_nothing(checkout, installed_tool, run_setup_tools, home_contents):
    installed_tool("fake-notify")
    before = home_contents()

    run_setup_tools(checkout, "sync", "check")

    assert home_contents() == before


@pytest.mark.parametrize("tool", UNINSTALLED_TOOLS, ids=UNINSTALLED_IDS)
def test_check_names_no_new_tool(tool, checkout, installed_tool, run_setup_tools, output):
    installed_tool("fake-notify")

    result = run_setup_tools(checkout, "sync", "check")

    assert tool not in output(result)


def test_check_does_not_create_the_record(checkout, installed_tool, run_setup_tools, known_tools):
    installed_tool("fake-notify")

    run_setup_tools(checkout, "sync", "check")

    assert known_tools.exists() is False


def test_check_leaves_an_existing_record_unchanged(
    checkout, installed_tool, add_tool, run_setup_tools, data_dir, known_tools
):
    installed_tool("fake-notify")
    run_setup_tools(checkout, "sync")
    add_tool(checkout, "fake-wave")
    (data_dir("fake-notify") / "tool-stamp").write_text(EARLIER_STAMP, encoding="utf-8")
    before = known_tools.read_bytes()

    run_setup_tools(checkout, "sync", "check")

    assert known_tools.read_bytes() == before


def test_check_does_not_name_a_tool_added_since_the_last_sync(
    checkout, installed_tool, add_tool, run_setup_tools, output
):
    installed_tool("fake-notify")
    run_setup_tools(checkout, "sync")
    add_tool(checkout, "fake-wave")

    result = run_setup_tools(checkout, "sync", "check")

    assert "fake-wave" not in output(result)
