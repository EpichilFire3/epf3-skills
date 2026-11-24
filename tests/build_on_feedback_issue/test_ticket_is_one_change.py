"""To-tickets: a ticket is one reviewable change, not a commit.

Expected values come from ticket #175, What to build "to-tickets" ("states that a ticket is one
reviewable change, not a commit, and never cuts two tickets where one change would merge as one.")
and acceptance criterion 5. Seam: skills/to-tickets/SKILL.md, sections "Slicing" and "Before it
publishes", read together. Ruling 3 in the ledger: the ticket's terms co-occur in one sentence.
"""


def test_to_tickets_says_a_ticket_is_one_reviewable_change_not_a_commit(to_tickets_sentences, unit_matches):
    assert to_tickets_sentences, "to-tickets has no `Slicing` or `Before it publishes` text"
    assert unit_matches(
        to_tickets_sentences,
        r"\btickets?\b",
        r"\breviewable change\b",
        r"\b(?:not|never)\b[^.;]*\bcommits?\b",
    ), "to-tickets does not say a ticket is one reviewable change, not a commit"


def test_to_tickets_never_cuts_two_tickets_for_one_change(to_tickets_sentences, unit_matches):
    assert to_tickets_sentences, "to-tickets has no `Slicing` or `Before it publishes` text"
    assert unit_matches(
        to_tickets_sentences,
        r"\btwo tickets\b",
        r"\bone\b",
        r"\bnever\b|\bnot\b|n't\b",
    ), "to-tickets does not say never to cut two tickets where one change would merge as one"
