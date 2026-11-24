"""Filing a ticket: check for an open issue that covers the change first, and say which was checked.

Expected values come from ticket #175, What to build "manage-tickets" ("Its `file` operation and
Discovered work state the check first: an open issue that covers the change is scoped or claimed
instead, and the agent says which issue it checked when it does file.") and acceptance criterion 3.
Seam: skills/manage-tickets/SKILL.md, sections "file" and "Discovered work". Ruling 3 in the
ledger: the ticket's terms co-occur in one unit.
"""

import pytest

SECTIONS = pytest.mark.parametrize(
    "title",
    ["file", "discovered work"],
    ids=["file", "discovered_work"],
)

OPEN_ISSUE = r"\bopen (?:issues?|tickets?)\b"
COVERS = r"\bcover\w*"
ORDERED_FIRST = r"\bfirst\b|\bbefore\b|\bopen(?:s|ed)? with\b"


@SECTIONS
def test_section_checks_for_an_open_issue_covering_the_change_first(manage_tickets_units, unit_matches, title):
    found = manage_tickets_units(title)
    assert found, f"manage-tickets has no `{title}` section"
    assert unit_matches(found, OPEN_ISSUE, COVERS, r"\bcheck\w*|\bsearch\w*|\blook\w*", ORDERED_FIRST), (
        f"`{title}` does not check for an open issue covering the change first"
    )


@SECTIONS
def test_section_scopes_or_claims_a_covering_issue_instead(manage_tickets_units, unit_matches, title):
    found = manage_tickets_units(title)
    assert found, f"manage-tickets has no `{title}` section"
    assert unit_matches(found, COVERS, r"\bscop\w*", r"\bclaim\w*"), (
        f"`{title}` does not scope or claim a covering open issue instead of filing"
    )


@SECTIONS
def test_section_names_the_issue_checked_when_filing(manage_tickets_units, unit_matches, title):
    found = manage_tickets_units(title)
    assert found, f"manage-tickets has no `{title}` section"
    assert unit_matches(
        found,
        r"\bfil(?:e|es|ed|ing)\b",
        r"\bcheck\w*",
        r"\b(?:name|names|naming|say|says|state|states|cite|cites|report|reports)\b",
        r"\b(?:which|the) issues?\b",
    ), f"`{title}` does not say to name the issue checked when filing anyway"
