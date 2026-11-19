"""If a reinstall fails under /sync-skills, the report names the tool and shows the installer's output,
the tool stamp stays as it was so the next sync tries again, and the remaining tools are still
processed.

Spec merge-epf3-tools, Failure 39; Behaviour 24 (the report names each tool that failed). Data flow
"Tool stamp", step 2: on failure, nothing is written.

The checkout carries the conftest fake tools plus two added in later commits: fake-quiet-fail, whose
failing installer prints nothing naming its tool, so the report's own naming is observed; and
fake-wave, a working tool that sorts and sits in the tool table after every failing tool, so a sync
that stopped at the failure would leave it unprocessed. fake-cap sits before them all.
"""

import pytest

EARLIER_STAMP = "0123456789abcdef0123456789abcdef01234567\n"

FAILING_TOOLS = ["fake-unsupported", "fake-half-install", "fake-quiet-fail"]
FAILING_IDS = ["unsupported-machine", "fails-after-writing-config", "fails-without-naming-itself"]

INSTALLER_OUTPUT = [
    ("fake-unsupported", "fake-unsupported: this machine is not supported"),
    ("fake-unsupported", "fake-unsupported: nothing was installed"),
    ("fake-half-install", "fake-half-install: config written, then the install failed"),
    ("fake-half-install", "fake-half-install: step two failed"),
    ("fake-quiet-fail", "the installer stopped: no supported editor"),
    ("fake-quiet-fail", "exit status two"),
]
INSTALLER_OUTPUT_IDS = [
    "unsupported-machine-stdout",
    "unsupported-machine-stderr",
    "fails-after-writing-config-stdout",
    "fails-after-writing-config-stderr",
    "fails-without-naming-itself-stdout",
    "fails-without-naming-itself-stderr",
]

INSTALLER_STDOUT = [INSTALLER_OUTPUT[0], INSTALLER_OUTPUT[2], INSTALLER_OUTPUT[4]]

REMAINING = ["fake-cap", "fake-wave"]
REMAINING_IDS = ["tool-before-the-failure", "tool-after-the-failure"]


@pytest.fixture
def failing_checkout(make_checkout, add_tool):
    root = make_checkout()
    add_tool(root, "fake-quiet-fail", installer="quiet-fail")
    add_tool(root, "fake-wave")
    return root


@pytest.fixture
def out_of_date(installed_tool):
    """fake-cap, the failing tool and fake-wave, each installed with a stamp no tree hash equals."""

    def install(failing):
        installed_tool("fake-cap")
        installed_tool(failing)
        installed_tool("fake-wave")

    return install


@pytest.mark.parametrize(("tool", "line"), INSTALLER_OUTPUT, ids=INSTALLER_OUTPUT_IDS)
def test_failed_reinstall_shows_the_installer_output(
    tool, line, failing_checkout, out_of_date, run_setup_tools, output
):
    out_of_date(tool)

    result = run_setup_tools(failing_checkout, "sync")

    assert line in output(result)


@pytest.mark.parametrize("tool", FAILING_TOOLS, ids=FAILING_IDS)
def test_failed_reinstall_report_names_the_tool(tool, failing_checkout, out_of_date, run_setup_tools, output):
    out_of_date(tool)

    result = run_setup_tools(failing_checkout, "sync")

    assert tool in output(result)


@pytest.mark.parametrize("tool", FAILING_TOOLS, ids=FAILING_IDS)
def test_failed_reinstall_leaves_the_tool_stamp_as_it_was(
    tool, failing_checkout, out_of_date, run_setup_tools, data_dir
):
    out_of_date(tool)

    run_setup_tools(failing_checkout, "sync")

    assert (data_dir(tool) / "tool-stamp").read_text(encoding="utf-8") == EARLIER_STAMP


@pytest.mark.parametrize("remaining", REMAINING, ids=REMAINING_IDS)
@pytest.mark.parametrize("tool", FAILING_TOOLS, ids=FAILING_IDS)
def test_failed_reinstall_still_reinstalls_the_remaining_tools(
    tool, remaining, failing_checkout, out_of_date, run_setup_tools, data_dir, tree_hash
):
    out_of_date(tool)
    expected = tree_hash(failing_checkout, remaining)

    run_setup_tools(failing_checkout, "sync")

    assert (data_dir(remaining) / "tool-stamp").read_text(encoding="utf-8").strip() == expected


@pytest.mark.parametrize(("tool", "line"), INSTALLER_STDOUT, ids=FAILING_IDS)
def test_sync_after_a_failed_reinstall_tries_it_again(
    tool, line, failing_checkout, out_of_date, run_setup_tools, output
):
    out_of_date(tool)
    run_setup_tools(failing_checkout, "sync")

    result = run_setup_tools(failing_checkout, "sync")

    assert line in output(result)
