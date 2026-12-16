"""Reading the instructions behind "a brainstorm's glossary and ADR edits go into a worktree made for
the epic, and the epic's first ticket commits them".

Ticket #192 (origin discovered, no spec; the ticket body is the authority). Every seam is Markdown
read as instructions by an agent:

- skills/brainstorm/SKILL.md, sections "Hard gate", "The loop", "Glossary and ADRs" and "The ledger"
  (its fenced ledger template, the block whose header holds a `Status:` line).
- skills/to-spec/SKILL.md, section "Writing rules", the paragraph led by "Vocabulary is fixed".
- skills/to-tickets/SKILL.md, section "Process", numbered step 1.
- skills/implement/SKILL.md, the level-2 section "Dispatch", numbered step 4 and everything under it.

The Markdown reader is the one in tests/parallel_full_run/conftest.py, the numbered-step reader and
the `matching` fixture are tests/worktree_rules/conftest.py's, and the fenced-block reader is
tests/rerun_radius/conftest.py's, each loaded by path. A section runs from its heading to the next
heading of the same or a higher level. A unit is one prose paragraph, one heading, one list item,
one table row or one fenced block, whitespace collapsed, backticks kept.
"""

import importlib.util
import re
from pathlib import Path

import pytest


def _load(folder, name):
    path = Path(__file__).resolve().parents[1] / folder / "conftest.py"
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


reader = _load("parallel_full_run", "brainstorm_worktree_markdown_reader")
_rules = _load("worktree_rules", "brainstorm_worktree_rules_readers")
_fences = _load("rerun_radius", "brainstorm_worktree_fence_reader")

# The units matching every pattern, case-insensitive; re-exported as a fixture of this package.
matching = _rules.matching

REPO = reader.REPO
BRAINSTORM_SKILL = REPO / "skills" / "brainstorm" / "SKILL.md"
TO_SPEC_SKILL = REPO / "skills" / "to-spec" / "SKILL.md"
TO_TICKETS_SKILL = REPO / "skills" / "to-tickets" / "SKILL.md"
IMPLEMENT_SKILL = REPO / "skills" / "implement" / "SKILL.md"

GLOSSARY_HEADING = "Glossary and ADRs"
LEDGER_HEADING = "The ledger"
READ_HEADINGS = ("Hard gate", "The loop", "Glossary and ADRs")
VOCABULARY_LEAD = r"vocabulary is fixed"


def _text(path):
    return path.read_text(encoding="utf-8")


@pytest.fixture
def glossary_units():
    """Units of brainstorm's "Glossary and ADRs" section."""
    return reader.units(reader.read_section(_text(BRAINSTORM_SKILL), GLOSSARY_HEADING))


@pytest.fixture
def brainstorm_read_units():
    """Units of brainstorm's "Hard gate", "The loop" and "Glossary and ADRs" sections together, where
    the glossary is read (the Challenge step, "read the docs") and where the read rule is stated."""
    text = _text(BRAINSTORM_SKILL)
    return [unit for title in READ_HEADINGS for unit in reader.units(reader.read_section(text, title))]


@pytest.fixture
def ledger_template_lines():
    """The non-blank lines, stripped, of the fenced block of brainstorm's "The ledger" section that
    holds a `Status:` line."""
    raw = reader.read_section(_text(BRAINSTORM_SKILL), LEDGER_HEADING)
    templates = [
        [line.strip() for line in block if line.strip()]
        for block in _fences.fenced_blocks(raw)
        if any(line.strip().startswith("Status:") for line in block)
    ]
    assert templates, "brainstorm's The ledger carries no fenced template holding a Status: line"
    return templates[0]


@pytest.fixture
def glossary_reader_units():
    """Units of each downstream glossary reader, by name: to-spec's "Vocabulary is fixed" paragraph
    of its "Writing rules" section, and to-tickets' "Process" step 1."""
    writing_rules = reader.units(reader.read_section(_text(TO_SPEC_SKILL), "Writing rules"))
    process = reader.read_section(_text(TO_TICKETS_SKILL), "Process")
    return {
        "to-spec-vocabulary-is-fixed": [
            unit for unit in writing_rules if re.search(VOCABULARY_LEAD, unit, re.IGNORECASE)
        ],
        "to-tickets-process-step-1": reader.units(_rules.step_by_number(process, 1)),
    }


@pytest.fixture
def to_spec_input_gate_units():
    """Units of to-spec's "Input gate" section, where its one input, the brainstorm ledger, is named."""
    return reader.units(reader.read_section(_text(TO_SPEC_SKILL), "Input gate"))


@pytest.fixture
def dispatch_step_four_units():
    """Units of numbered step 4 of implement's "Dispatch" section, its sub-items included."""
    raw = reader.read_section(_text(IMPLEMENT_SKILL), "Dispatch")
    found = reader.units(_rules.step_by_number(raw, 4))
    assert found, "implement's Dispatch section has no numbered step 4"
    return found
