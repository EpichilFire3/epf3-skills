"""Merging a `ready` ticket, the moved-target path and the deploy stop.

Expected values come from spec two-level-orchestration, Behaviour 6 and Failure 33, data flow "A
moved target at merge time", and ticket TLO-05 criteria 4 and 7. On a `ready` report the epic
checks whether the integration branch moved since the ticket went ready. Unmoved, it runs
`/ship <n>` with no word (merge, push, after-merge steps), one ticket at a time. Moved, it resumes
that ticket orchestrator, which runs `/ship <n> ready` again. A deploy stop reports
`ready, awaiting review`; passing it stays with the user, and the ticket is treated like a held
ticket whose blocker-dependents wait.
"""

import re

SHIP_READY = r"/ship\s+\S+\s+ready\b"


def test_ready_report_checks_whether_the_target_moved(epic_paragraph_with):
    assert epic_paragraph_with(r"\bready\b", r"\bmoved\b")


def test_unmoved_target_runs_ship(epic_paragraph_with):
    assert epic_paragraph_with(r"\b(unmoved|not moved)\b", r"/ship\b")


def test_unmoved_target_ship_takes_no_word(epic_text):
    assert re.search(r"\b(no|without a|without the) word\b", epic_text, re.IGNORECASE), (
        "the merge-time `/ship <n>` is not said to take no word"
    )


def test_moved_target_resumes_the_ticket_orchestrator(epic_paragraph_with):
    assert epic_paragraph_with(r"\bmoved\b", r"\bresum")


def test_resumed_orchestrator_runs_ship_ready_again(epic_text):
    assert re.search(SHIP_READY, epic_text), "no `/ship <n> ready` on the moved-target path"


def test_merges_run_one_ticket_at_a_time(epic_text):
    assert re.search(r"\bone\b[^.]*\bat a time\b", epic_text, re.IGNORECASE)


def test_ship_pushes_after_the_merge(epic_text):
    assert re.search(r"\bpush", epic_text, re.IGNORECASE)


def test_ship_runs_its_after_merge_cleanup(epic_text):
    assert re.search(r"\bafter-merge\b|\bclean", epic_text, re.IGNORECASE)


def test_deploy_stop_reports_ready_awaiting_review(epic_text):
    assert "ready, awaiting review" in epic_text


def test_passing_a_deploy_stop_stays_with_the_user(epic_paragraph_with):
    assert epic_paragraph_with(r"\bdeploy stop\b", r"\buser\b")


def test_a_deploy_stopped_ticket_is_treated_like_a_held_ticket(epic_paragraph_with):
    assert epic_paragraph_with(r"\bdeploy stop\b", r"\bheld\b")


def test_dependents_of_a_deploy_stopped_ticket_wait(epic_paragraph_with):
    assert epic_paragraph_with(r"\bdeploy stop\b", r"\bdependents?\b", r"\bwait")
