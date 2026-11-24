"""The implementer verifies with a radius run and one wide run, never a full run.

Expected values come from spec rerun-radius, Behaviour 16 ("The implementer verifies with the radius
run of the ticket's diff against the integration branch, then the wide run once at the end. In a
fix round it runs the tests the findings name plus the radius run of its own fix, and nothing
wider.") and Behaviour 10 ("'All' means the wide run. The full run is never selected by a radius
rule."), the technical constraint that a full run MUST NOT run for ticket work, not in the
implementer, and ticket RR-05 criteria 1, 2 and 4.

Seams: skills/implement/worker.md, sections Process (step "Verify."), Ledger and Report, and
agents/implementer.md, section Report. The radius command is
`radius.py --base REV --head REV` and the record with a tree is
`suite-history.py record ... --kind radius|wide|full --outcome green|red` (bundle, Signatures).
"""

import re

import pytest

RADIUS_COMMAND = r"radius\.py\b.*--base\s+\S+.*--head\b"
WIDE_RUN = r"\bwide[- ]run\b"
FULL_RUN = r"\bfull[- ](run|suite)s?\b"
WIDE_OR_FULL = WIDE_RUN + "|" + FULL_RUN
ONCE_AT_THE_END = r"\bonce\b|\bat the end\b|\blast\b|\bfinal\b|\bone wide[- ]run\b"


def test_verify_step_runs_the_radius_selector_on_the_ticket_diff(verify_step_sentences, any_matches):
    assert any_matches(verify_step_sentences, r"\bradius\b", r"\bdiff\b|--base|\bbase\b|\bchanges?\b"), (
        "the worker's Verify step does not run the radius run of the ticket's diff"
    )


def test_verify_step_takes_the_radius_base_from_the_integration_branch(
    verify_step_sentences, worker_process_sentences, any_matches
):
    integration_base = (
        r"\bintegration branch\b|merge-base|fork point|\b(ledger|header)\W+(\w+\W+)?base\b|\bBase:"
    )
    radius_sentences = verify_step_sentences + worker_process_sentences

    assert any_matches(radius_sentences, r"\bradius\b", integration_base), (
        "the worker's Verify step does not take the radius run's diff against the integration branch"
    )


def test_ledger_shows_the_radius_block(worker_ledger_units, worker_process_sentences, any_matches):
    in_ledger_section = any_matches(worker_ledger_units, r"\bradius\b")
    pasted_by_a_step = any_matches(worker_process_sentences, r"\bradius block\b", r"\bledger\b")

    assert in_ledger_section or pasted_by_a_step, "the worker's ledger does not hold the radius block"


def test_ledger_shows_the_wide_run(worker_ledger_units, worker_process_sentences, any_matches):
    in_ledger_section = any_matches(worker_ledger_units, WIDE_RUN)
    written_by_a_step = any_matches(worker_process_sentences, WIDE_RUN, r"\bledger\b")

    assert in_ledger_section or written_by_a_step, "the worker's ledger does not hold the wide run"


def test_process_runs_the_wide_run_once_at_the_end(worker_process_sentences, any_matches):
    assert any_matches(worker_process_sentences, WIDE_RUN, ONCE_AT_THE_END), (
        "the worker's Process does not run the wide run once, at the end"
    )


@pytest.mark.parametrize("section", ["process", "ledger", "report"])
def test_worker_section_names_no_full_run(section, worker_section_sentences, unexcused_sentences):
    sentences = worker_section_sentences(section)
    assert sentences != [], f"the worker document has no {section} section to read"

    assert unexcused_sentences(sentences, FULL_RUN) == [], (
        f"the worker's {section} section still runs or records a full run"
    )


def test_implementer_report_names_no_full_run(implementer_section_sentences, unexcused_sentences):
    sentences = implementer_section_sentences("report")
    assert sentences != [], "the implementer's system prompt has no Report section to read"

    assert unexcused_sentences(sentences, FULL_RUN) == [], "the implementer's Report still reports a full run"


def test_process_records_the_wide_run_with_kind_and_outcome(worker_process_units, any_matches):
    assert any_matches(worker_process_units, r"suite-history\.py\s+record\b", r"--kind\s+wide\b", r"--outcome\b"), (
        "the worker's Process does not record the wide run with `suite-history.py record --kind wide "
        "--outcome`, so the suite history gets no wide line with the tree"
    )


def test_selector_answer_all_means_the_wide_run(worker_process_sentences, any_matches):
    assert any_matches(worker_process_sentences, r"\ball\b", WIDE_RUN, r"\bselect|\bradius\b"), (
        "the worker's Process does not run the wide run when the radius selector answers all"
    )


def test_worker_fix_round_runs_no_wide_or_full_run(worker_process_sentences, unexcused_sentences):
    assert worker_process_sentences != [], "the worker document has no Process section to read"

    assert unexcused_sentences(worker_process_sentences, r"\bfix round", WIDE_OR_FULL) == [], (
        "the worker's Process runs the wide or the full run in a fix round"
    )
