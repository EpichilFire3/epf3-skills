"""The ticket orchestrator stops `waiting` after a green run-tests while a blocker is open.

Expected values come from ticket #173, What to build "Ticket orchestrator" ("after run-tests is
green, if any blocker is open and not `done`, it stops with a new status `waiting`, naming the
blockers, before ship. No ship-reviewer is dispatched and no review package is built.") and
"Epic orchestrator" ("The resume runs `/ship <n> ready`"), and acceptance criterion 4 ("The ticket
orchestrator's report gains status `waiting` with the open blockers, and it stops after a green
run-tests without dispatching a ship-reviewer while any blocker is open."). Seam:
agents/ticket-orchestrator.md, the body and its section "Report".
"""

SHIP_READY = r"/ship\s+\S+\s+ready\b"
WAITING = r"\bwaiting\b"
BLOCKERS = r"\bblockers?\b|#<b>"
OPEN = r"\bopen\b|\bnot `?done\b"
RUN_TESTS = r"\brun-tests\b"
NEGATION = r"\b(?:never|not|no)\b|n't\b|\bwithout\b"
REVIEW = r"\bship-reviewer\b|\breview package\b"


def test_report_section_names_the_waiting_status(orchestrator_report_units, unit_matches):
    assert unit_matches(orchestrator_report_units, WAITING), "the Report section has no `waiting` status"


def test_report_waiting_status_names_the_blockers(orchestrator_report_units, unit_matches):
    assert unit_matches(orchestrator_report_units, WAITING, BLOCKERS), (
        "the Report's `waiting` status does not name the blockers"
    )


def test_orchestrator_stops_waiting_after_run_tests_while_a_blocker_is_open(
    orchestrator_units, unit_matches
):
    assert unit_matches(orchestrator_units, WAITING, BLOCKERS, OPEN, RUN_TESTS), (
        "no unit stops the orchestrator `waiting` after run-tests while a blocker is open"
    )


def test_orchestrator_dispatches_no_ship_reviewer_while_a_blocker_is_open(
    orchestrator_units, unit_matches
):
    assert unit_matches(orchestrator_units, BLOCKERS, REVIEW, NEGATION), (
        "no unit rules out the ship-reviewer or the review package while a blocker is open"
    )


def test_orchestrator_resumed_from_waiting_runs_ship_ready(orchestrator_units, unit_matches):
    assert unit_matches(orchestrator_units, WAITING, r"\bresum\w*", SHIP_READY), (
        "no unit ties a resume from `waiting` to `/ship <n> ready`"
    )
