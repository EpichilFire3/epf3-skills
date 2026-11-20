"""A re-dispatched ticket orchestrator resumes from the stage ledgers: the Resume section of
agents/ticket-orchestrator.md.

Spec two-level-orchestration, Failure 30: "A ticket orchestrator that dies (a restart, a crash, a
pause) is re-dispatched fresh by the epic orchestrator when recover runs (24). The new one resumes
from the stage ledgers; no stage that finished is run again." Data flow, Recover after a restart,
step 3: "it reads the stage ledgers and resumes at the first unfinished stage." Ticket TLO-04
criterion 4: an orchestrator whose implement stage finished resumes at implement-tests, the first
unfinished stage.

The bundle names the agent definition's Resume section as the seam, text only (ledger, Rulings).
Text is whitespace-collapsed first, so a phrase matches wherever the wording wraps.
"""

import re

# One sentence holding "finished", a rerun word and a negation, in any order.
NO_FINISHED_STAGE_AGAIN = (
    r"(?=[^.]*\bfinished\b)(?=[^.]*\b(again|re-?run|re-?runs)\b)(?=[^.]*\b(no|not|never|without)\b)[^.]+"
)
FIRST_UNFINISHED_STAGE = r"\bfirst\b[^.]*\b(unfinished|not (yet )?finished)\b"


def test_resume_section_covers_a_re_dispatched_orchestrator(orchestrator_section):
    assert re.search(r"\bre-?dispatch", orchestrator_section("resume"), re.IGNORECASE)


def test_resume_section_reads_the_stage_ledgers(orchestrator_section):
    assert re.search(r"\bledgers?\b", orchestrator_section("resume"), re.IGNORECASE)


def test_resume_section_resumes_at_the_first_unfinished_stage(orchestrator_section):
    assert re.search(FIRST_UNFINISHED_STAGE, orchestrator_section("resume"), re.IGNORECASE), (
        "Resume does not say it starts at the first unfinished stage"
    )


def test_resume_section_runs_no_finished_stage_again(orchestrator_section):
    assert re.search(NO_FINISHED_STAGE_AGAIN, orchestrator_section("resume"), re.IGNORECASE), (
        "no sentence in Resume says a finished stage is not run again"
    )
