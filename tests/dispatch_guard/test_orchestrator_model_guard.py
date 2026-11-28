"""The guard holds a main-thread ticket-orchestrator dispatch to its Sonnet pin.

Spec two-level-orchestration, Addendum 2, Behaviour 44: "A dispatch of `ticket-orchestrator` from
the main thread may name its pin, Sonnet, or no model. No model-table row applies to it, so a
dispatch naming any other model is refused, and the refusal names the Sonnet pin." Technical
constraint: "The pin is the only place the orchestrator's model is set: no model-table row, no
per-dispatch choice." Ticket TLO-09 criteria 2 and 3. The main thread is hook input with no
agent_type.
"""

import pytest

REFUSED = (0, "deny")
ALLOWED = (0, "allow")

ORCHESTRATOR_PROMPT = "Ticket #128. Run implement, implement-tests, run-tests and ship ready."

# Ruling in the ledger: a full model ID names its family.
NOT_SONNET = ["opus", "haiku", "claude-opus-4-5"]
SONNET_OR_NONE = ["sonnet", "claude-sonnet-4-5", None]
SONNET_OR_NONE_IDS = ["sonnet", "claude-sonnet-4-5", "no-model"]


@pytest.mark.parametrize("model", NOT_SONNET, ids=NOT_SONNET)
def test_main_thread_ticket_orchestrator_naming_a_model_other_than_sonnet_is_refused(
    run_guard, verdict, model
):
    result = run_guard("ticket-orchestrator", ORCHESTRATOR_PROMPT, model=model)

    assert verdict(result) == REFUSED


@pytest.mark.parametrize("model", NOT_SONNET, ids=NOT_SONNET)
def test_main_thread_ticket_orchestrator_model_refusal_names_the_sonnet_pin(
    run_guard, refusal_reason, model
):
    result = run_guard("ticket-orchestrator", ORCHESTRATOR_PROMPT, model=model)

    assert "sonnet" in refusal_reason(result).lower()


@pytest.mark.parametrize("model", SONNET_OR_NONE, ids=SONNET_OR_NONE_IDS)
def test_main_thread_ticket_orchestrator_naming_sonnet_or_no_model_is_allowed(
    run_guard, verdict, model
):
    result = run_guard("ticket-orchestrator", ORCHESTRATOR_PROMPT, model=model)

    assert verdict(result) == ALLOWED


def test_main_thread_ticket_orchestrator_naming_opus_with_a_reasoning_label_is_refused(
    run_guard, verdict
):
    prompt = f"Work: reasoning\n\n{ORCHESTRATOR_PROMPT}"

    result = run_guard("ticket-orchestrator", prompt, model="opus")

    assert verdict(result) == REFUSED
