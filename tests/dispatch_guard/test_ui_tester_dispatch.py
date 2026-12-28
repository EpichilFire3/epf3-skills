"""The dispatch guard admits the UI tester where ship runs, and the tester dispatches nobody.

Expected values come from ticket #219, criterion 1 (testers run when `ship` runs, which is the main thread
or the ticket orchestrator) and criterion 6 (a tester runs only the tester script), and the Bundle: the
guard knows the role `ui-tester`, pinned to sonnet. The role's own hook script is put in place first, as
an installed project has it.
"""

import pytest

REFUSED = (0, "deny")
ALLOWED = (0, "allow")
UI_TESTER = "ui-tester"
TASK_PROMPT = "Ticket #128. Use the screens listed as a first-timer would and return your findings."

ON_ITS_PIN = [
    pytest.param(None, None, id="main_thread-no_model"),
    pytest.param(None, "sonnet", id="main_thread-sonnet"),
    pytest.param("ticket-orchestrator", None, id="ticket_orchestrator-no_model"),
    pytest.param("ticket-orchestrator", "sonnet", id="ticket_orchestrator-sonnet"),
]


@pytest.fixture
def tester_guard_installed(project):
    script = project / ".claude" / "skills" / "ship" / "hooks" / "guard-tester.py"
    script.parent.mkdir(parents=True)
    script.write_text("# installed guard script stand-in\n", encoding="utf-8")


@pytest.mark.usefixtures("tester_guard_installed")
@pytest.mark.parametrize("caller, model", ON_ITS_PIN)
def test_ui_tester_dispatch_on_its_pin_is_allowed(run_guard, verdict, caller, model):
    result = run_guard(UI_TESTER, TASK_PROMPT, caller=caller, model=model)

    assert verdict(result) == ALLOWED


def test_ui_tester_as_caller_is_refused(run_guard, verdict):
    result = run_guard("Explore", TASK_PROMPT, caller=UI_TESTER)

    assert verdict(result) == REFUSED
