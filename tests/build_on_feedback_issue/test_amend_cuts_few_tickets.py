"""Manage-tickets amend: an addendum's items become as few tickets as to-tickets allows, by default one.

Expected values come from ticket #175, round reopened 2026-12-09, What to build "manage-tickets
amend" ("an addendum's items are cut into as few tickets as the to-tickets rules allow, by default
one.") and acceptance criterion 6 of that round. Seam: skills/manage-tickets/SKILL.md, section
"amend `<spec>`". Ruling 3 in the ledger.
"""


def test_amend_cuts_an_addendum_into_as_few_tickets_as_to_tickets_allows(manage_tickets_units, unit_matches):
    prose = [
        unit for unit in manage_tickets_units("amend `<spec>`") if not unit.startswith(("```", "~~~"))
    ]
    assert prose, "manage-tickets has no `amend <spec>` prose"
    assert unit_matches(
        prose,
        r"\baddend\w*",
        r"\bas few\b|\bfewest\b",
        r"\bto-tickets\b",
    ), "amend does not cut an addendum into as few tickets as the to-tickets rules allow"


def test_amend_cuts_an_addendum_into_one_ticket_by_default(amend_sentences, unit_matches):
    assert amend_sentences, "manage-tickets has no `amend <spec>` prose"
    assert unit_matches(amend_sentences, r"\btickets?\b", r"\bby default\b", r"\bone\b"), (
        "amend does not cut an addendum into one ticket by default"
    )
