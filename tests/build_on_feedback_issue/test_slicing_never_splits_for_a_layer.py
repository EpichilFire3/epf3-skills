"""To-tickets' Slicing: what is never a reason for another ticket, and what it no longer says.

Expected values come from ticket #175, round reopened 2026-12-09, What to build "to-tickets,
Slicing" ("A layer, a demo, a Behaviour item, a commit, a producer and its consumer, a prefactor or
tidiness is never on its own a reason for another ticket. Most specs make one to three tickets. "A
finished ticket is demoable on its own" and the past-15 horizontal check go") and acceptance
criterion 2 of that round. Seam: skills/to-tickets/SKILL.md, section "Slicing". Rulings 1, 3 and 5
in the ledger.
"""

import pytest

NEVER = r"\bnever\b|\bnot\b|\bnone\b"


@pytest.mark.parametrize(
    "item",
    [
        r"\blayers?\b",
        r"\bdemos?\b",
        r"\bbehaviou?r items?\b",
        r"\bcommits?\b",
        r"\bproducer\b[^.;]*\bconsumer\b",
        r"\bprefactor\w*",
        r"\btid(?:iness|y)\b",
    ],
    ids=["layer", "demo", "behaviour_item", "commit", "producer_and_consumer", "prefactor", "tidiness"],
)
def test_slicing_says_this_is_never_on_its_own_a_reason_for_another_ticket(slicing_units, unit_matches, item):
    assert slicing_units, "to-tickets has no `Slicing` section"
    assert unit_matches(slicing_units, NEVER, r"\breasons?\b", r"\btickets?\b", item), (
        f"Slicing does not say `{item}` is never on its own a reason for another ticket"
    )


def test_slicing_says_most_specs_make_one_to_three_tickets(slicing_sentences, unit_matches):
    assert slicing_sentences, "to-tickets has no `Slicing` section"
    assert unit_matches(
        slicing_sentences,
        r"\bspecs?\b",
        r"\b(?:one|1)\s*(?:to|-)\s*(?:three|3)\b",
        r"\btickets?\b",
    ), "Slicing does not say most specs make one to three tickets"


def test_slicing_no_longer_says_demoable_on_its_own(slicing_units):
    assert slicing_units, "to-tickets has no `Slicing` section"
    assert "demoable on its own" not in " ".join(slicing_units).lower()


def test_slicing_no_longer_carries_the_past_15_horizontal_check(slicing_units, unit_matches):
    assert slicing_units, "to-tickets has no `Slicing` section"
    assert not unit_matches(slicing_units, r"\b15\b", r"\bhorizontal\w*"), (
        "Slicing still carries the past-15 horizontal check"
    )
