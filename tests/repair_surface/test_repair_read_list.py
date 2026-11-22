"""A repair dispatch reads the findings, the failing file, its fixture files and the bundle, and no more.

Expected values come from spec rerun-radius, Behaviour 32: "A repair dispatch reads the findings, the
failing test file, the files defining its fixtures, and the bundle. It does not read the core and
stack profiles, the edge-case catalogue or the whole ledger." Ticket RR-13 criterion 2: "Given a
repair dispatch, when the test author starts, then its read list is the findings, the failing file,
its fixture files and the bundle only."

The seam is agents/test-author.md, the author's own instructions: section "Repair dispatches", and for
the reconciliation with the general read list, section "Read first".
"""

import pytest

REPAIR = "Repair dispatches"
READ_FIRST = "Read first"

READS = r"(?i)\bread\w*"
NEGATION = r"(?i)\b(not|never|no|nor|skip\w*|without)\b|n't"


@pytest.mark.parametrize(
    "item",
    [
        r"(?i)\bfindings\b",
        r"(?i)\bfailing\s+(test\s+)?file\b",
        r"(?i)\bfixtures?\b",
        r"(?i)\bbundle\b",
    ],
    ids=["findings", "failing-test-file", "fixture-files", "bundle"],
)
def test_repair_dispatch_reads(author_section_text, sentence_matches, item):
    assert sentence_matches(author_section_text(REPAIR), READS, item), (
        f"test-author.md's '{REPAIR}' section does not put {item!r} on a repair's read list"
    )


@pytest.mark.parametrize(
    "item",
    [
        [(r"(?i)\bcore\b", r"(?i)\bprofiles?\b")],
        [(r"(?i)\bstack\b", r"(?i)\bprofiles?\b")],
        [(r"(?i)\bedge-cases(\.md)?\b|\bedge[- ]case\s+catalog(ue)?\b",)],
        [
            (r"(?i)\b(whole|entire|full)\s+ledger\b",),
            (r"(?i)\brest\s+of\s+the\s+ledger\b",),
        ],
    ],
    ids=["core-profile", "stack-profile", "edge-case-catalogue", "whole-ledger"],
)
def test_repair_dispatch_does_not_read(author_section_text, sentence_matches, item):
    text = author_section_text(REPAIR)

    assert any(sentence_matches(text, NEGATION, *wording) for wording in item), (
        f"test-author.md's '{REPAIR}' section does not tell a repair to leave {item!r} unread"
    )


def test_read_first_leaves_a_repair_to_its_narrow_read_list(
    author_section_units, author_section_text, unit_matches, sentence_matches
):
    excepted = unit_matches(author_section_units(READ_FIRST), r"\brepair") or sentence_matches(
        author_section_text(REPAIR), r"(?i)\bread first\b"
    )

    assert excepted, (
        f"test-author.md's '{READ_FIRST}' section still sends every dispatch, a repair included, to the "
        f"profiles and the edge-case catalogue: neither it nor '{REPAIR}' names the exception"
    )
