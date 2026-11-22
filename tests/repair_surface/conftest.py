"""Reading the six instruction files behind a repair's surface names, its read list and the bundle refresh.

Spec rerun-radius, Behaviour 31, 32 and 33. Every seam is Markdown read as instructions by an agent:

- agents/test-triager.md, section "Output", a fenced block headed `TRIAGE  #<n>  domain: <name>`.
- skills/run-tests/triager-prompt.md, section "TEST and HARNESS fix", a fenced payload template
  opening `Repair the tests named in the findings.`.
- agents/test-author.md, sections "Read first" and "Repair dispatches".
- skills/implement-tests/surface-bundle.md, section "Refreshing it after a code change".
- skills/run-tests/SKILL.md and skills/ship/SKILL.md, section "Process".

The Markdown reader is the one in tests/parallel_full_run/conftest.py, loaded by path as
tests/run_tests_escalation/conftest.py does. A section runs from its heading to the next heading of
the same or a higher level; a `#` line inside a fenced block is no heading. A unit is one prose
paragraph, one heading, one list item, one table row or one fenced block, whitespace collapsed. A
sentence is split after a full stop or a semicolon.
"""

import importlib.util
from pathlib import Path

import pytest

_READER_PATH = Path(__file__).resolve().parents[1] / "parallel_full_run" / "conftest.py"
_reader_spec = importlib.util.spec_from_file_location("repair_surface_markdown_reader", _READER_PATH)
reader = importlib.util.module_from_spec(_reader_spec)
_reader_spec.loader.exec_module(reader)

read_section = reader.read_section
units = reader.units
sentences = reader.sentences
any_unit_matches = reader.any_unit_matches

REPO = reader.REPO
TEST_TRIAGER = REPO / "agents" / "test-triager.md"
TEST_AUTHOR = REPO / "agents" / "test-author.md"
TRIAGER_PROMPT = REPO / "skills" / "run-tests" / "triager-prompt.md"
SURFACE_BUNDLE = REPO / "skills" / "implement-tests" / "surface-bundle.md"
RUN_TESTS_SKILL = reader.RUN_TESTS_SKILL
SHIP_SKILL = reader.SHIP_SKILL

REFRESHING = "Refreshing it after a code change"
REPAIR_FIX = "TEST and HARNESS fix"


def _fenced_block(raw, opener):
    """The collapsed fenced block of `raw` that contains `opener`, or "" when none does."""
    return " ".join(unit for unit in units(raw) if unit.startswith(("```", "~~~")) and opener in unit)


def _collapsed(raw):
    return " ".join(raw.split())


@pytest.fixture
def unit_matches():
    """True when one of the given units matches every pattern, case-insensitive by default."""
    return any_unit_matches


@pytest.fixture
def sentence_matches():
    """True when one sentence of the given collapsed text matches every pattern."""

    def matches(text, *patterns, flags=0):
        return any_unit_matches(sentences(text), *patterns, flags=flags)

    return matches


@pytest.fixture
def triager_prose_units():
    """The units of agents/test-triager.md outside fenced blocks, so a template key alone never matches."""
    return [
        unit
        for unit in units(TEST_TRIAGER.read_text(encoding="utf-8"))
        if not unit.startswith(("```", "~~~"))
    ]


@pytest.fixture
def triage_output_block():
    """The collapsed fenced block of test-triager.md's Output section headed `TRIAGE`."""
    raw = read_section(TEST_TRIAGER.read_text(encoding="utf-8"), "Output")
    return _fenced_block(raw, "TRIAGE")


@pytest.fixture
def repair_fix_text():
    """Collapsed text of triager-prompt.md's "TEST and HARNESS fix" section, payload included."""
    return _collapsed(read_section(TRIAGER_PROMPT.read_text(encoding="utf-8"), REPAIR_FIX))


@pytest.fixture
def repair_payload_block():
    """The collapsed fenced payload of the "TEST and HARNESS fix" section."""
    raw = read_section(TRIAGER_PROMPT.read_text(encoding="utf-8"), REPAIR_FIX)
    return _fenced_block(raw, "Repair the tests named in the findings.")


@pytest.fixture
def author_section_text():
    """Collapsed text of the named section of agents/test-author.md."""
    text = TEST_AUTHOR.read_text(encoding="utf-8")

    def text_under(title):
        return _collapsed(read_section(text, title))

    return text_under


@pytest.fixture
def author_section_units():
    """Units of the named section of agents/test-author.md."""
    text = TEST_AUTHOR.read_text(encoding="utf-8")

    def units_under(title):
        return units(read_section(text, title))

    return units_under


@pytest.fixture
def refresh_text():
    """Collapsed text of surface-bundle.md's "Refreshing it after a code change" section."""
    return _collapsed(read_section(SURFACE_BUNDLE.read_text(encoding="utf-8"), REFRESHING))


@pytest.fixture
def run_tests_process_units():
    return units(read_section(RUN_TESTS_SKILL.read_text(encoding="utf-8"), "Process"))


@pytest.fixture
def ship_process_units():
    return units(read_section(SHIP_SKILL.read_text(encoding="utf-8"), "Process"))
