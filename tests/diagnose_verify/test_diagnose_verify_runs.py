"""diagnose verifies a fix with the radius run and the wide run once, never the full run.

Expected values come from spec rerun-radius, Behaviour 23 ("diagnose verifies a fix with the radius
run and the wide run once, and records the result"), the technical constraint that a full run MUST
NOT run for ticket work, not in diagnose, and ticket RR-07 criterion 1 ("its ledger shows a radius
block and one wide run, no full run").

Seams: skills/diagnose/SKILL.md, Process steps "Verify, here.", "Fix review." and "Commit.",
sections Ledger and Report; skills/diagnose/fixing.md, section "Applying it". The radius command is
`radius.py --base REV --head REV` (bundle, Signatures).
"""

import pytest

RADIUS_RUN = r"radius\.py|\bradius run\b"
WIDE_RUN = r"\bwide[- ]run\b"
ONCE = r"\bonce\b|\bone wide[- ]run\b"

PLACES = ["verify-step", "fix-review-step", "commit-step", "ledger", "report", "fixing-applying-it"]


def test_verify_step_runs_the_radius_run_of_the_fix(verify_step_units, unit_matches):
    assert unit_matches(verify_step_units, RADIUS_RUN), "diagnose's Verify step does not run the radius run"


def test_verify_step_runs_the_wide_run_once(verify_step_sentences, unit_matches):
    assert unit_matches(verify_step_sentences, WIDE_RUN, ONCE), "diagnose's Verify step does not run the wide run once"


@pytest.mark.parametrize("place", PLACES, ids=PLACES)
def test_diagnose_names_no_full_run(place, diagnose_place_sentences, unexcused_full_runs):
    sentences = diagnose_place_sentences(place)
    assert sentences != [], f"diagnose has no {place} to read"

    assert unexcused_full_runs(sentences) == [], f"diagnose's {place} still runs or records a full run"
