"""The recover skill names the epic run's command for a dead ticket orchestrator.

Seam: skills/recover/SKILL.md, step 2 and the Report row "Ticket orchestrator" (ledger, Bundle).
Spec two-level-orchestration, Behaviour 41: "Recover (24) names the run's command for a dead tree
whose topmost agent is a ticket orchestrator." Ticket TLO-08 criterion 4: "then it names the run's
command (`/implement epic <e>` or `/one-shot <slug>`)."
"""

import re

import pytest

COMMANDS = pytest.mark.parametrize(
    "command",
    [r"/implement epic\b", r"/one-shot\b"],
    ids=["implement_epic", "one_shot"],
)
TICKET_ORCHESTRATOR_ROW = re.compile(r"^\|\s*`?ticket orchestrator`?\s*\|", re.IGNORECASE)


@COMMANDS
def test_ticket_orchestrator_report_row_names_the_run_command(recover_units, command):
    rows = [text for kind, text in recover_units if kind == "row" and TICKET_ORCHESTRATOR_ROW.match(text)]

    assert any(re.search(command, row) for row in rows), f"no `| Ticket orchestrator |` row names {command}"


@COMMANDS
def test_recover_steps_name_the_run_command_for_a_ticket_orchestrator(recover_units, command):
    prose = [text for kind, text in recover_units if kind == "prose"]

    assert any(
        re.search(r"\bticket orchestrator\b", text, re.IGNORECASE) and re.search(command, text) for text in prose
    ), f"no step names {command} for a dead ticket orchestrator"
