"""The tool step of /sync-skills names each epf3 tool new to this machine once, never installs it, and
never names a tool the per-machine record of tools already holds.

Spec merge-epf3-tools, Behaviour 23 and 24. A tool is new to this machine when it is not an installed
tool and no earlier sync on this machine has recorded it. Data flow "New tool notice": each installed
tool is added to the record without being named; each remaining tool absent from the record is named
and added; a tool in the record is never named again, including after the user uninstalls it.

The record (ledger, Ship fix wave 1, bundle correction): <state dir>/known-tools, one tool name per
line; the home fixture clears XDG_STATE_HOME, so it is <HOME>/.local/state/epf3/known-tools.
"Named" is the tool name appearing in the report; "not named" is it not appearing (ledger, Ruling).
No tool name is a substring of another or of a temporary path.
"""

import shutil

import pytest

LISTED_TOOLS = ["fake-notify", "fake-cap", "fake-unsupported", "fake-half-install"]
LISTED_IDS = ["notifier", "input-cap", "unsupported", "half-install"]


def _recorded(path):
    return {line.strip() for line in path.read_text(encoding="utf-8").splitlines() if line.strip()}


@pytest.mark.parametrize("tool", LISTED_TOOLS, ids=LISTED_IDS)
def test_first_sync_names_each_tool_new_to_this_machine(tool, checkout, run_setup_tools, output):
    result = run_setup_tools(checkout, "sync")

    assert tool in output(result)


def test_first_sync_installs_no_tool_that_is_not_installed(checkout, home, run_setup_tools):
    run_setup_tools(checkout, "sync")

    assert sorted(str(path.relative_to(home)) for path in home.rglob("config.json")) == []


@pytest.mark.parametrize("tool", LISTED_TOOLS, ids=LISTED_IDS)
def test_second_sync_does_not_name_a_tool_named_before(tool, checkout, run_setup_tools, output):
    run_setup_tools(checkout, "sync")

    result = run_setup_tools(checkout, "sync")

    assert tool not in output(result)


def test_first_sync_records_every_listed_tool(checkout, up_to_date_tool, run_setup_tools, known_tools):
    up_to_date_tool(checkout, "fake-notify")

    run_setup_tools(checkout, "sync")

    assert _recorded(known_tools) == {"fake-notify", "fake-cap", "fake-unsupported", "fake-half-install"}


def test_sync_names_a_tool_added_after_an_earlier_sync(checkout, add_tool, run_setup_tools, output):
    run_setup_tools(checkout, "sync")
    add_tool(checkout, "fake-wave")

    result = run_setup_tools(checkout, "sync")

    assert "fake-wave" in output(result)


def test_sync_does_not_name_a_recorded_tool_after_it_is_uninstalled(
    checkout, up_to_date_tool, run_setup_tools, data_dir, output
):
    up_to_date_tool(checkout, "fake-notify")
    run_setup_tools(checkout, "sync")
    # What the tool's uninstaller does (ledger, Bundle; conftest.py UNINSTALLER): delete the data folder.
    shutil.rmtree(data_dir("fake-notify"))

    result = run_setup_tools(checkout, "sync")

    assert "fake-notify" not in output(result)
