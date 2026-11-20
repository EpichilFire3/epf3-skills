"""The recover skill names the epic run's command for a dead ticket orchestrator.

Seam: skills/recover/SKILL.md, step 2 and the Report row "Ticket orchestrator" (ledger, Bundle).
Spec two-level-orchestration, Behaviour 41: "Recover (24) names the run's command for a dead tree
whose topmost agent is a ticket orchestrator." Ticket TLO-08 criterion 4: "then it names the run's
command (`/implement epic <e>` or `/one-shot <slug>`)."
"""

import re
from pathlib import Path

import pytest

COMMANDS = pytest.mark.parametrize(
    "command",
    [r"/implement epic\b", r"/one-shot\b"],
    ids=["implement_epic", "one_shot"],
)
TICKET_ORCHESTRATOR_LINE = re.compile(r"^\s*ticket orchestrator\b", re.IGNORECASE)
# The Report's line reads: Ticket orchestrator <agent> (<description>)  run <the run's command, as
# status prints it> again. It names the run's command, as a placeholder or as one of the two forms.
RUN_COMMAND_AGAIN = re.compile(r"\brun\b.*(\bcommand\b|/implement epic\b|/one-shot\b).*\bagain\b", re.IGNORECASE)


def _fenced_lines(text):
    """The lines of every fenced code block of `text`."""
    found = []
    fence = None
    for line in text.splitlines():
        marker = re.match(r"^\s*(`{3,}|~{3,})", line)
        if marker:
            fence = marker.group(1)[0] if fence is None else (None if marker.group(1)[0] == fence else fence)
            continue
        if fence is not None:
            found.append(line)
    return found


def test_ticket_orchestrator_report_line_names_the_run_command():
    text = (Path(__file__).resolve().parents[2] / "skills" / "recover" / "SKILL.md").read_text(encoding="utf-8")
    lines = [line for line in _fenced_lines(text) if TICKET_ORCHESTRATOR_LINE.match(line)]

    assert any(RUN_COMMAND_AGAIN.search(line) for line in lines), (
        f"no Ticket orchestrator line in a Report fence says to run the run's command again: {lines}"
    )


@COMMANDS
def test_recover_steps_name_the_run_command_for_a_ticket_orchestrator(recover_units, command):
    prose = [text for kind, text in recover_units if kind == "prose"]

    assert any(
        re.search(r"\bticket orchestrator\b", text, re.IGNORECASE) and re.search(command, text) for text in prose
    ), f"no step names {command} for a dead ticket orchestrator"
