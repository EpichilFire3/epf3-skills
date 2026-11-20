"""The existing dispatch checks run at both levels.

Spec two-level-orchestration, Behaviour 22: every existing check still runs on every dispatch at
every level, among them a guarded agent's hook scripts installed and the repo folder trusted. Each
case dispatches an allowlisted guarded role, once from the main thread and once from inside a
ticket orchestrator, with exactly one check made to fail. The baseline case shows the same
dispatch allowed when every check passes, so a refusal below is the failed check's.
"""

import pytest

REFUSED = (0, "deny")
ALLOWED = (0, "allow")

LEVELS = [None, "ticket-orchestrator"]
LEVEL_IDS = ["main_thread", "ticket_orchestrator"]

TASK_PROMPT = "Ticket #128. Do this stage's work and report in your usual format."

MISSING_SCRIPTS = [
    ("implementer", "implement-tests/hooks/guard-implementer-tests.py"),
    ("test-author", "implement-tests/hooks/guard-test-author.py"),
    ("test-author", "implement-tests/hooks/check-test-hygiene.py"),
]
MISSING_SCRIPT_IDS = ["implementer-guard", "test-author-guard", "test-author-hygiene"]

UNTRUSTED = ["declined", "no_project_entry", "no_config_file"]


@pytest.mark.parametrize("caller", LEVELS, ids=LEVEL_IDS)
def test_implementer_dispatch_with_every_check_satisfied_is_allowed(run_guard, verdict, caller):
    result = run_guard("implementer", TASK_PROMPT, caller=caller)

    assert verdict(result) == ALLOWED


@pytest.mark.parametrize(("target", "script"), MISSING_SCRIPTS, ids=MISSING_SCRIPT_IDS)
@pytest.mark.parametrize("caller", LEVELS, ids=LEVEL_IDS)
def test_dispatch_with_a_guard_script_missing_is_refused(
    run_guard, verdict, remove_guard_script, caller, target, script
):
    remove_guard_script(script)

    result = run_guard(target, TASK_PROMPT, caller=caller)

    assert verdict(result) == REFUSED


@pytest.mark.parametrize("state", UNTRUSTED, ids=UNTRUSTED)
@pytest.mark.parametrize("caller", LEVELS, ids=LEVEL_IDS)
def test_dispatch_from_an_untrusted_folder_is_refused(run_guard, verdict, trust, caller, state):
    trust(state)

    result = run_guard("implementer", TASK_PROMPT, caller=caller)

    assert verdict(result) == REFUSED
