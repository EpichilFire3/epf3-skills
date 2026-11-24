"""Without a recorded green ship runs the radius and the wide run when due; after a fix wave the radius of
the reviewed head to HEAD; before the merge a green wide run covers the head, and a red one runs again.

Expected values come from spec rerun-radius, Behaviour 18 ("Otherwise it runs the radius of the
ticket's diff against the target, then the wide run when due. After a fix wave, the re-check is the
radius run of the reviewed head to the current head, then the wide run when due. Before the merge, the
head that merges has a green wide run covering it, run then if none exists."), Behaviour 20 (the wide
run is due when anything other than tests and fixtures inside test files changed since the last green
wide run on record), data flow "A pipeline ticket" step 4 ("After a fix wave it runs the radius of the
reviewed head to HEAD, then the wide run if the wave changed a non-test file"), Behaviour 57 and the
epic fold-in ("ship must run that wide run again before the merge, not reuse the recorded red (a
recorded green is reused)"), and ticket RR-08 criteria 2 and 3.

Seams: skills/ship/SKILL.md, Process step 5 sub-item "Otherwise the radius run of the ticket's diff
against the target, then the wide run when due."; step 8's bullet "Re-check."; and the merge path:
step 5, steps 9, 11 and 12, and skills/ship/checks.md "Before the merge". Whether the wide run is due
is answered by `suite-history.py covers [--at REV]`, which prints `yes  <recorded line>` or `no`
(bundle, Signatures).
"""

RADIUS = r"\bradius\b"
TARGET = r"\btarget\b|--base\b"
WIDE_RUN = r"\bwide[- ]runs?\b"
DUE = r"\bdue\b|suite-history(\.py)?\s+covers\b"
REVIEWED = r"\breviewed\b"
# HEAD in capitals, so the "head" of "reviewed head" does not count as the current head.
HEAD = r"(?-i:\bHEAD\b)|\bcurrent head\b"
# The wide run is conditional: left out when not due, as after a wave confined to test files.
CONDITIONAL = (
    r"\bwhen (it is )?due\b|\bif (it is )?due\b|\bonly when\b|\bunless\b|\bnot due\b|\bno wide run\b"
    r"|suite-history(\.py)?\s+covers\b|\bcovers\b|\bnon-test\b|\btests? (files? )?only\b"
    r"|\bonly (the )?tests?\b|\bconfined to\b"
)
# The wave made the wide run due: a source module or any other non-test file changed.
MADE_DUE = (
    r"\bdue\b|suite-history(\.py)?\s+covers\b|\bnon-test\b|\bsource\b|\bnot confined\b"
    r"|\boutside (the )?tests?\b"
)
RADIUS_THEN_WIDE = (
    r"\bradius\b.*\b(then|after|followed by|next)\b.*\bwide[- ]runs?\b"
    r"|\bwide[- ]runs?\b.*\b(after|follows)\b.*\bradius\b"
)
GREEN = r"\bgreen\b"
COVERING = r"\bcover(s|ed|ing)?\b"
MERGES = r"\bmerg\w*|\bhead\b"
NONE_COVERS = r"\bif none\b|\bwhen none\b|\bnone\b|\botherwise\b|\bno\b|\bnot\b|\bmissing\b|\bunless\b"
RUNS = r"\bruns?\b"
RED = r"\bred\b|\bpre-existing\b"
AGAIN = (
    r"\bagain\b|\bre-?runs?\b|\bnot reus\w*|\bnever reus\w*|\bno reuse\b|\bdoes not stand\b"
    r"|\bnot (be )?reused\b"
)


def test_without_a_recorded_green_ship_runs_the_radius_of_the_ticket_diff_against_the_target(
    otherwise_units, unit_matches
):
    assert unit_matches(otherwise_units, RADIUS, TARGET), (
        "step 5's 'Otherwise' sub-item does not run the radius of the ticket's diff against the target"
    )


def test_without_a_recorded_green_the_wide_run_follows_when_due(otherwise_units, unit_matches):
    assert unit_matches(otherwise_units, WIDE_RUN, DUE), (
        "step 5's 'Otherwise' sub-item does not follow the radius run with the wide run when due"
    )


def test_recheck_runs_the_radius_from_the_reviewed_head_to_head(recheck_units, unit_matches):
    assert unit_matches(recheck_units, RADIUS, REVIEWED, HEAD), (
        "step 8's Re-check. bullet does not run the radius of the reviewed head to HEAD"
    )


def test_recheck_leaves_the_wide_run_out_when_it_is_not_due(recheck_units, unit_matches):
    assert unit_matches(recheck_units, WIDE_RUN, CONDITIONAL), (
        "step 8's Re-check. bullet runs the wide run with no condition, so a test-only wave still gets one"
    )


def test_recheck_runs_the_wide_run_when_the_wave_made_it_due(recheck_units, unit_matches):
    assert unit_matches(recheck_units, WIDE_RUN, MADE_DUE), (
        "step 8's Re-check. bullet never runs the wide run after a wave that changed a source module"
    )


def test_recheck_runs_the_wide_run_after_the_radius_run(recheck_units, unit_matches):
    assert unit_matches(recheck_units, RADIUS_THEN_WIDE), (
        "step 8's Re-check. bullet does not run the wide run after the radius run"
    )


def test_head_that_merges_has_a_green_wide_run_covering_it(merge_path_units, unit_matches):
    assert unit_matches(merge_path_units, GREEN, WIDE_RUN, COVERING, MERGES), (
        "ship's merge path does not require a green wide run covering the head that merges"
    )


def test_head_that_merges_runs_the_wide_run_when_none_covers_it(merge_path_units, unit_matches):
    assert unit_matches(merge_path_units, WIDE_RUN, COVERING, NONE_COVERS, RUNS), (
        "ship's merge path does not run the wide run when no green wide run covers the head"
    )


def test_recorded_red_wide_run_runs_again_before_the_merge(merge_path_units, unit_matches):
    assert unit_matches(merge_path_units, RED, WIDE_RUN, AGAIN), (
        "ship's merge path does not run a wide run recorded red (pre-existing failures) again before the "
        "merge, so the recorded red would be reused"
    )
