"""One-shot's design stage follows brainstorm's auto mode by reference.

Expected values come from spec brainstorm-autopilot, Behaviour 25-27, its technical constraint "The
auto mode rules exist in exactly one place, brainstorm", and ticket BA-01 criteria 7 and 9. The
design stage names brainstorm's auto mode and states none of its rules ("Questions are for humans"
does not appear in it); its rounds are written to the ledger only, never shown in chat, and the user
sees only the run's final summary. It keeps only the rules that belong to a run: missing credentials
(the option that works with the keys present, else a seam with a stub behind it and `Needs: <KEY>`,
keys declared with `--keys` counting as present); the run's own greenlight (anything under `## Open`
resolved per brainstorm's Ending it, `Status:` set to `greenlit`, `Greenlit by: one-shot run <slug>`
under it); and the scope brake, unchanged in effect: three rounds in a row that open more questions
than they settle move the outermost open branch to `## Out of scope` with the reason.

Seam: skills/one-shot/SKILL.md, section "Stage 1: design, brainstorm in auto mode".
"""

import pytest

# Markers of auto mode rules that live in brainstorm only: Behaviour 15 (the two suspensions),
# Behaviour 12 (Review first) and Behaviour 10 (pushback turned inward).
MOVED_RULE_MARKERS = [
    pytest.param(r"Questions are for humans", id="questions-are-for-humans"),
    pytest.param(r"Not autonomous", id="not-autonomous"),
    pytest.param(r"Review first", id="review-first"),
    pytest.param(r"\bpushback\b", id="pushback"),
]


def test_design_stage_names_brainstorms_auto_mode(design_units, matching):
    assert matching(design_units, r"\bbrainstorm", r"\bauto mode\b") != []


@pytest.mark.parametrize("marker", MOVED_RULE_MARKERS)
def test_design_stage_restates_no_auto_mode_rule(design_units, matching, marker):
    assert matching(design_units, marker) == []


# Facts first (Behaviour 9) and rounds without waiting, with the auto marker (Behaviours 11 and 14):
# each is a set of patterns that must all match one unit for the rule to be restated.
RESTATED_RULE_PATTERNS = [
    pytest.param(
        (r"\bfacts?\b|\blook(s|ed|ing)? (it |them |this |that )?up\b|\bExplore\b|\bresearch\b",),
        id="facts-first",
    ),
    pytest.param(
        (r"\brecommendation\b", r"\b(every|each|any) question\b"), id="recommendation-per-question"
    ),
    pytest.param(
        (r"\brounds?\b", r"\bwithout waiting\b|\b(not|never|n't) wait"), id="rounds-without-waiting"
    ),
    pytest.param((r"\[round <n>, auto\]",), id="auto-marker"),
]


@pytest.mark.parametrize("patterns", RESTATED_RULE_PATTERNS)
def test_design_stage_restates_no_facts_first_or_round_rule(design_units, matching, patterns):
    assert matching(design_units, *patterns) == []


def test_design_rounds_go_to_the_ledger_only(design_units, matching):
    assert matching(design_units, r"\brounds?\b", r"\bledger\b", r"\bonly\b") != []


def test_design_rounds_never_go_to_chat(design_units, matching):
    assert matching(design_units, r"\bchat\b", r"\b(never|not|no)\b|n't\b") != []


def test_design_stage_says_the_user_sees_the_final_summary(design_units, matching):
    assert matching(design_units, r"\bsummary\b") != []


def test_missing_credentials_counts_keys_declared_with_keys_flag(design_units, matching):
    assert matching(design_units, r"--keys", r"\bpresent\b") != []


def test_missing_credentials_records_needs_key(design_units, matching):
    assert matching(design_units, r"Needs: <KEY>") != []


def test_missing_credentials_designs_a_stub_behind_a_seam(design_units, matching):
    assert matching(design_units, r"\bstub\b", r"\bseam\b") != []


def test_run_greenlight_records_greenlit_by_one_shot_run(design_units, matching):
    assert matching(design_units, r"Greenlit by: one-shot run <slug>") != []


def test_run_greenlight_sets_status_greenlit(design_units, matching):
    assert matching(design_units, r"Status:", r"\bgreenlit\b") != []


def test_run_greenlight_resolves_open_per_ending_it(design_units, matching):
    assert matching(design_units, r"## Open\b", r"\bEnding it\b") != []


def test_scope_brake_trips_on_three_rounds_in_a_row(design_units, matching):
    assert matching(design_units, r"\bthree rounds in a row\b") != []


def test_scope_brake_counts_rounds_opening_more_than_they_settle(design_units, matching):
    assert matching(design_units, r"\bthree rounds\b", r"\bmore\b", r"\bsettle") != []


def test_scope_brake_moves_the_outermost_branch_to_out_of_scope(design_units, matching):
    assert matching(design_units, r"\boutermost\b", r"## Out of scope") != []
