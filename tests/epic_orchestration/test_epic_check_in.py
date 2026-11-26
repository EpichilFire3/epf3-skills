"""The epic orchestrator's recurring check-in, so a stalled ticket reaches the user.

Seam: skills/implement/SKILL.md, section "Epic orchestration", its check-in paragraph. Ticket #183,
acceptance criteria 3 and 4. The user's ruling, 2026-11-26: "a check-in by the epic orchestrator every
30 minutes, which reads the stage ledgers' last lines and reports stalls to the user. A hook if one can
fire on a timer, else an instruction." The epic orchestrator schedules the check-in with CronCreate at
the run's start and deletes it with CronDelete when the run ends. Each check-in reads the last line of
every live ticket's stage ledgers and reports each ticket whose last line has not changed since the
previous check-in or is older than its stage's time box. The text says why it is an instruction:
Claude Code fires hooks on events, never on a timer. Where CronCreate is unavailable, the same check
runs each time a report arrives.

Each test needs one paragraph of the section to match every pattern, whitespace collapsed.
"""

import pytest

CHECK_IN = r"\bcheck-?in\b"


def test_epic_orchestrator_schedules_a_recurring_30_minute_check_in(epic_paragraph_with):
    assert epic_paragraph_with(CHECK_IN, r"\bCronCreate\b", r"\b30[- ]?min", r"\brecurring\b")


def test_check_in_is_scheduled_at_the_runs_start(epic_paragraph_with):
    assert epic_paragraph_with(CHECK_IN, r"\bCronCreate\b", r"\bstart\b", r"\brun\b")


def test_check_in_is_deleted_with_cron_delete_when_the_run_ends(epic_paragraph_with):
    assert epic_paragraph_with(CHECK_IN, r"\bCronDelete\b", r"\bend", r"\brun\b")


def test_check_in_reads_the_last_line_of_each_live_tickets_stage_ledgers(epic_paragraph_with):
    assert epic_paragraph_with(
        CHECK_IN, r"\blast line\b", r"\blive\b", r"\bticket\b", r"\bstage ledgers?\b"
    )


@pytest.mark.parametrize(
    "stall",
    [
        pytest.param(
            r"\b(has not|hasn't|have not|not) (changed|moved)\b[^.]*\bprevious check-?in\b",
            id="last_line_unchanged_since_previous_check_in",
        ),
        pytest.param(
            r"\bolder than\b[^.]*\btime[- ]?box\b",
            id="last_line_older_than_stage_time_box",
        ),
    ],
)
def test_check_in_reports_each_stalled_ticket_to_the_user(epic_paragraph_with, stall):
    assert epic_paragraph_with(CHECK_IN, r"\breports?\b", r"\buser\b", r"\blast line\b", stall)


def test_check_in_is_an_instruction_because_no_hook_fires_on_a_timer(epic_paragraph_with):
    assert epic_paragraph_with(CHECK_IN, r"\binstruction\b", r"\bhooks?\b", r"\btimer\b")


def test_hooks_fire_on_events_never_on_a_timer(epic_paragraph_with):
    assert epic_paragraph_with(CHECK_IN, r"\bhooks?\b", r"\bevents?\b", r"\bnever\b", r"\btimer\b")


def test_check_in_falls_back_to_each_report_when_cron_create_is_unavailable(epic_paragraph_with):
    assert epic_paragraph_with(
        r"\bCronCreate\b",
        r"\b(unavailable|not available)\b",
        r"\b(each|every) time\b",
        r"\breport\b",
        r"\barriv\w*",
    )
