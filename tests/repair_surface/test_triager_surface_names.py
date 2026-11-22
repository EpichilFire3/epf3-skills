"""A TEST or HARNESS verdict names the surface its repair needs, and those names reach the bundle.

Expected values come from spec rerun-radius, Behaviour 31: "A `TEST` or `HARNESS` verdict from the
triager names the surface the repair needs: symbols, fixtures, constants or routes, by name only.
Those names are added to the test author's bundle before the repair is dispatched." Ticket RR-13
criterion 1: "Given a `TEST` verdict, when the triager reports, then it carries a surface line of
names." The technical constraint: surface added to a bundle "is names, signatures and stubs only,
never a body or a description of behaviour."

The seams are agents/test-triager.md (its "Output" template and its prose) and
skills/run-tests/triager-prompt.md, section "TEST and HARNESS fix" (its prose and its fenced payload).
"""

import re

import pytest

SURFACE = r"(?i)\bsurface\b"
NAMES_ONLY = (
    r"(?i)\bnames?\s+only\b|\bby\s+name\b|\bonly\b.*\bnames?\b"
    r"|\b(never|no|not|without)\b.*\bbod(y|ies)\b"
)
BUNDLE = r"(?i)\bbundle\b"
ADDED = r"(?i)\b(add|adds|added|adding|append\w*|extend\w*)\b"
SURFACE_OR_NAMES = r"(?i)\bsurface\b|\bnames\b"


def test_triage_output_template_carries_a_surface_key(triage_output_block):
    assert re.search(SURFACE, triage_output_block), (
        "test-triager.md's Output template (the fenced TRIAGE block) carries no `surface` key per "
        f"failure: {triage_output_block!r}"
    )


@pytest.mark.parametrize("verdict", ["TEST", "HARNESS"], ids=["TEST", "HARNESS"])
def test_triager_names_the_surface_for_the_verdict(triager_prose_units, unit_matches, verdict):
    assert unit_matches(triager_prose_units, SURFACE, rf"\b{verdict}\b", flags=0), (
        f"test-triager.md has no paragraph or item telling a {verdict} verdict to name its surface"
    )


@pytest.mark.parametrize(
    "kind",
    [r"\bsymbols?\b", r"\bfixtures?\b", r"\bconstants?\b", r"\broutes?\b"],
    ids=["symbols", "fixtures", "constants", "routes"],
)
def test_triager_surface_lists_the_kind(triager_prose_units, triage_output_block, unit_matches, kind):
    # The kinds may be named in prose or in the Output template's `surface` line (the fenced block).
    assert unit_matches([*triager_prose_units, triage_output_block], SURFACE, kind), (
        f"test-triager.md's description of the surface does not name the kind {kind!r}"
    )


def test_triager_surface_is_names_only(triager_prose_units, unit_matches):
    assert unit_matches(triager_prose_units, SURFACE, NAMES_ONLY), (
        "test-triager.md does not say the surface is names only, never a body"
    )


def test_repair_payload_carries_a_surface_key_per_finding(repair_payload_block):
    assert re.search(SURFACE, repair_payload_block), (
        "triager-prompt.md's TEST and HARNESS fix payload carries no `surface` key under Findings: "
        f"{repair_payload_block!r}"
    )


def test_test_and_harness_fix_adds_the_surface_names_to_the_bundle(repair_fix_text, sentence_matches):
    assert sentence_matches(repair_fix_text, SURFACE_OR_NAMES, BUNDLE, ADDED), (
        "triager-prompt.md's TEST and HARNESS fix section does not add the triager's surface names to "
        "the test author's bundle before the repair is dispatched"
    )
