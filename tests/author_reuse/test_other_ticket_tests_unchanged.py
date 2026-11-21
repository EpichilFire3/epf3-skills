"""The test author never edits a test written for another ticket.

Expected values come from spec test-time-budget, Behaviour 19, the constraint "The test author edits
only tests it writes for this ticket", and ticket TTB-06 criterion 3. An existing test that almost
covers a case gets a new test beside it, not a change to it, because another ticket's matrix cites
that test as its evidence.
"""

OTHER_TICKET = r"\b(another|other|earlier|previous|different)\s+ticket"


def test_author_never_edits_a_test_written_for_another_ticket(author_units, unit_matches):
    never_edits = r"\b(never|not|no)\b[^.]*\b(edit|extend|parametri[sz]|rewrit|reword|chang|modif)"

    assert unit_matches(author_units, never_edits, OTHER_TICKET), (
        "no instruction forbids editing a test written for another ticket"
    )


def test_almost_covering_test_gets_a_new_test_beside_it(author_units, unit_matches):
    assert unit_matches(
        author_units, r"\b(almost|nearly|partly|partially)\b", r"\bnew test\b"
    ), "no instruction gives a test that almost covers a case a new test beside it"
