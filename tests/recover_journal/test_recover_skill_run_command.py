"""The recover skill names the epic run's command for a dead ticket orchestrator.

Seam: skills/recover/SKILL.md, step 2 and the Report row "Ticket orchestrator" (ledger, Bundle).
Spec two-level-orchestration, Behaviour 41: "Recover (24) names the run's command for a dead tree
whose topmost agent is a ticket orchestrator." Ticket TLO-08 criterion 4: "then it names the run's
command (`/implement epic <e>` or `/one-shot <slug>`)."
"""

import re
from pathlib import Path

import pytest

RECOVER_SKILL = Path(__file__).resolve().parents[2] / "skills" / "recover" / "SKILL.md"
TICKET_ORCHESTRATOR_LINE = re.compile(r"^\s*ticket orchestrator\b", re.IGNORECASE)
# The Report's line reads: Ticket orchestrator <agent> (<description>)  run <the run's command, as
# status prints it> again. It names the run's command, as a placeholder or as one of the two forms.
RUN_COMMAND_AGAIN = re.compile(r"\brun\b.*(\bcommand\b|/implement epic\b|/one-shot\b).*\bagain\b", re.IGNORECASE)
FENCED_BLOCK = re.compile(r"^\s*```[^\n]*\n(.*?)^\s*```", re.DOTALL | re.MULTILINE)


def test_ticket_orchestrator_report_line_names_the_run_command():
    text = RECOVER_SKILL.read_text(encoding="utf-8")
    fenced = [line for block in FENCED_BLOCK.findall(text) for line in block.splitlines()]
    lines = [line for line in fenced if TICKET_ORCHESTRATOR_LINE.match(line)]

    assert any(RUN_COMMAND_AGAIN.search(line) for line in lines), (
        f"no Ticket orchestrator line in a Report fence says to run the run's command again: {lines}"
    )


@pytest.mark.parametrize(
    "command",
    [r"/implement epic\b", r"/one-shot\b"],
    ids=["implement_epic", "one_shot"],
)
def test_recover_steps_name_the_run_command_for_a_ticket_orchestrator(command):
    text = RECOVER_SKILL.read_text(encoding="utf-8")
    paragraphs = [" ".join(block.split()) for block in re.split(r"\n\s*\n", text)]

    assert any(
        re.search(r"\bticket orchestrator\b", paragraph, re.IGNORECASE) and re.search(command, paragraph)
        for paragraph in paragraphs
    ), f"no step names {command} for a dead ticket orchestrator"
