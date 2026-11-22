"""Ship's resume reuses every check already passed and runs the checks over new commits only.

Expected values come from spec rerun-radius, Behaviour 27: "Ship resumes from its ledger and reuses
every check already passed on unchanged commits or trees. Hooks, commit messages, format, lint, type
checks, the per-commit type check of a series and the code sensors run only over commits added
since. Its review covers only the change since the reviewed head, as its resume already does. The
same reuse applies to every other ship resume (a resolved hold, a ready stop with a new commit)."
Ticket RR-10 adds the return from run-tests, and criterion 1. The ledger line `Checks passed: <head>`
is published by resume.md and SKILL.md step 5 (ledger, Bundle, Published formats).

Seams: skills/ship/resume.md, its "Reuse on resume." block and the whole file; skills/ship/SKILL.md,
Process step "Verify, fresh.".
"""

import pytest

REUSE = r"\breus\w*"
PASSED = r"\bpass(ed|es|ing)?\b"
UNCHANGED = r"\bunchanged\b|\bnot changed\b|\bsame (commits?|trees?)\b"
ONLY = r"\bonly\b"
SINCE = r"\bsince\b|<H>\.\.HEAD|\bnew commits?\b|\badded\b"
# A unit about the checks, not the review sentence ("covers only the change since the reviewed head").
CHECK_WORD = r"\bchecks?\b|\bhooks?\b|\blint\b|\bsensors?\b"
REVIEW = r"\bre-?review\w*|\breview\w*"
REVIEWED_HEAD = r"\breviewed\b"
CHECKS_PASSED = r"Checks passed:"

CHECKS = [
    pytest.param(r"\bhooks?\b", id="hooks"),
    pytest.param(r"\bcommit messages?\b", id="commit_messages"),
    pytest.param(r"\bformat\b", id="format"),
    pytest.param(r"\blint\b", id="lint"),
    pytest.param(r"\btype[- ]checks?\b", id="type_check"),
    pytest.param(r"\bper-commit\b|\bstands? alone\b|\bseries\b", id="per_commit_check"),
    pytest.param(r"\bsensors?\b", id="code_sensors"),
]

STOPS = [
    pytest.param(r"\bhold\b|\bheld\b", id="resolved_hold"),
    pytest.param(r"\bready\b", id="ready_stop"),
    pytest.param(r"\brun-tests\b", id="return_from_run_tests"),
]


@pytest.mark.parametrize("check", CHECKS)
def test_resume_reuse_names_each_check(reuse_units, unit_matches, check):
    assert unit_matches(reuse_units, check), "the Reuse on resume block does not name this check"


def test_resume_reuse_runs_checks_only_over_commits_added_since_the_passed_head(reuse_units, unit_matches):
    assert unit_matches(reuse_units, CHECK_WORD, ONLY, SINCE), (
        "the Reuse on resume block does not run the checks only over the commits added since"
    )


def test_resume_reuses_only_checks_already_passed(reuse_units, unit_matches):
    assert unit_matches(reuse_units, REUSE, PASSED), (
        "the Reuse on resume block does not tie reuse to a check already passed"
    )


def test_resume_reuses_checks_on_unchanged_commits_or_trees(reuse_units, unit_matches):
    assert unit_matches(reuse_units, REUSE, UNCHANGED), (
        "the Reuse on resume block does not limit reuse to unchanged commits or trees"
    )


@pytest.mark.parametrize("stop", STOPS)
def test_resume_reuse_applies_to_each_kind_of_stop(reuse_units, unit_matches, stop):
    assert unit_matches(reuse_units, stop), (
        "the Reuse on resume block does not apply to this kind of resume"
    )


def test_resume_review_covers_the_change_since_the_reviewed_head(resume_units, unit_matches):
    assert unit_matches(resume_units, REVIEW, r"\bsince\b", REVIEWED_HEAD), (
        "resume.md does not review only the change since the reviewed head"
    )


def test_resume_names_the_checks_passed_line(resume_units, unit_matches):
    assert unit_matches(resume_units, CHECKS_PASSED, flags=0), (
        "resume.md does not name the `Checks passed: <head>` ledger line"
    )


def test_ship_verify_step_records_the_checks_passed_line(ship_verify_step_units, unit_matches):
    assert unit_matches(ship_verify_step_units, CHECKS_PASSED, flags=0), (
        "ship's Verify, fresh. step does not record the `Checks passed: <head>` ledger line"
    )
