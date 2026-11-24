"""Reading the instructions behind a red re-check in ship looping back into run-tests.

Spec rerun-radius, Behaviour 26 and 28 and Failure 41 and 44. Every seam is Markdown read as
instructions by an agent:

- agents/ticket-orchestrator.md, the ticket orchestrator's definition: frontmatter, then the body.
- skills/implement/SKILL.md, the whole file (its "Chain" section holds the standalone chain's stops).
- skills/run-tests/SKILL.md: section "Process", step "Run" and its bold paragraph "Ship's red result,
  when `ship` sent the ticket back.", step "Carry on into ship.", and section "Ledger" (the fenced
  ROUND block); the whole file for the triage of a reused red result.
- skills/ship/SKILL.md: sections "Process" and "Report", and the whole file.
- skills/one-shot/SKILL.md, section "Stage 4: build", its table headed `| Outcome | In a run |`.

The Markdown reader is the one in tests/parallel_full_run/conftest.py, the step reader is
tests/author_reuse/conftest.py's step_raw, the labelled-paragraph and ROUND block readers are
tests/radius_rounds/conftest.py's, and the definition reader is tests/ticket_orchestrator/conftest.py's,
each loaded by path as tests/serial_rerun/conftest.py does. A unit is one prose paragraph, one heading,
one list item, one table row or one fenced block, whitespace collapsed. A sentence is split after a
full stop or a semicolon.
"""

import importlib.util
from pathlib import Path

import pytest


def _load(folder, name):
    path = Path(__file__).resolve().parents[1] / folder / "conftest.py"
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


reader = _load("parallel_full_run", "red_recheck_markdown_reader")
rounds = _load("radius_rounds", "red_recheck_rounds_reader")
step_reader = _load("author_reuse", "red_recheck_step_reader")
definitions = _load("ticket_orchestrator", "red_recheck_definition_reader")

read_section = reader.read_section
units = reader.units
sentences = reader.sentences
cells = reader.cells
step_raw = step_reader.step_raw

unit_matches = reader.unit_matches
run_tests_text = reader.run_tests_text
run_step_units = rounds.run_step_units
run_paragraph = rounds.run_paragraph
round_block_lines = rounds.round_block_lines

REPO = reader.REPO
SHIP_SKILL = reader.SHIP_SKILL
IMPLEMENT_SKILL = REPO / "skills" / "implement" / "SKILL.md"
ONESHOT_SKILL = REPO / "skills" / "one-shot" / "SKILL.md"
ORCHESTRATOR = definitions.ORCHESTRATOR

BUILD_HEADING = "stage 4: build"


def _orchestrator_body():
    _, body = definitions.read_definition(ORCHESTRATOR)
    return body


@pytest.fixture
def orchestrator_units():
    """The units of the ticket orchestrator's body, frontmatter left out."""
    return units(_orchestrator_body())


@pytest.fixture
def orchestrator_sentences():
    """The sentences of the ticket orchestrator's body, whitespace collapsed."""
    return sentences(_orchestrator_body())


@pytest.fixture
def implement_units():
    """The units of the whole of skills/implement/SKILL.md."""
    return units(IMPLEMENT_SKILL.read_text(encoding="utf-8"))


@pytest.fixture
def carry_on_units(run_tests_text):
    """The units of run-tests' Process step "Carry on into ship."."""
    return units(step_raw(read_section(run_tests_text, "process"), "Carry on into ship"))


@pytest.fixture
def runner_units(orchestrator_units, implement_units, carry_on_units):
    """The units of the instructions of the chain runner named `ticket_orchestrator`, `implement` or
    `run_tests_carry_on`."""
    found = {
        "ticket_orchestrator": orchestrator_units,
        "implement": implement_units,
        "run_tests_carry_on": carry_on_units,
    }

    def of(name):
        return found[name]

    return of


@pytest.fixture
def run_tests_units(run_tests_text):
    """The units of the whole of run-tests' SKILL.md."""
    return units(run_tests_text)


@pytest.fixture
def ship_text():
    return SHIP_SKILL.read_text(encoding="utf-8")


@pytest.fixture
def ship_units(ship_text):
    """The units of the whole of ship's SKILL.md."""
    return units(ship_text)


@pytest.fixture
def ship_process_units(ship_text):
    return units(read_section(ship_text, "process"))


@pytest.fixture
def ship_report_units(ship_text):
    return units(read_section(ship_text, "report"))


@pytest.fixture
def oneshot_stop_rows():
    """The body rows of the tables in one-shot's build stage, each a list of cells, header rows left out."""
    raw = read_section(ONESHOT_SKILL.read_text(encoding="utf-8"), BUILD_HEADING)
    rows = [cells(unit) for unit in units(raw) if unit.startswith("|")]
    return [row for row in rows if len(row) >= 2 and row[0].replace("*", "").strip().lower() != "outcome"]
