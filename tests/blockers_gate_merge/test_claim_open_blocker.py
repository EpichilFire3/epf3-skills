"""Claiming a ticket whose blocker is open: the claim goes ahead; the other refusals stay.

Expected values come from ticket #173, What to build "Claim" ("`manage-tickets`' claim stops
refusing on an open, not-`done` blocker (`skills/manage-tickets/SKILL.md`, the claim snippet's
`blocked by open #$b`). It still refuses closed, `done`, and someone else's `in-progress`.") and
acceptance criterion 1. Seam: skills/manage-tickets/SKILL.md, section "claim `<n>`", its prose and
its fenced bash block.
"""

import re

import pytest


def test_claim_no_longer_refuses_an_open_blocker(claim_raw):
    assert claim_raw.strip(), "manage-tickets has no `claim <n>` section"
    assert "blocked by open" not in claim_raw, (
        "the claim operation still refuses with `blocked by open #$b`"
    )


@pytest.mark.parametrize(
    "state",
    [r"\bclosed\b", r"\bdone\b", r"\bin-progress\b"],
    ids=["closed", "done", "in_progress"],
)
def test_claim_still_refuses_each_other_state(claim_raw, state):
    assert re.search(state, claim_raw, re.IGNORECASE), (
        f"the claim operation no longer names the `{state}` refusal"
    )
