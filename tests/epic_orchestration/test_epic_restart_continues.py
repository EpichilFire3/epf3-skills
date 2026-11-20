"""An `/implement epic <e>` run continuing after a restart.

Seam: skills/implement/SKILL.md, section "Epic orchestration", its restart-resume paragraph (ledger,
Bundle). Spec two-level-orchestration, Behaviour 41: "After a restart, an epic run continues when the
user runs its command again: `/implement epic <e>` [...]. The epic orchestrator recomputes the wave
from the tickets' states on GitHub (`done`, `in-progress`, open blockers) and its decision ledger. It
re-dispatches one ticket orchestrator for each `in-progress` ticket that has not merged and that its
decision ledger does not record as stopped; each resumes from its stage ledgers (30). Under
`/implement epic <e>`, a ticket whose referral was still open is not re-dispatched: the epic
orchestrator rules on that referral or puts it to the user again, read from the stage ledger's stop,
and then resumes or re-dispatches it." Ticket TLO-08 criterion 2.
"""

import pytest

RESTART = r"\brestart"
REDISPATCH = r"\bre-?dispatch"
REFERRAL = r"\breferral"
NOT_REDISPATCHED = r"\b(not|never|no|instead of|rather than)\b[^.]*\bre-?dispatch"
RULE = r"\brul(e|es|ed|ing)\b"
# What the decision ledger records as stopped: the word, or the epic ledger's stop states.
STOPPED = r"\b(stopped|referred|deploy stop)\b"
# A ruling or the user's answer, then (or after it) the resume or re-dispatch, in one sentence.
RULING_THEN_RESUME = (
    r"\b(rul\w*|user)\b[^.]*\b(then|after|once|before)\b[^.]*\b(resum\w*|re-?dispatch\w*)"
)


def test_restarted_epic_run_continues_when_its_command_runs_again(epic_paragraph_with):
    assert epic_paragraph_with(RESTART, r"/implement epic\b", r"\bagain\b")


def test_restart_recomputes_the_wave(epic_paragraph_with):
    assert epic_paragraph_with(RESTART, r"\brecomput", r"\bwave\b")


@pytest.mark.parametrize(
    "source",
    [r"\bGitHub\b", r"\bdone\b", r"\bin-progress\b", r"\bblockers?\b", r"\b(decision|epic) ledger\b"],
    ids=["github", "done", "in_progress", "blockers", "decision_ledger"],
)
def test_restart_reads_each_wave_source(epic_paragraph_with, source):
    assert epic_paragraph_with(RESTART, r"\bwave\b", source)


def test_restart_redispatches_each_in_progress_unmerged_ticket(epic_paragraph_with):
    assert epic_paragraph_with(REDISPATCH, r"\bin-progress\b", r"\bmerg", r"\bticket[- ]orchestrator\b")


def test_restart_does_not_redispatch_a_ticket_recorded_as_stopped(epic_paragraph_with):
    assert epic_paragraph_with(REDISPATCH, r"\bin-progress\b", STOPPED, r"\bledger\b")


def test_redispatched_orchestrator_resumes_from_its_stage_ledgers(epic_paragraph_with):
    assert epic_paragraph_with(REDISPATCH, r"\bresum", r"\bstage ledgers?\b")


def test_ticket_with_an_open_referral_is_not_redispatched(epic_paragraph_with):
    assert epic_paragraph_with(REFERRAL, r"\bopen\b", NOT_REDISPATCHED)


def test_open_referral_is_ruled_on_or_put_to_the_user_again(epic_paragraph_with):
    assert epic_paragraph_with(REFERRAL, r"\bopen\b", RULE, r"\buser\b", r"\bagain\b")


def test_open_referral_is_read_from_the_stage_ledgers_stop(epic_paragraph_with):
    assert epic_paragraph_with(REFERRAL, r"\bstage ledger", r"\bstop\b")


def test_ruling_comes_before_resuming_the_referred_ticket(epic_paragraph_with):
    assert epic_paragraph_with(REFERRAL, r"\bopen\b", RULING_THEN_RESUME), (
        "the open referral is not ruled on or answered before its ticket resumes"
    )
