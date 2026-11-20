"""Dispatches whose caller is a pipeline role: hook input with agent_type a pipeline role.

Spec two-level-orchestration, Behaviour 21; ticket TLO-03 criterion 3. A dispatch whose caller is
a pipeline role is refused, whatever it dispatches. Pipeline roles hold no Agent tool, so the
refusal is a backstop. Ruling in the ledger: the pipeline roles are the ones the spec names.
"""

import pytest

REFUSED = (0, "deny")

PIPELINE_ROLES = [
    "implementer",
    "test-author",
    "test-triager",
    "ship-reviewer",
    "spec-reviewer",
    "debugger",
]
TARGETS = ["Explore", "general-purpose", "ticket-orchestrator", "test-author"]

TASK_PROMPT = "Ticket #128. Do this stage's work and report in your usual format."


@pytest.mark.parametrize("caller", PIPELINE_ROLES, ids=PIPELINE_ROLES)
def test_pipeline_role_caller_is_refused(run_guard, verdict, caller):
    result = run_guard("implementer", TASK_PROMPT, caller=caller)

    assert verdict(result) == REFUSED


@pytest.mark.parametrize("target", TARGETS, ids=TARGETS)
def test_pipeline_role_dispatching_any_agent_is_refused(run_guard, verdict, target):
    result = run_guard(target, TASK_PROMPT, caller="implementer")

    assert verdict(result) == REFUSED
