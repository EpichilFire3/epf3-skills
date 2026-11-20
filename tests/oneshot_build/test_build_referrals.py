"""A referral the epic orchestrator does not rule on, under one-shot.

Expected values come from spec two-level-orchestration, Failure 31 and data flow "A referral" step
3, and ticket TLO-06 criterion 2. Under one-shot, a referral the epic orchestrator does not rule on
itself follows one-shot's existing stop table ("| Outcome | In a run |"): the ticket is held with
its reasons verbatim and its dependents are skipped, and the run ledger records it held. One-shot
never puts a referral to the user.
"""

import re

HELD = r"\bheld\b|\bholds?\b"
NOT_TO_USER = r"\b(never|not|no|nothing|without)\b[^.]*\b(user|asks?|asking)\b"


def test_build_stage_has_the_stop_table(build_raw):
    assert re.search(r"^\|\s*Outcome\s*\|\s*In a run\s*\|", build_raw, re.MULTILINE), (
        "no `| Outcome | In a run |` stop table in the build stage"
    )


def test_unruled_referral_holds_the_ticket(build_unit_with):
    assert build_unit_with(r"\breferral", HELD)


def test_unruled_referral_is_one_the_epic_orchestrator_does_not_rule_on(build_unit_with):
    assert build_unit_with(r"\breferral", r"\brul(e|es|ed|ing)\b")


def test_held_ticket_keeps_its_reasons_verbatim(build_unit_with):
    assert build_unit_with(HELD, r"\bverbatim\b")


def test_unruled_referral_skips_the_dependents(build_unit_with):
    assert build_unit_with(r"\breferral", r"\bdependents?\b", r"\bskip")


def test_one_shot_never_puts_a_referral_to_the_user(build_unit_with):
    assert build_unit_with(r"\breferral", NOT_TO_USER)


def test_run_ledger_records_held_tickets(unit_with_in):
    assert unit_with_in(["stage 4: build", "ledger"], r"\bheld\b"), (
        "neither the build stage nor the ledger section records a held ticket"
    )
