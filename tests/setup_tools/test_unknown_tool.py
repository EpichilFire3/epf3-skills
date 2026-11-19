"""/setup-tools <name> with an unknown tool name lists the tools that exist and changes nothing.

Spec merge-epf3-tools, Failure 37. The tools that exist are the rows of the fake checkout's tool
table. A tool name counts as listed when it appears as a whole word, so an echo of the unknown name
("fake-notify-extra", "../fake-notify") does not count as listing fake-notify.
"""

import re

import pytest

EXISTING_TOOLS = ["fake-notify", "fake-cap", "fake-unsupported", "fake-half-install"]

# "remove" also stands for Behaviour 18: /setup-tools has no remove action, so the word is just an
# unknown tool name and an installed tool stays installed.
UNKNOWN_NAMES = ["no-such-tool", "fake", "fake-notify-extra", "../fake-notify", "README.md", "remove"]
UNKNOWN_IDS = [
    "no-such-tool",
    "prefix-of-a-tool",
    "tool-name-with-a-suffix",
    "path-traversal",
    "file-in-the-tools-folder",
    "remove-word",
]


def _named(name, text):
    return re.search(r"(?<![\w./-])" + re.escape(name) + r"(?![\w/-])", text) is not None


@pytest.mark.parametrize("name", UNKNOWN_NAMES, ids=UNKNOWN_IDS)
def test_unknown_tool_name_lists_the_tools_that_exist(name, checkout, run_setup_tools, output):
    result = run_setup_tools(checkout, name)

    printed = output(result)
    assert [tool for tool in EXISTING_TOOLS if not _named(tool, printed)] == []


@pytest.mark.parametrize("preinstalled", [[], ["fake-notify"]], ids=["fresh-home", "installed-tool"])
@pytest.mark.parametrize("name", UNKNOWN_NAMES, ids=UNKNOWN_IDS)
def test_unknown_tool_name_changes_nothing(
    name, preinstalled, checkout, installed_tool, run_setup_tools, home_contents
):
    for tool in preinstalled:
        installed_tool(tool)
    before = home_contents()

    run_setup_tools(checkout, name)

    assert home_contents() == before
