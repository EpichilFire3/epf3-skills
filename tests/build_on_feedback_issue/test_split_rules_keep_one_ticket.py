"""To-tickets' Prefactor, Wide refactors and interface-conflicts rules keep the work in one ticket.

Expected values come from ticket #175, round reopened 2026-12-09, What to build "Prefactor, wide
refactors, interface conflicts" ("a prefactor is the first commits of the ticket it helps; expand,
migrate and contract are commits of one ticket; a producer and its consumer share one ticket. Each
splits into blocked tickets only when the work would not fit one window.") and acceptance criterion
3 of that round. Seam: skills/to-tickets/SKILL.md, section "Slicing", the paragraphs whose bold
lead-ins begin "Prefactor first", "Wide refactors" and "Addition: interface conflicts". Rulings 3
and 4 in the ledger.
"""

import re

import pytest

RULES = pytest.mark.parametrize(
    "lead_in",
    ["Prefactor first", "Wide refactors", "Addition: interface conflicts"],
    ids=["prefactor_first", "wide_refactors", "interface_conflicts"],
)

ONE_TICKET = (
    r"\bcommits? of (?:one|the|that|the same|a single) ticket\b"
    r"|\b(?:share|shares|in) (?:one|the same|a single) ticket\b"
    r"|\bone ticket\b"
)


@pytest.fixture
def rule_paragraph(slicing_units):
    """The Slicing unit whose bold lead-in begins with `lead_in`, or an empty string."""

    def paragraph(lead_in):
        lead = re.compile(r"^(?:[-*]\s+)?\*\*" + re.escape(lead_in), re.IGNORECASE)
        found = [unit for unit in slicing_units if lead.match(unit)]
        return found[0] if found else ""

    return paragraph


@RULES
def test_rule_keeps_the_work_in_one_ticket(rule_paragraph, lead_in):
    text = rule_paragraph(lead_in)
    assert text, f"Slicing has no paragraph led by `{lead_in}`"
    assert re.search(ONE_TICKET, text, re.IGNORECASE), f"`{lead_in}` does not keep the work in one ticket"


@RULES
def test_rule_splits_into_blocked_tickets_only_past_one_window(rule_paragraph, unit_matches, lead_in):
    text = rule_paragraph(lead_in)
    assert text, f"Slicing has no paragraph led by `{lead_in}`"
    negated_modal = r"\b(?:(?:would|does|do|will|could|can)(?:\s+not\b|n't\b)|won't\b)"
    only_past_one_window = r"\bonly\b|" + negated_modal + r"\s+fit\b"
    # "splits into blocked tickets where it would not": "fit" left implied by the negated modal,
    # stated elsewhere in the same paragraph ("keeps one ticket when it fits one window").
    implied_fit = (r"\bblock\w*", negated_modal, r"\bfit(?:s|ting)?\b", r"\bwindow\b")
    assert unit_matches([text], r"\bblock\w*", only_past_one_window, r"\bwindow\b") or unit_matches(
        [text], *implied_fit
    ), f"`{lead_in}` does not split into blocked tickets only past one window"
