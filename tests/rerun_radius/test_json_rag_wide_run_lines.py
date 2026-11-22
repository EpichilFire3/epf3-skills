"""json-rag's `## Agent workflow` block after the wide-run lines land.

Expected values come from spec rerun-radius, Behaviour 30 (one `Always-run tests:` line listing tests
that read source or data as text) and Behaviour 38 (in json-rag the hand-written "Intermediate
checks" line, the suite without slow tests, becomes its `Wide-run command:` line, and its
`Always-run tests:` line lists its test that parses source as text to check the client-factory
bypass), and ticket RR-02 criterion 4 (`Wide-run command:` is the not-slow command and `Always-run
tests:` names the bypass test).

The seam is the "Agent workflow" section of /home/sahil/projects/json-rag/CLAUDE.md, a separate repo
on this machine. A unit is one bulleted line, wrapped lines joined, backticks and bold markers
removed. The bypass test is tests/remote/test_client_factory_bypass.py in json-rag; it is matched by
its file name, since the spec gives no path form for the list's entries.
"""

import re

import pytest

WIDE_RUN_LINE = r"Wide-run command:"
ALWAYS_RUN_LINE = r"Always-run tests:"
NOT_SLOW = r"\bnot slow\b"
BYPASS_TEST = r"\btest_client_factory_bypass\.py\b"
INTERMEDIATE_CHECKS = r"\bintermediate checks\b"


def _value(unit, line):
    """The text after the first `line` marker in `unit`."""
    return unit[re.search(line, unit).end() :]


@pytest.mark.parametrize(
    "line",
    [
        pytest.param(WIDE_RUN_LINE, id="wide-run-command"),
        pytest.param(ALWAYS_RUN_LINE, id="always-run-tests"),
    ],
)
def test_json_rag_block_carries_the_line_once(json_rag_block_units, line):
    naming = [unit for unit in json_rag_block_units if re.search(line, unit)]

    assert len(naming) == 1, f"json-rag's `## Agent workflow` block carries {len(naming)} `{line}` lines, not one"


def test_json_rag_wide_run_command_is_the_not_slow_command(json_rag_block_units):
    values = [_value(unit, WIDE_RUN_LINE) for unit in json_rag_block_units if re.search(WIDE_RUN_LINE, unit)]

    assert any(re.search(NOT_SLOW, value, re.IGNORECASE) for value in values), (
        f"json-rag's `Wide-run command:` line is {values!r}, not the suite without its slow tests"
    )


def test_json_rag_always_run_tests_names_the_bypass_test(json_rag_block_units):
    values = [_value(unit, ALWAYS_RUN_LINE) for unit in json_rag_block_units if re.search(ALWAYS_RUN_LINE, unit)]

    assert any(re.search(BYPASS_TEST, value) for value in values), (
        f"json-rag's `Always-run tests:` line is {values!r}, which does not name test_client_factory_bypass.py"
    )


def test_json_rag_block_has_no_intermediate_checks_line(json_rag_block_units):
    keeping = [unit for unit in json_rag_block_units if re.search(INTERMEDIATE_CHECKS, unit, re.IGNORECASE)]

    assert keeping == [], (
        "json-rag's `## Agent workflow` block keeps its Intermediate checks line beside the "
        f"`Wide-run command:` line: {keeping!r}"
    )
