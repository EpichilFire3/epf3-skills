"""A deploy stop on the epic orchestrator's merge, under one-shot.

Expected values come from spec two-level-orchestration, Failure 33, and ticket TLO-06 criterion 3
and its What to build. The epic orchestrator's `/ship <n>` still stops at a deploy stop and reports
`ready, awaiting review`; passing it stays with the user. The ticket is then treated like a held
ticket: under one-shot its dependents are skipped and the run carries on with the rest.
"""

BUILD = "stage 4: build"
REPORT = "stage 5: report and end"

DEPLOY_STOP = r"\bdeploy[- ]stops?\b"
HELD = r"\bheld\b|\bholds?\b"
CARRIES_ON = (
    r"\bcarr(?:y|ies) on\b|\bcontinues?\b|\bthe rest\b|\bother tickets\b|\bgoes on\b"
)


def test_deploy_stop_comes_from_the_epic_orchestrators_ship(build_unit_with):
    assert build_unit_with(DEPLOY_STOP, r"/ship\b")


def test_deploy_stop_holds_the_ticket(build_unit_with):
    assert build_unit_with(DEPLOY_STOP, HELD)


def test_deploy_stop_skips_the_dependents(build_unit_with):
    assert build_unit_with(DEPLOY_STOP, r"\bdependents?\b", r"\bskip")


def test_run_carries_on_after_a_deploy_stop(build_unit_with):
    assert build_unit_with(DEPLOY_STOP, CARRIES_ON)


def test_deploy_stop_reports_ready_awaiting_review(sections_text):
    assert "ready, awaiting review" in sections_text(BUILD, REPORT)


def test_passing_a_deploy_stop_stays_with_the_user(unit_with_in):
    assert unit_with_in([BUILD, REPORT], DEPLOY_STOP, r"\buser\b")
