"""Reading run-tests' and ship's instructions for the serial rerun and parallel-unsafe tests.

Spec test-time-budget, Behaviour 8, 9, 10 and Failure 29, and data flow "Full run in ship after a fix
wave". The seams are Markdown read as instructions by an agent: skills/run-tests/SKILL.md, sections
"Ledger", "Process" and "Report", and the whole file for rules the bundle does not place in one
section; skills/ship/SKILL.md, sections "Process" and "Report", and the whole file.

The Markdown reader is the one in tests/parallel_full_run/conftest.py, loaded by path as
tests/suite_history/conftest.py does; the ship fixtures are the ones in tests/suite_history/conftest.py,
loaded by path the same way. A section runs from its heading to the next heading of the
same or a higher level; a `#` line inside a fenced block is no heading. A unit is one prose
paragraph, one heading, one list item, one table row or one fenced block, whitespace collapsed. A
sentence is split after a full stop or a semicolon.
"""

import importlib.util
from pathlib import Path

import pytest

_READER_PATH = Path(__file__).resolve().parents[1] / "parallel_full_run" / "conftest.py"
_reader_spec = importlib.util.spec_from_file_location("serial_rerun_markdown_reader", _READER_PATH)
reader = importlib.util.module_from_spec(_reader_spec)
_reader_spec.loader.exec_module(reader)

_SHIP_READER_PATH = Path(__file__).resolve().parents[1] / "suite_history" / "conftest.py"
_ship_reader_spec = importlib.util.spec_from_file_location("serial_rerun_ship_reader", _SHIP_READER_PATH)
ship_reader = importlib.util.module_from_spec(_ship_reader_spec)
_ship_reader_spec.loader.exec_module(ship_reader)

read_section = reader.read_section
units = reader.units
sentences = reader.sentences
unit_matches = reader.unit_matches
sentence_matches = reader.sentence_matches
run_tests_text = reader.run_tests_text
run_tests_process_text = reader.run_tests_process_text
ship_text = ship_reader.ship_text
ship_section_units = ship_reader.ship_section_units


@pytest.fixture
def ship_units(ship_text):
    """The units of the whole of ship's SKILL.md."""
    return units(ship_text)


@pytest.fixture
def ship_sentences(ship_text):
    """The sentences of the whole of ship's SKILL.md, whitespace collapsed."""
    return sentences(ship_text)


@pytest.fixture
def skill_sentences(run_tests_text, ship_text):
    """The sentences of run-tests' and ship's SKILL.md together, for a rule either file may state."""
    return sentences(run_tests_text) + sentences(ship_text)


@pytest.fixture
def run_tests_units(run_tests_text):
    """The units of the whole of run-tests' SKILL.md."""
    return units(run_tests_text)


@pytest.fixture
def run_tests_sentences(run_tests_text):
    """The sentences of the whole of run-tests' SKILL.md, whitespace collapsed."""
    return sentences(run_tests_text)


@pytest.fixture
def run_tests_section_units(run_tests_text):
    """The units of one section of run-tests' SKILL.md."""

    def section(title):
        return units(read_section(run_tests_text, title))

    return section
