"""Ship, and any orchestrator running it, adds no verification run the skill does not name.

Expected values come from ticket #184, criterion 1 ("Given `skills/ship/SKILL.md`, then it states that
ship and any orchestrator running it add no verification run the skill does not name, naming a suite
run on an intermediate commit and a coverage run to prove a criterion") and the ticket's What to build
("A criterion no named check shows is reported unverified, never proven by an extra run").

Seam: skills/ship/SKILL.md read as text, one plain unit at a time (conftest ship_units).
"""

NEGATOR = r"\b(no|not|never|nor|without|forbidden|forbids?|prohibit\w*|must not)\b|n't\b"


def test_ship_states_that_it_and_any_orchestrator_add_no_verification_run_the_skill_does_not_name(
    ship_units, unit_matches
):
    assert unit_matches(
        ship_units, r"\borchestrators?\b", r"\bverification runs?\b", NEGATOR, r"\bnames?\b|\bnamed\b|\bnaming\b"
    ), "ship's SKILL.md does not say ship and any orchestrator add no verification run the skill does not name"


def test_ship_names_a_suite_run_on_an_intermediate_commit_as_forbidden(ship_units, unit_matches):
    assert unit_matches(
        ship_units, r"\bintermediate commits?\b", r"\bsuite\b|\btest suite\b|\btests\b", r"\bruns?\b", NEGATOR
    ), "ship's SKILL.md does not forbid a suite run on an intermediate commit"


def test_ship_names_a_coverage_run_to_prove_a_criterion_as_forbidden(ship_units, unit_matches):
    assert unit_matches(
        ship_units, r"\bcoverage (run|command)s?\b", r"\bcriteri(on|a)\b", NEGATOR
    ), "ship's SKILL.md does not forbid a coverage run to prove a criterion"


def test_ship_reports_a_criterion_no_named_check_shows_as_unverified_never_proven_by_an_extra_run(
    ship_units, unit_matches
):
    assert unit_matches(
        ship_units, r"\bunverified\b", r"\bcriteri(on|a)\b", r"\bruns?\b", NEGATOR
    ), "ship's SKILL.md does not report a criterion no named check shows as unverified, never proven by a run"
