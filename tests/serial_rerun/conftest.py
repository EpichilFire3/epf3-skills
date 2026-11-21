"""Reading run-tests' instructions for the serial rerun and parallel-unsafe tests.

Spec test-time-budget, Behaviour 8, 9, 10 and Failure 29. The seam is Markdown read as instructions
by an agent: skills/run-tests/SKILL.md, sections "Ledger", "Process" and "Report", and the whole file
for rules the bundle does not place in one section.

The Markdown reader is the one in tests/parallel_full_run/conftest.py, loaded by path as
tests/suite_history/conftest.py does. A section runs from its heading to the next heading of the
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

read_section = reader.read_section
units = reader.units
sentences = reader.sentences
unit_matches = reader.unit_matches
sentence_matches = reader.sentence_matches
run_tests_process_text = reader.run_tests_process_text

RUN_TESTS_SKILL = reader.RUN_TESTS_SKILL


@pytest.fixture
def run_tests_text():
    return RUN_TESTS_SKILL.read_text(encoding="utf-8")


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
