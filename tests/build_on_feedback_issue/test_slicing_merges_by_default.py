"""To-tickets' Slicing: every ticket pays a fixed cost, so merging is the default.

Expected values come from ticket #175, round reopened 2026-12-09, What to build "to-tickets,
Slicing" ("every ticket pays a fixed cost (its implementer, test pack, run-tests loop, two ship
reviewers and a merge), so a ticket is the largest semantic grouping that one implementer finishes
in one fresh context window, and merging is the default. Two pieces of work are separate tickets
only when together they would not fit one window, or one must merge before the other can be built
or verified (a real gate, ...)") and acceptance criterion 1 of that round. Seam:
skills/to-tickets/SKILL.md, section "Slicing". Ruling 3 in the ledger: the ticket's terms co-occur
in one unit or one sentence.
"""


def test_slicing_states_the_fixed_cost_every_ticket_pays(slicing_units, unit_matches):
    assert slicing_units, "to-tickets has no `Slicing` section"
    assert unit_matches(
        slicing_units,
        r"\bfixed cost",
        r"\bimplementer\b",
        r"\btest packs?\b",
        r"\brun-tests\b",
        r"\breview\w*",
        r"\bmerg\w*",
    ), "Slicing does not state the fixed cost every ticket pays"


def test_slicing_makes_merging_the_default(slicing_sentences, unit_matches):
    assert slicing_sentences, "to-tickets has no `Slicing` section"
    assert unit_matches(slicing_sentences, r"\bmerg\w*", r"\bdefault\b"), (
        "Slicing does not make merging the default"
    )


def test_slicing_sizes_a_ticket_to_one_fresh_context_window(slicing_units, unit_matches):
    assert slicing_units, "to-tickets has no `Slicing` section"
    assert unit_matches(slicing_units, r"\btickets?\b", r"\bfresh\b", r"\bcontext window\b"), (
        "Slicing does not size a ticket to one fresh context window"
    )


def test_slicing_splits_only_past_one_window_or_at_a_gate(slicing_units, unit_matches):
    assert slicing_units, "to-tickets has no `Slicing` section"
    assert unit_matches(
        slicing_units,
        r"\bseparate\b|\bsplit\w*",
        r"\bonly\b",
        r"\bwindow\b",
        r"\bgat(?:e|es|ing)\b|\bmerge before\b",
    ), "Slicing does not allow a separate ticket only past one window or at a gate"
