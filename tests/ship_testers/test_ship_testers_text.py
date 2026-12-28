"""When ship runs testers, how many, what the checker drops and where the findings go.

Expected values come from spec upstream-adoption, Behaviour 46 to 49 and Failure 57, 59 and 66, and ticket
#219, criteria 1 to 4, 7 and 8. The two `not run` lines are quoted by the spec and asserted as written;
everything else is found by the words the spec uses. Seams: skills/ship/testers.md, every Markdown file
under skills/ship/, and agents/ui-tester.md. A unit is one paragraph, list item, table row or fenced block.
"""

import pytest

TESTER = r"\btesters?\b"
NEGATION = r"\b(?:no|not|never|nor|none|nothing|without|cannot)\b|n't\b"

# `Shot` is the finding block's screenshot field, matched by case so the `shot <label>` action does not count.
SCREENSHOT = r"\bscreenshots?\b|(?-i:\bShot\b)"

# A failed tester: an error, or no result.
FAILED = (
    r"\bfail|\berror|\bcrash|\b(?:dies|died)\b"
    r"|\bno (?:result|report|answer|reply|output)\b"
    r"|\b(?:returns?|reports?|answers?|gives?|comes? back with) (?:nothing|no)\b"
    r"|\bnothing (?:comes )?back\b"
    r"|\bwithout (?:a |any )?(?:result|report|answer|reply|output)\b"
)

# A timed-out tester: a time limit passed.
TIMED_OUT = (
    r"\btime[sd]?[- ]?out|\btime (?:limit|cap|budget)\b|\bdeadline\b|\btoo long\b|\bstill running\b"
    r"|\b(?:\d+|one|two|three|five|ten|fifteen|twenty|thirty|sixty|an?)[- ]?(?:seconds?|secs?|min(?:ute)?s?|hours?)\b"
)

PERSONAS = [
    pytest.param([r"\bfirst[- ]timer\b"], id="first_timer"),
    pytest.param([r"\bodd\b", r"\blong\b"], id="odd_or_very_long_input"),
    pytest.param([r"\bback\b", r"\breload", r"\bdouble[- ]click"], id="back_reload_double_click"),
]

LEFT_ALONE = [
    pytest.param(r"\bmerge\b", id="merge"),
    pytest.param(r"\bfix waves?\b", id="fix_wave"),
    pytest.param(r"\btickets?\b", id="ticket"),
]


def test_ship_runs_testers_after_the_visual_audit(ship_units, unit_matches):
    assert unit_matches(ship_units, TESTER, r"\bafter\b", r"\baudit\b")


def test_ship_runs_testers_beside_the_reviewers(ship_units, unit_matches):
    assert unit_matches(
        ship_units, TESTER, r"\breviewers?\b", r"\b(?:beside|alongside|same time|same message|together|parallel)\b"
    )


def test_ship_never_reruns_testers_after_a_fix_wave(ship_units, unit_matches):
    assert unit_matches(ship_units, TESTER, r"\bfix waves?\b", r"\b(?:once|again|rerun)\b", NEGATION)


def test_no_command_starts_the_testers_alone(ship_units, unit_matches):
    assert unit_matches(ship_units, TESTER, r"\bcommand\b|\balone\b|\bon their own\b", r"\bstarts?\b|\bruns?\b", NEGATION)


def test_change_to_an_existing_screen_gets_one_tester(testers_units, unit_matches):
    assert unit_matches(testers_units, r"\bexisting\b", r"\b(?:one|1)\b")


def test_new_screen_or_flow_gets_three_testers(testers_units, unit_matches):
    assert unit_matches(testers_units, r"\bnew\b", r"\b(?:screen|flow)\b", r"\b(?:three|3)\b")


@pytest.mark.parametrize("persona", PERSONAS)
def test_ship_names_each_tester_persona(role_units, unit_matches, persona):
    assert unit_matches(role_units, *persona)


def test_testers_visit_the_screens_the_screens_table_gives(testers_units, unit_matches):
    assert unit_matches(testers_units, r"(?-i:\bScreens\b)", r"\b(?:table|rows?)\b", r"\b(?:diff|change[sd]?|touch\w*)\b")


def test_testers_share_one_browser(testers_units, unit_matches):
    assert unit_matches(testers_units, r"\b(?:one|single|same) browser\b")


def test_checker_repeats_each_finding_from_a_fresh_page(role_units, unit_matches):
    assert unit_matches(role_units, r"\bfresh page\b", r"\brepeat|\bagain\b")


def test_disproved_finding_is_not_reported(role_units, unit_matches):
    assert unit_matches(role_units, r"\bdisprove", r"\bdrop|\bonly\b|\bsurviv|\bleft out\b|\bnot reported\b|\bremove")


def test_findings_go_under_the_visual_line_as_broke_or_confusing(ship_units, unit_matches):
    assert unit_matches(ship_units, r"(?-i:\bVisual\b)", r"\bbroke\b", r"\bconfusing\b")


def test_each_finding_has_steps_and_a_screenshot(role_units, unit_matches):
    assert unit_matches(role_units, r"\bsteps\b", SCREENSHOT)


@pytest.mark.parametrize("left_alone", LEFT_ALONE)
def test_findings_leave_merge_waves_and_tickets_alone(testers_units, unit_matches, left_alone):
    assert unit_matches(testers_units, left_alone, NEGATION)


def test_user_picks_the_findings_that_go_to_diagnose(testers_units, unit_matches):
    assert unit_matches(testers_units, r"/diagnose\b", r"\buser\b")


def test_failed_or_timed_out_tester_reads_not_run(testers_units, unit_matches):
    assert unit_matches(testers_units, r"not run: <reason>", FAILED, TIMED_OUT)


def test_failed_tester_does_not_hold_the_ticket(testers_units, unit_matches):
    assert unit_matches(testers_units, r"\bnot run\b", r"\b(?:holds?|held)\b", NEGATION)


def test_no_screens_row_reads_not_run(testers_units, unit_matches):
    assert unit_matches(testers_units, r"(?-i:not run: no Screens row for this change)")


def test_no_preview_command_gets_no_testers(ship_units, unit_matches):
    assert unit_matches(ship_units, TESTER, r"\b(?:no|without an?) `?Preview command\b")
