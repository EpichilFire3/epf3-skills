"""The ticket orchestrator's time box per stage.

Ticket #183, acceptance criterion 1. The user's ruling, 2026-11-26: "a time box per stage, which on
expiry stops and reports where it is stuck". The ticket gives the defaults (implement 30 minutes,
implement-tests 20, run-tests 30, ship 45), measured from the stage's start in its ledger and
overridable by the dispatch. On expiry the orchestrator starts nothing new in that stage and reports
`stopped`, naming the stage, its ledger's last line and anything still running.

The seam is the body of agents/ticket-orchestrator.md, Markdown read as instructions. The tests do
not depend on which heading holds the text. Text is whitespace-collapsed; "in one sentence" means no
`.`, `!` or `?` followed by whitespace falls between the phrases.
"""

import pytest

TIME_BOX = r"(?i)\btime[- ]?box(es|ed)?\b"
EXPIRY = (
    r"(?i)(\bexpir\w*|\belapse\w*|\bruns? out\b|\bpast (the|its|a) (\w+ )?end\b"
    r"|\bbox (ends|is up|is over)\b)"
)
STOPPED = r"(?i)\bstopped\b"
REPORTING = r"(?i)\b(report\w*|status|referral)\b"
MINUTES = r"(?i)\bmin"


@pytest.mark.parametrize(
    "stage_and_minutes",
    [
        pytest.param(
            r"(?i)(\bimplement\b(?!-)[^0-9]{0,20}\b30\b|\b30\s*min\w*\s+(for|per)\s+implement\b(?!-))",
            id="implement",
        ),
        pytest.param(
            r"(?i)(\bimplement-tests\b[^0-9]{0,20}\b20\b|\b20\s*min\w*\s+(for|per)\s+implement-tests\b)",
            id="implement_tests",
        ),
        pytest.param(
            r"(?i)(\brun-tests\b[^0-9]{0,20}\b30\b|\b30\s*min\w*\s+(for|per)\s+run-tests\b)",
            id="run_tests",
        ),
        pytest.param(
            r"(?i)(\bship\b(?!-)[^0-9]{0,20}\b45\b|\b45\s*min\w*\s+(for|per)\s+ship\b(?!-))",
            id="ship",
        ),
    ],
)
def test_time_box_gives_each_stage_its_default_minutes(
    orchestrator_text, has_sentence_with, stage_and_minutes
):
    assert has_sentence_with(orchestrator_text, TIME_BOX, MINUTES, stage_and_minutes), (
        f"no sentence gives the time box in minutes matching {stage_and_minutes}"
    )


def test_time_box_is_overridable_by_the_dispatch(orchestrator_text, has_sentence_with):
    assert has_sentence_with(
        orchestrator_text, r"(?i)\boverrid\w*", r"(?i)\bdispatch\w*"
    ), "no sentence says the dispatch can override the time box"


def test_time_box_is_measured_from_the_stage_start_in_its_ledger(
    orchestrator_text, has_sentence_with
):
    assert has_sentence_with(
        orchestrator_text, r"(?i)\bmeasur\w*", r"(?i)\bstart\w*", r"(?i)\bledger\b"
    ), "no sentence measures the time box from the stage's start in its ledger"


def test_expiry_starts_nothing_new_in_the_stage(orchestrator_text, has_sentence_with):
    assert has_sentence_with(
        orchestrator_text,
        EXPIRY,
        r"(?i)\b(nothing|never|not|no)\b",
        r"(?i)\bnew\b",
        r"(?i)\bstart\w*",
    ), "no sentence says that on expiry the orchestrator starts nothing new"


def test_expiry_reports_stopped(orchestrator_text, has_sentence_with):
    assert has_sentence_with(orchestrator_text, EXPIRY, STOPPED, REPORTING), (
        "no sentence says that on expiry the orchestrator reports `stopped`"
    )


@pytest.mark.parametrize(
    "named",
    [
        pytest.param(r"(?i)\bstage\b", id="stage"),
        pytest.param(r"(?i)\blast line\b", id="ledger_last_line"),
        pytest.param(r"(?i)\bstill running\b", id="still_running"),
    ],
)
def test_expiry_stop_names(orchestrator_text, has_sentence_with, named):
    assert has_sentence_with(orchestrator_text, EXPIRY, STOPPED, named), (
        f"no sentence has the expiry stop name {named}"
    )
