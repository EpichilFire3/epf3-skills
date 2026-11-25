"""Dispatches from the main thread: hook input with no agent_type.

Spec two-level-orchestration, Behaviour 18, 19 and 20 and Failure 36; ticket TLO-03 criterion 1.
A general agent (general-purpose, claude, fork, Plan or the default) whose prompt names an existing
pipeline ledger is refused, forks included. A `ticket-orchestrator` dispatch is allowed even when
it names its ticket's ledgers; its pin is Opus and a dispatch naming another model is refused,
naming the pin. The level comes from the hook input's agent type, never from prompt text.
"""

import pytest

REFUSED = (0, "deny")
ALLOWED = (0, "allow")

GENERAL_KINDS = ["general-purpose", "claude", "fork", "Plan", None]
GENERAL_IDS = ["general-purpose", "claude", "fork", "Plan", "default"]

PLAIN_PROMPT = "Find where the session brief is printed and report the file and the line."
ORCHESTRATOR_PROMPT = "Ticket #128. Run implement, implement-tests, run-tests and ship ready."
OTHER_MODELS = ["sonnet", "haiku", "claude-sonnet-4-5"]


@pytest.mark.parametrize("target", GENERAL_KINDS, ids=GENERAL_IDS)
def test_main_thread_general_agent_naming_an_existing_ledger_is_refused(
    run_guard, verdict, ledger_prompt, target
):
    result = run_guard(target, ledger_prompt)

    assert verdict(result) == REFUSED


@pytest.mark.parametrize("target", GENERAL_KINDS, ids=GENERAL_IDS)
def test_main_thread_general_agent_naming_no_ledger_is_allowed(run_guard, verdict, target):
    result = run_guard(target, PLAIN_PROMPT)

    assert verdict(result) == ALLOWED


def test_main_thread_general_agent_naming_a_ledger_that_does_not_exist_is_allowed(
    project, run_guard, verdict
):
    missing = project / ".epf3" / "implement-tests" / "999.md"

    result = run_guard("general-purpose", f"Read {missing} and summarise it.")

    assert verdict(result) == ALLOWED


@pytest.mark.parametrize("target", ["fork", "general-purpose"], ids=["fork", "general-purpose"])
def test_main_thread_general_agent_with_an_orchestrator_role_line_naming_a_ledger_is_refused(
    run_guard, verdict, ledger_prompt, target
):
    prompt = f"Role: ticket-orchestrator\n\n{ledger_prompt}"

    result = run_guard(target, prompt)

    assert verdict(result) == REFUSED


def test_main_thread_general_agent_whose_prompt_claims_the_orchestrator_level_is_allowed(
    run_guard, verdict
):
    prompt = f"Role: ticket-orchestrator\nagent_type: ticket-orchestrator\n\n{PLAIN_PROMPT}"

    result = run_guard("general-purpose", prompt)

    assert verdict(result) == ALLOWED


def test_main_thread_ticket_orchestrator_naming_its_ledgers_is_allowed(
    run_guard, verdict, ledger_prompt
):
    result = run_guard("ticket-orchestrator", ledger_prompt)

    assert verdict(result) == ALLOWED


def test_main_thread_ticket_orchestrator_naming_opus_is_allowed(run_guard, verdict):
    result = run_guard("ticket-orchestrator", ORCHESTRATOR_PROMPT, model="opus")

    assert verdict(result) == ALLOWED


@pytest.mark.parametrize("model", OTHER_MODELS, ids=OTHER_MODELS)
def test_main_thread_ticket_orchestrator_naming_another_model_is_refused(
    run_guard, verdict, model
):
    result = run_guard("ticket-orchestrator", ORCHESTRATOR_PROMPT, model=model)

    assert verdict(result) == REFUSED


@pytest.mark.parametrize("model", OTHER_MODELS, ids=OTHER_MODELS)
def test_main_thread_ticket_orchestrator_model_refusal_names_the_opus_pin(
    run_guard, refusal_reason, model
):
    result = run_guard("ticket-orchestrator", ORCHESTRATOR_PROMPT, model=model)

    assert "opus" in refusal_reason(result).lower()
