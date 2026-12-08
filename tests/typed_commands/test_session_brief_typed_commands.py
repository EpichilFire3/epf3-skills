"""The session brief lets a command the user typed in their own message run.

Ticket #172, criterion 6. The lanes header in skills/setup-skills/hooks/session-brief.py
("recommend the exact command and stop") gets the exception spelled out: a (you type) command the
user typed in their own message, on any line, is the user starting it and runs. No line of the
brief still tells the model to stop on a command the user typed. The existing SLASH COMMANDS IN A
MESSAGE paragraph stays.

Seams: LANES, the lanes header, a module string read from session-brief.py loaded by path; the
brief as the SessionStart hook prints it, run from this checkout. Ruling 4 (ledger): stdout is read
plain or hook-JSON wrapped, with escaped newlines turned into line breaks and wrapped lines joined;
a sentence tells the model to stop on a typed command when it names a command typed (`typed`,
`types`) and says `stop`, without saying the command runs and without the kept "has not typed"
rule (recommend the exact command and stop when the user has not typed it).
"""

import importlib.util
import json
import os
import re
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
SESSION_BRIEF = REPO / "skills" / "setup-skills" / "hooks" / "session-brief.py"

SENTENCE_START = r"(?:^|[.!?]\s)"

# One sentence naming a command typed in the user's message, on any line, which runs.
TYPED_IN_MESSAGE_RUNS = (
    SENTENCE_START
    + r"(?=[^.!?]*\btyped\b)"
    + r"(?=[^.!?]*\bmessage\b)"
    + r"(?=[^.!?]*\bany line\b)"
    + r"(?=[^.!?]*\bruns\b)"
)

TYPED = re.compile(r"\btyped\b|\btypes\b", re.IGNORECASE)
STOP = re.compile(r"\bstop\b", re.IGNORECASE)
RUNS = re.compile(r"\bruns\b|\brun (?:it|them|each)\b", re.IGNORECASE)
# The kept rule: when the user has NOT typed the command, recommend it and stop. Not a stop on a typed one.
NOT_TYPED = re.compile(r"\b(?:not|never|hasn't|has not|have not|haven't) typed\b", re.IGNORECASE)


def load_lanes():
    spec = importlib.util.spec_from_file_location("epf3_session_brief_172", SESSION_BRIEF)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.LANES


def load_event_model():
    """tests/hook_event_model.py, the shared model every hook input is taken from (spec
    dispatch-binding-and-test-edits, Behaviour 19 to 21), loaded by path."""
    spec = importlib.util.spec_from_file_location("epf3_session_brief_event_model", REPO / "tests" / "hook_event_model.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def printed_brief():
    environment = {key: value for key, value in os.environ.items() if key != "EPF3_HOOKS"}
    environment["CLAUDE_PROJECT_DIR"] = str(REPO)
    payload = load_event_model().session_start("sess-172", REPO, "startup")
    result = subprocess.run(
        [sys.executable, str(SESSION_BRIEF)],
        cwd=str(REPO),
        input=json.dumps(payload),
        env=environment,
        capture_output=True,
        text=True,
        check=False,
        timeout=60,
    )
    return result.stdout.replace("\\n", "\n")


def test_lanes_header_states_that_a_command_typed_in_the_message_runs():
    lanes = " ".join(load_lanes().split())

    assert re.search(TYPED_IN_MESSAGE_RUNS, lanes, re.IGNORECASE), (
        f"no sentence of the lanes header says a command typed in the message, on any line, runs: "
        f"{lanes[:600]!r}"
    )


def test_no_line_of_the_brief_tells_the_model_to_stop_on_a_typed_command():
    unwrapped = " ".join(printed_brief().split())
    sentences = re.split(r"(?<=[.!?])\s+", unwrapped)

    stopping = [
        sentence
        for sentence in sentences
        if TYPED.search(sentence)
        and STOP.search(sentence)
        and not RUNS.search(sentence)
        and not NOT_TYPED.search(sentence)
    ]

    assert stopping == []


def test_the_brief_keeps_the_slash_commands_in_a_message_paragraph():
    brief = printed_brief()

    assert "SLASH COMMANDS IN A MESSAGE" in brief, brief[:600]
