"""Recon's refresh updates an invariant only when the user decided it changes, or a spec says so.

Expected values come from spec rerun-radius, Behaviour 51: "An invariant changes only through a
decision the user makes, or in a spec that says so." Ticket RR-17 criterion 3: "Given an invariant
the user decided to change, or one a spec says changes, then the refresh updates it."

The seam is the "Refresh" section of skills/recon/SKILL.md, read one unit (paragraph or list item)
at a time. Each of the two sources is looked for in a unit that names the invariant and its update.
"""

import pytest

INVARIANT = r"\binvariants?\b"
UPDATED = r"\b(updat|rewrit|edit|chang|amend|revis)\w*"
USER_DECISION = (
    r"\buser\b[^.;]{0,40}\b(decid\w*|decision|rul\w*|chose|agree\w*|approv\w*)"
    r"|\b(decid\w*|decision|rul\w*)\b[^.;]{0,40}\buser\b"
)
SPEC_SAYS_SO = r"\bspec\w*\b[^.;]{0,40}\b(say\w*|state\w*|chang\w*|decid\w*|name\w*)\b"


@pytest.mark.parametrize(
    "source",
    [USER_DECISION, SPEC_SAYS_SO],
    ids=["user-decision", "spec-says-so"],
)
def test_refresh_updates_an_invariant_changed_by(refresh_units, unit_matches, source):
    assert unit_matches(refresh_units, INVARIANT, source, UPDATED), (
        f"recon SKILL.md's Refresh section does not update an invariant changed by {source!r}: "
        f"{refresh_units!r}"
    )
