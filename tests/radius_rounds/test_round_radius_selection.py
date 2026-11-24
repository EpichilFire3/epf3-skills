"""What each round's radius run selects, and that it runs serially.

Expected values come from spec rerun-radius, Behaviour 12 (every radius run after the first includes
the previous round's failing set), Behaviour 14 (a radius run is serial) and Behaviour 17 (round 1
runs the radius of the ticket's diff against the integration branch plus the tests cited on the
matrix's `existing` rows; a later round runs the radius of the previous round's head to the current
head plus the failing set), and ticket RR-06 criterion 1.

The seam is the "The radius run." paragraph of skills/run-tests/SKILL.md, Process step 4 "Run". The
selector takes the failing set as `--failing` (bundle, Signatures).
"""

RADIUS = "The radius run"

INTEGRATION_BRANCH = r"\bintegration branch\b"
EXISTING = r"`existing`|\bexisting\s+rows?\b"
CITED = r"\bcite[ds]?\b"
PREVIOUS_HEAD = r"\b(previous|prior|last|earlier) round'?s head\b|\bhead of the (previous|prior|last|earlier) round\b"
FAILING_SET = r"\bfailing set\b"
FAILING_FLAG = r"--failing\b"
SERIAL = r"\bserial\w*"


def test_round_one_radius_runs_the_ticket_diff_against_the_integration_branch(run_paragraph, unit_matches):
    paragraph = run_paragraph(RADIUS)

    assert unit_matches([paragraph], INTEGRATION_BRANCH), (
        f"the radius-run paragraph does not base round 1 on the integration branch: {paragraph!r}"
    )


def test_round_one_radius_adds_the_tests_cited_on_existing_rows(run_paragraph, unit_matches):
    paragraph = run_paragraph(RADIUS)

    assert unit_matches([paragraph], EXISTING, CITED), (
        f"the radius-run paragraph does not add the tests cited on `existing` rows: {paragraph!r}"
    )


def test_later_round_radius_runs_from_the_previous_round_head(run_paragraph, unit_matches):
    paragraph = run_paragraph(RADIUS)

    assert unit_matches([paragraph], PREVIOUS_HEAD), (
        f"the radius-run paragraph does not run a later round from the previous round's head: {paragraph!r}"
    )


def test_later_round_radius_adds_the_failing_set_with_the_failing_flag(run_paragraph, unit_matches):
    paragraph = run_paragraph(RADIUS)

    assert unit_matches([paragraph], FAILING_SET, FAILING_FLAG), (
        f"the radius-run paragraph does not pass the previous round's failing set as --failing: {paragraph!r}"
    )


def test_radius_run_is_serial(run_paragraph, unit_matches):
    paragraph = run_paragraph(RADIUS)

    assert unit_matches([paragraph], SERIAL), f"the radius-run paragraph does not run the radius serially: {paragraph!r}"
