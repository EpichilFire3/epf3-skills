"""sync-skills' onboard drift check accepts a block with or without the two optional lines.

Expected values come from spec rerun-radius, Behaviour 37 (the sync check accepts a block that has
the `Wide-run command:` and `Always-run tests:` lines or lacks them), and ticket RR-02 criterion 2
(a repo block with both lines filled, such as json-rag's, gets no drift for them; nor does a block
that lacks them, such as this repo's).

The seam is the "Onboard drift" section of skills/sync-skills/SKILL.md, read as instructions by an
agent; its step number may change. The check passes when a unit of that section names the line and
says it is optional, is no drift, or is accepted present or absent.
"""

import re

import pytest

LINES = [
    pytest.param(r"Wide-run command", id="wide-run-command"),
    pytest.param(r"Always-run tests", id="always-run-tests"),
]

ACCEPTS = (
    r"\boptional\b|\bno drift\b|\bnot (a |as |reported as )?drift\b|\bnever (a |as |reported as )?drift\b"
    r"|\bwith or without\b|\bhas them or lacks them\b|\b(has|have|carries|carry) (it|them) or not\b"
    r"|\bpresent or absent\b|\babsent or present\b|\bfilled or (missing|absent|empty)\b"
    r"|\b(missing|absent|empty) or filled\b|\beither way\b|\bignor(e|es|ed|ing)\b"
)


@pytest.mark.parametrize("name", LINES)
def test_onboard_drift_accepts_a_block_with_or_without_the_line(onboard_drift_units, name):
    accepting = [
        unit
        for unit in onboard_drift_units
        if re.search(name, unit) and re.search(ACCEPTS, unit, re.IGNORECASE)
    ]

    assert accepting != [], (
        f"sync-skills' Onboard drift section does not accept the `{name}:` line both filled and "
        "missing, so json-rag's filled block or a block without the line would be reported as drift"
    )
