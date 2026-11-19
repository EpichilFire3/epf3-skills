"""If an installer fails under /setup-tools, the user sees its output and no tool stamp is written; a
failed first install leaves the tool not an installed tool.

Spec merge-epf3-tools, Failure 38, including a machine the tool does not support. Data flow "Tool
stamp", step 2: on failure, nothing is written. The fake fake-unsupported refuses the machine before
writing anything; fake-half-install writes its config file and then fails. Each prints one line to
stdout and one to stderr (conftest.py).
"""

import pytest

FAILING_TOOLS = ["fake-unsupported", "fake-half-install"]
FAILING_IDS = ["unsupported-machine", "fails-after-writing-config"]

INSTALLER_OUTPUT = [
    ("fake-unsupported", "fake-unsupported: this machine is not supported"),
    ("fake-unsupported", "fake-unsupported: nothing was installed"),
    ("fake-half-install", "fake-half-install: config written, then the install failed"),
    ("fake-half-install", "fake-half-install: step two failed"),
]
INSTALLER_OUTPUT_IDS = [
    "unsupported-machine-stdout",
    "unsupported-machine-stderr",
    "fails-after-writing-config-stdout",
    "fails-after-writing-config-stderr",
]

EARLIER_STAMP = "0123456789abcdef0123456789abcdef01234567\n"


@pytest.mark.parametrize(("tool", "line"), INSTALLER_OUTPUT, ids=INSTALLER_OUTPUT_IDS)
def test_failed_install_shows_the_installer_output(tool, line, checkout, run_setup_tools, output):
    result = run_setup_tools(checkout, tool)

    assert line in output(result)


@pytest.mark.parametrize("tool", FAILING_TOOLS, ids=FAILING_IDS)
def test_failed_first_install_writes_no_tool_stamp(tool, checkout, run_setup_tools, data_dir):
    run_setup_tools(checkout, tool)

    assert (data_dir(tool) / "tool-stamp").exists() is False


@pytest.mark.parametrize("tool", FAILING_TOOLS, ids=FAILING_IDS)
def test_failed_first_install_leaves_the_tool_not_installed(tool, checkout, run_setup_tools, data_dir):
    run_setup_tools(checkout, tool)

    assert (data_dir(tool) / "config.json").exists() is False


@pytest.mark.parametrize("tool", FAILING_TOOLS, ids=FAILING_IDS)
def test_failed_reinstall_leaves_the_tool_stamp_as_it_was(
    tool, checkout, installed_tool, run_setup_tools, data_dir
):
    installed_tool(tool)

    run_setup_tools(checkout, tool)

    assert (data_dir(tool) / "tool-stamp").read_text(encoding="utf-8") == EARLIER_STAMP
