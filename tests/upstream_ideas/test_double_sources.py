"""A test double behaves as the bundle's contract or a recorded response says, or its row is partial.

Expected values come from spec upstream-adoption, Behaviour 13 ("A test double's return values, errors
and writes come from the surface bundle's contract or from a recorded response. When neither gives
one, the matrix row reads `partial`.") and ticket UA-02 criterion 6.

Seams: agents/test-author.md and skills/implement-tests/profiles/core.md, read together.
"""

AUTHOR_FILES = ("agents/test-author.md", "skills/implement-tests/profiles/core.md")

DOUBLE = r"\bdoubles?\b|\bfakes?\b|\bmocks?\b"
# The matrix status, not the "partial mock" of core rule 9.
PARTIAL_ROW = r"`partial`|\bpartial rows?\b|\brows?\b[^.;]*\bpartial\b"


def test_double_behaviour_comes_from_the_bundle_or_a_recorded_response(file_units, matching):
    behaviour = (r"\breturn", r"\berrors?\b", r"\bwrites?\b")
    source = (r"\bbundle\b|\bcontract\b", r"\brecorded\b|\brecording\b")

    assert matching(file_units(*AUTHOR_FILES), DOUBLE, *behaviour, *source) != [], (
        "no rule takes a double's return values, errors and writes from the bundle or a recorded response"
    )


def test_double_with_no_source_makes_the_matrix_row_partial(file_units, matching):
    assert matching(file_units(*AUTHOR_FILES), DOUBLE, PARTIAL_ROW) != [], (
        "a double with no contract and no recorded response does not make the matrix row partial"
    )
