"""/setup-tools with no argument lists each epf3 tool with one line on what it does, shows the usage,
and changes nothing.

Spec merge-epf3-tools, Behaviour 15. The tools and their one-line descriptions come from the tool
table in tools/README.md; the expected lines are the observed output of the command on the real
checkout (ledger, Bundle), compared with runs of whitespace collapsed so column padding is free.
"""

import pytest

EXPECTED_TOOL_LINES = {
    "input-cap Caps the height of the Claude Code VS Code chat input so long drafts scroll instead of covering the chat",
    "wsl-notify Native Windows toasts for Claude Code running in WSL",
}
USAGE = "usage: /setup-tools <tool> (python3 tools.py <tool>)"


def test_listing_shows_each_tool_with_its_one_line_description(make_checkout, run_setup_tools, output_lines):
    checkout = make_checkout(tools="real")

    result = run_setup_tools(checkout)

    assert EXPECTED_TOOL_LINES - output_lines(result) == set()


def test_listing_shows_the_usage(checkout, run_setup_tools, output_lines):
    result = run_setup_tools(checkout)

    assert USAGE in output_lines(result)


@pytest.mark.parametrize(
    "preinstalled", [[], ["fake-notify"]], ids=["fresh-home", "installed-with-stale-stamp"]
)
def test_listing_changes_nothing(preinstalled, checkout, installed_tool, run_setup_tools, home_contents):
    for tool in preinstalled:
        installed_tool(tool)
    before = home_contents()

    run_setup_tools(checkout)

    assert home_contents() == before
