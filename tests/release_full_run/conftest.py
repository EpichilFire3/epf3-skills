"""Reading devops Release's instructions for the full run before a merge into main.

Spec rerun-radius, Behaviour 21 and Failure 43, and data flow "Promotion to main". The seam is
Markdown read as instructions by an agent: skills/devops/release.md, the devops Release reference,
sections "The full run before a merge into main", "Promotion to production" and "Hotfix".

The Markdown reader is the one in tests/parallel_full_run/conftest.py, loaded by path as
tests/serial_rerun/conftest.py does. A section runs from its heading to the next heading of the
same or a higher level; a `#` line inside a fenced block is no heading. A unit is one prose
paragraph, one heading, one list item, one table row or one fenced block, whitespace collapsed. A
sentence is split after a full stop or a semicolon, inside one unit.
"""

import importlib.util
from pathlib import Path

import pytest

_READER_PATH = Path(__file__).resolve().parents[1] / "parallel_full_run" / "conftest.py"
_reader_spec = importlib.util.spec_from_file_location("release_full_run_markdown_reader", _READER_PATH)
reader = importlib.util.module_from_spec(_reader_spec)
_reader_spec.loader.exec_module(reader)

read_section = reader.read_section
units = reader.units
sentences = reader.sentences
unit_matches = reader.unit_matches

REPO = Path(__file__).resolve().parents[2]
RELEASE = REPO / "skills" / "devops" / "release.md"

FULL_RUN_SECTION = "The full run before a merge into main"
PROMOTION_SECTION = "Promotion to production"
HOTFIX_SECTION = "Hotfix"


def _section_units(text, *titles):
    return [unit for title in titles for unit in units(read_section(text, title))]


def _unit_sentences(found):
    return [sentence for unit in found for sentence in sentences(unit)]


@pytest.fixture
def release_text():
    return RELEASE.read_text(encoding="utf-8")


@pytest.fixture
def release_units(release_text):
    """Every unit of release.md, the release summary template included."""
    return units(release_text)


@pytest.fixture
def full_run_units(release_text):
    """The units of release.md's section on the full run before a merge into main."""
    return _section_units(release_text, FULL_RUN_SECTION)


@pytest.fixture
def promotion_units(release_text):
    """The units of the full run section and the Promotion to production section."""
    return _section_units(release_text, FULL_RUN_SECTION, PROMOTION_SECTION)


@pytest.fixture
def promotion_sentences(promotion_units):
    """The sentences of the full run section and the Promotion to production section."""
    return _unit_sentences(promotion_units)


@pytest.fixture
def hotfix_units(release_text):
    """The units of the full run section and the Hotfix section."""
    return _section_units(release_text, FULL_RUN_SECTION, HOTFIX_SECTION)
