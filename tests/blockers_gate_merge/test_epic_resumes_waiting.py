"""The epic resumes a `waiting` orchestrator once its last blocker is done; the resume syncs first.

Expected values come from ticket #173, What to build "Epic orchestrator" ("when a blocker merges,
it resumes each orchestrator `waiting` on it once all of that ticket's blockers are `done`. The
resume runs `/ship <n> ready`: sync with the target first, then the checks, then review, so
reviewers see the diff on top of the merged blocker.") and the care point ("review runs only after
the ticket has synced with its merged blocker"), and acceptance criterion 5. Seams:
skills/implement/SKILL.md, section "Epic orchestration"; skills/ship/SKILL.md, section "Process",
whose review step is the unit holding `**Review.**`.
"""

import re

WAITING = r"\bwaiting\b"
RESUME = r"\bresum\w*"
BLOCKERS = r"\bblockers?\b"
DONE = r"\bdone\b"
ALL_BLOCKERS = (
    r"\ball\b[^.;]*\bblockers\b|\blast blocker\b|\bevery blocker\b"
    r"|\beach of (?:its|that ticket's|the ticket's) blockers\b"
)
SHIP_READY = r"/ship\s+\S+\s+ready\b"
SYNC_BEFORE_REVIEW = (
    r"\bsync\w*\b[^.]*\b(?:before|first|then)\b[^.]*\breview\w*"
    r"|\breview\w*\b[^.]*\b(?:after|only once|once)\b[^.]*\bsync\w*"
)
SYNC = re.compile(r"\bsync\w*", re.IGNORECASE)
REVIEW_STEP = re.compile(r"\*\*Review\.\*\*")


def test_epic_resumes_a_waiting_orchestrator_once_its_blockers_are_done(epic_units, unit_matches):
    assert unit_matches(epic_units, WAITING, RESUME, BLOCKERS, DONE), (
        "no unit of Epic orchestration resumes a `waiting` orchestrator once its blockers are done"
    )


def test_epic_resumes_only_once_all_of_the_tickets_blockers_are_done(epic_units, unit_matches):
    assert unit_matches(epic_units, WAITING, RESUME, ALL_BLOCKERS), (
        "the resume of a `waiting` orchestrator is not held until all of its blockers are done"
    )


def test_epic_resume_of_a_waiting_orchestrator_runs_ship_ready(epic_units, unit_matches):
    assert unit_matches(epic_units, WAITING, RESUME, SHIP_READY), (
        "the resume of a `waiting` orchestrator does not run `/ship <n> ready`"
    )


def test_epic_resume_syncs_with_the_target_before_review(epic_units, unit_matches):
    assert unit_matches(epic_units, RESUME, SYNC_BEFORE_REVIEW), (
        "no unit of Epic orchestration has the resume sync with the target before the review"
    )


def test_ship_process_syncs_before_the_review_step(ship_process_units):
    sync_at = [index for index, unit in enumerate(ship_process_units) if SYNC.search(unit)]
    review_at = [index for index, unit in enumerate(ship_process_units) if REVIEW_STEP.search(unit)]
    assert review_at, "ship's Process has no `**Review.**` step"
    assert sync_at and sync_at[0] < review_at[0], (
        f"ship's Process does not sync before its review step: sync units {sync_at}, review {review_at}"
    )
