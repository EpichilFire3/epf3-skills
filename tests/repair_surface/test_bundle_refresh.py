"""Before a test-author dispatch that follows a code change, the bundle entries of the changed files are refreshed.

Expected values come from spec rerun-radius, Behaviour 33: "Before any test-author dispatch that
follows a code change (a ship fix wave, a run-tests round after a `CODE` dispatch), the orchestrator
refreshes the bundle entries for the source files changed in that range, with the extraction commands
the bundle already uses." The technical constraint: "Surface added to a bundle (refreshed entries,
triager names) is names, signatures and stubs only, never a body or a description of behaviour."
Ticket RR-13 criteria 3 and 4: after a fix wave that changed a public signature, "the bundle shows the
new signature before the dispatch"; "Given a refreshed bundle entry, then it holds no function body."

The seams are skills/implement-tests/surface-bundle.md, section "Refreshing it after a code change",
and the "Process" sections of skills/run-tests/SKILL.md and skills/ship/SKILL.md.
"""

import re

import pytest

CHANGED = r"(?i)\bchang\w*"
FILES = r"(?i)\bfiles?\b"
RANGE = r"(?i)\brange\b|\bsince\b"
EXTRACTION = r"(?i)\bextract\w*|\bcommands?\b"
ALREADY_USED = r"(?i)\bsame\b|\bexisting\b|\balready\b|\bBuilding it\b|\bstep\s+3\b|\bEmit the stubs\b"
BEFORE = r"(?i)\bbefore\b"
DISPATCH = r"(?i)\btest[- ]author\b|\bdispatch\w*"
SIGNATURE = r"(?i)\bsignatures?\b"
NEGATION = r"(?i)\b(not|never|no|nor|without)\b|n't"
BODY = r"(?i)\bbod(y|ies)\b"
REFRESH = r"(?i)\brefresh\w*"
BUNDLE = r"(?i)\bbundle\b"
CODE_VERDICT = r"\bCODE\b"
BUILDING_IT_POINTER = r"(?i)\bsteps?\s+3\b|\bBuilding it\b"


def test_refresh_covers_the_files_changed_in_the_range(refresh_text, sentence_matches):
    assert sentence_matches(refresh_text, CHANGED, FILES, RANGE), (
        "surface-bundle.md's 'Refreshing it after a code change' section does not refresh the entries "
        f"of the source files changed in the range: {refresh_text!r}"
    )


def test_refresh_uses_the_extraction_commands_the_bundle_already_uses(refresh_text, sentence_matches):
    names_the_commands = sentence_matches(refresh_text, EXTRACTION, ALREADY_USED)
    points_to_building_it = sentence_matches(refresh_text, BUILDING_IT_POINTER)
    assert names_the_commands or points_to_building_it, (
        "surface-bundle.md's refresh does not use the extraction commands the bundle already uses"
    )


def test_refresh_happens_before_the_test_author_dispatch(refresh_text, sentence_matches):
    assert sentence_matches(refresh_text, BEFORE, DISPATCH), (
        "surface-bundle.md's refresh is not placed before the test-author dispatch"
    )


@pytest.mark.parametrize(
    "trigger",
    [r"(?i)\bfix waves?\b", CODE_VERDICT],
    ids=["ship-fix-wave", "code-dispatch"],
)
def test_refresh_names_its_trigger(refresh_text, trigger):
    assert re.search(trigger, refresh_text), (
        f"surface-bundle.md's 'Refreshing it after a code change' section does not name the trigger "
        f"{trigger!r}"
    )


def test_refreshed_entry_carries_the_signature(refresh_text):
    assert re.search(SIGNATURE, refresh_text), (
        "surface-bundle.md's refreshed entries do not carry the changed signatures"
    )


def test_refreshed_entry_holds_no_function_body(refresh_text, sentence_matches):
    assert sentence_matches(refresh_text, NEGATION, BODY), (
        "surface-bundle.md's 'Refreshing it after a code change' section does not keep function bodies "
        "out of a refreshed entry"
    )


def test_run_tests_refreshes_the_bundle_after_a_code_dispatch(run_tests_process_units, unit_matches):
    assert unit_matches(run_tests_process_units, REFRESH, BUNDLE), (
        "run-tests' Process has no step refreshing the bundle before a test-author dispatch that "
        "follows a CODE dispatch"
    )


def test_ship_refreshes_the_bundle(ship_process_units, unit_matches):
    assert unit_matches(ship_process_units, REFRESH, BUNDLE), (
        "ship's Process has no step refreshing the bundle before a test-author dispatch that follows "
        "a fix wave"
    )
