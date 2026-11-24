"""The ticket orchestrator's instructions: the body of agents/ticket-orchestrator.md.

Ticket TLO-02 criteria 2 to 6 are the behaviour of a live dispatch by Claude Code, which has no
seam in the repository's code. What the repository holds is the agent's instructions, under the
headings Inputs, How you run a stage, Gates and stops, Resume and Report. These tests assert that
the instructions state the behaviour of spec two-level-orchestration, Behaviour 7 and 13 to 17 and
Failure 28 and 32, in the spec's own vocabulary. Text is whitespace-collapsed first, so a phrase
matches wherever the wording wraps.
"""

import re

import pytest

PIPELINE_ROLES = ["implementer", "test-author", "test-triager", "ship-reviewer"]
SHIP_READY = r"/ship\s+\S+\s+ready\b"


@pytest.mark.parametrize(
    "heading",
    ["inputs", "how you run a stage", "gates and stops", "resume", "report"],
    ids=["inputs", "how_you_run_a_stage", "gates_and_stops", "resume", "report"],
)
def test_instructions_carry_the_named_section(orchestrator_headings, heading):
    assert heading in orchestrator_headings


def test_instructions_read_skills_from_the_installed_skill_files(orchestrator_text):
    assert ".claude/skills" in orchestrator_text


@pytest.mark.parametrize("role", PIPELINE_ROLES, ids=PIPELINE_ROLES)
def test_instructions_name_each_pipeline_role_dispatched(orchestrator_text, role):
    assert re.search(rf"\b{re.escape(role)}\b", orchestrator_text), f"{role} is not named"


def test_instructions_run_the_chain_to_ship_ready(orchestrator_text):
    assert re.search(SHIP_READY, orchestrator_text), "no `/ship <n> ready` step"


def test_instructions_forbid_merging_and_pushing(orchestrator_text):
    never_merges_or_pushes = r"\b(never|not|no)\b[^.]*\bmerg\w*[^.]*\bpush"

    assert re.search(never_merges_or_pushes, orchestrator_text, re.IGNORECASE), (
        "no sentence says the orchestrator never merges or pushes"
    )


def test_gates_and_stops_section_takes_the_recommendation(orchestrator_section):
    assert re.search(r"\brecommendation", orchestrator_section("gates and stops"), re.IGNORECASE)


@pytest.mark.parametrize(
    ("pattern", "flags"),
    [
        (r"\bblocked\b", re.IGNORECASE),
        (r"\bdivergence\b", re.IGNORECASE),
        (r"\bSPEC\b", 0),
        (r"\bheld\b", re.IGNORECASE),
        (r"\bdeni(al|ed)\b", re.IGNORECASE),
    ],
    ids=["implement_blocked", "implement_divergence", "run_tests_spec", "ship_held", "guard_denial"],
)
def test_gates_and_stops_section_names_each_stop(orchestrator_section, pattern, flags):
    assert re.search(pattern, orchestrator_section("gates and stops"), flags)


def test_instructions_quote_a_stop_verbatim(orchestrator_text):
    assert re.search(r"\bverbatim\b", orchestrator_text, re.IGNORECASE)


def test_instructions_make_no_second_attempt_by_another_route(orchestrator_text):
    assert re.search(r"second attempt|another route", orchestrator_text, re.IGNORECASE)


@pytest.mark.parametrize(
    "status",
    ["ready", "held", "blocked", "divergence", "stopped"],
    ids=["ready", "held", "blocked", "divergence", "stopped"],
)
def test_report_section_names_each_status(orchestrator_section, status):
    assert re.search(rf"\b{status}\b", orchestrator_section("report"))


def test_report_section_gives_one_line_per_stage(orchestrator_section):
    assert re.search(r"\b(per|each) stage\b", orchestrator_section("report"), re.IGNORECASE)


def test_report_section_lists_the_recommendations_taken(orchestrator_section):
    assert re.search(r"\brecommendation", orchestrator_section("report"), re.IGNORECASE)


def test_report_section_writes_the_referral_as_a_brainstorm_format_question(
    orchestrator_section,
):
    assert re.search(r"\bbrainstorm", orchestrator_section("report"), re.IGNORECASE)


def test_resume_section_continues_with_the_referral_answer(orchestrator_section):
    assert re.search(r"\banswer", orchestrator_section("resume"), re.IGNORECASE)


def test_resume_section_covers_a_moved_target(orchestrator_section):
    assert re.search(r"\bmoved\b", orchestrator_section("resume"), re.IGNORECASE)


def test_resume_section_runs_ship_ready_again(orchestrator_section):
    assert re.search(SHIP_READY, orchestrator_section("resume")), "Resume has no `/ship <n> ready`"


def test_how_you_run_a_stage_names_every_file_it_writes_for_its_ticket_and_never_another_runs(
    orchestrator_section, has_sentence_with
):
    """Spec rerun-radius Addendum 4, behaviour 53: a file the orchestrator writes to run a skill's
    command has a path named for its ticket and is never one another run can write."""
    stage = orchestrator_section("how you run a stage")

    assert has_sentence_with(
        stage, r"(?i)\b(file|path|copy)\b", r"(?i)\bnamed (for|after|by|with)\b[^.]*\bticket\b"
    ), "no sentence gives a file the orchestrator writes a path named for its ticket"
    assert has_sentence_with(
        stage, r"(?i)\b(never|not|no)\b", r"(?i)\banother (run|orchestrator|ticket)\b", r"(?i)\bwrit\w*"
    ), "no sentence says no other run can write that file"


def test_instructions_run_the_breaker_on_a_moved_target_rerun(orchestrator_text):
    assert re.search(r"\bbreaker\b", orchestrator_text, re.IGNORECASE)
