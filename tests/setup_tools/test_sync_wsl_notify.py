"""After reinstalling wsl-notify, the report of /sync-skills asks the user to reload VS Code windows,
because the helper extension loads only when a window starts.

Spec merge-epf3-tools, Behaviour 25. The line is WSL_NOTIFY_RELOAD in skills/setup-tools/tools.py
(ledger, Bundle). A fake tool named wsl-notify is added to the checkout in a later commit; it stands in
for the real one (Technical constraints: tests use fake tools). The line states that wsl-notify was
reinstalled, so it is asserted absent when wsl-notify was up to date or its reinstall failed (ledger,
Ruling).
"""

WSL_NOTIFY_RELOAD = (
    "wsl-notify was reinstalled: reload your VS Code windows, "
    "its helper extension loads only when a window starts."
)


def test_sync_asks_to_reload_vs_code_after_reinstalling_wsl_notify(
    checkout, add_tool, installed_tool, run_setup_tools, output
):
    add_tool(checkout, "wsl-notify")
    installed_tool("wsl-notify")

    result = run_setup_tools(checkout, "sync")

    assert WSL_NOTIFY_RELOAD in output(result)


def test_sync_does_not_ask_to_reload_when_wsl_notify_is_up_to_date(
    checkout, add_tool, up_to_date_tool, installed_tool, run_setup_tools, output
):
    add_tool(checkout, "wsl-notify")
    up_to_date_tool(checkout, "wsl-notify")
    installed_tool("fake-notify")

    result = run_setup_tools(checkout, "sync")

    assert WSL_NOTIFY_RELOAD not in output(result)


def test_sync_does_not_ask_to_reload_when_the_wsl_notify_reinstall_failed(
    checkout, add_tool, installed_tool, run_setup_tools, output
):
    add_tool(checkout, "wsl-notify", installer="quiet-fail")
    installed_tool("wsl-notify")

    result = run_setup_tools(checkout, "sync")

    assert WSL_NOTIFY_RELOAD not in output(result)
