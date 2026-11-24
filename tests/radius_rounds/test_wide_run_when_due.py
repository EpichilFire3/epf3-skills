"""The wide run: once, only after a radius run with zero failures, only when due; and what green is.

Expected values come from spec rerun-radius, Behaviour 17 (only when the radius run has zero failures
and the wide run is due, the wide run once; green is the last round's radius run at zero failures
with a green wide run covering the tree) and Behaviour 20 (the wide run is due when anything other
than tests and fixtures inside test files changed since the last green wide run on record), data
flow "A pipeline ticket" step 3 (green: the implementer's wide run still covers the tree), and ticket
RR-06 criteria 1, 2 and 3.

The seam is skills/run-tests/SKILL.md, Process step 4 "Run", its "The wide run, when due." paragraph
and the step as a whole. Step 4 names `suite-history.py covers` (bundle, Signatures), the lookup that
answers whether a green wide run on record covers the tree.
"""

WIDE = "The wide run, when due"

ZERO_FAILURES = r"\bzero failures\b|\bno failures\b|\b0 failed\b|\bradius run (is |goes )?green\b|\bgreen radius run\b"
ONCE = r"\bonce\b"
COVERS = r"\bcovers\b"
HISTORY_SCRIPT = r"suite-history(\.py)?"
COVERING = r"\bcover(s|ed|ing)?\b"
NO_RUN = r"\bno wide run\b|\bnot run\b|\bskip\w*\b|\bno run\b|\bruns? nothing\b|\bdoes not run\b|\bnever runs?\b"
GREEN = r"\bgreen\b"
WIDE_WORD = r"\bwide run\b"


def test_wide_run_waits_for_a_radius_run_with_zero_failures(run_paragraph, unit_matches):
    paragraph = run_paragraph(WIDE)

    assert unit_matches([paragraph], ZERO_FAILURES), (
        f"the wide-run paragraph does not wait for a radius run with zero failures: {paragraph!r}"
    )


def test_wide_run_runs_once(run_paragraph, unit_matches):
    paragraph = run_paragraph(WIDE)

    assert unit_matches([paragraph], ONCE), f"the wide-run paragraph does not run the wide run once: {paragraph!r}"


def test_wide_run_due_is_decided_by_the_suite_history_covers_lookup(run_step_units, unit_matches):
    assert unit_matches(run_step_units, HISTORY_SCRIPT, COVERS, WIDE_WORD), (
        "step 4 never decides whether the wide run is due with `suite-history.py covers`"
    )


def test_wide_run_paragraph_skips_the_run_when_a_green_wide_run_covers_the_tree(run_paragraph, unit_matches):
    paragraph = run_paragraph(WIDE)

    assert unit_matches([paragraph], COVERING, NO_RUN), (
        f"the wide-run paragraph does not leave the wide run out when a green wide run covers the tree: {paragraph!r}"
    )


def test_green_is_a_zero_failure_radius_run_with_a_green_wide_run_covering_the_tree(run_step_units, unit_matches):
    assert unit_matches(run_step_units, GREEN, ZERO_FAILURES, WIDE_WORD, COVERING), (
        "step 4 never defines green as the last radius run at zero failures with a green wide run covering the tree"
    )
