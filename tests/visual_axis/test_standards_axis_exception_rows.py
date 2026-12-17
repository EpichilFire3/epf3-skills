"""The Standards axis judges an added audit exception row as code.

Expected value comes from spec frontend-visual-suite, Behaviour 12 ("Given a diff that adds an
exception row, when the Standards axis reviews, then it judges that row as code.") and ticket #206
criterion 4; the table is the design doc's `## Audit exceptions` (technical constraints). Seam:
agents/ship-reviewer.md, the Standards and Spec axes' definition, body after the frontmatter.
"""


def test_standards_axis_judges_an_audit_exception_row_as_code(ship_reviewer_units, unit_matches):
    assert unit_matches(
        ship_reviewer_units,
        r"\baudit exceptions?\b|\bexception rows?\b",
        r"\bas code\b|\bcode\b",
    ), "agents/ship-reviewer.md does not judge an added audit exception row as code"
