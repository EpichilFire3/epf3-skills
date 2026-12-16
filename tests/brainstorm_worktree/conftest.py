"""Reading the instructions behind "a brainstorm's glossary and ADR edits go into a worktree made for
the epic, and the epic's first ticket commits them".

Ticket #192 (origin discovered, no spec; the ticket body is the authority). Every seam is Markdown
read as instructions by an agent:

- skills/brainstorm/SKILL.md, sections "Hard gate", "The loop", "Glossary and ADRs" and "The ledger"
  (its fenced ledger template, the block whose header holds a `Status:` line).
- skills/to-spec/SKILL.md, section "Writing rules", the paragraph led by "Vocabulary is fixed".
- skills/to-tickets/SKILL.md, section "Process", numbered step 1.
- skills/implement/SKILL.md, the level-2 section "Dispatch", numbered step 4 and everything under it.

The Markdown reader is the one in tests/parallel_full_run/conftest.py, loaded by path. A section runs
from its heading to the next heading of the same or a higher level. A unit is one prose paragraph,
one heading, one list item, one table row or one fenced block, whitespace collapsed, backticks kept.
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


def section_at_level(text, title, level):
    """The raw text under the heading `title` of exactly `level` hashes, up to the next heading of
    the same or a higher level; "" when absent."""
    lines = text.splitlines()
    fenced = reader._fence_flags(lines)
    headings = [
        (index, match)
        for index, match in ((i, reader._HEADING.match(line)) for i, line in enumerate(lines))
        if match and not fenced[index]
    ]
    starts = [
        index + 1
        for index, match in headings
        if len(match.group(1)) == level and match.group(2).strip().lower() == title.lower()
    ]
    if not starts:
        return ""
    start = starts[0]
    ends = [index for index, match in headings if index >= start and len(match.group(1)) <= level]
    end = ends[0] if ends else len(lines)
    return "\n".join(lines[start:end])


def step_by_number(raw, number):
    """The raw lines of numbered item `number`. at the shallowest indent it first appears at, up to
    the next numbered item at the same or a shallower indent; "" when absent."""
    lines = raw.splitlines()
    opening = re.compile(rf"^(\s*){number}\.\s")
    starts = [(index, len(match.group(1))) for index, match in ((i, opening.match(line)) for i, line in enumerate(lines)) if match]
    if not starts:
        return ""
    start, indent = min(starts, key=lambda found: (found[1], found[0]))
    collected = [lines[start]]
    for line in lines[start + 1 :]:
        match = re.match(r"^(\s*)\d+\.\s", line)
        if match and len(match.group(1)) <= indent:
            break
        collected.append(line)
    return "\n".join(collected)


def fenced_block_lines(raw):
    """The inner lines of every fenced block of `raw`, one list per block, fence markers left out."""
    lines = raw.splitlines()
    flags = reader._fence_flags(lines)
    blocks = []
    current = None
    for line, fenced in zip(lines, flags):
        is_marker = bool(reader._FENCE.match(line))
        if fenced and is_marker and current is None:
            current = []
            continue
        if fenced and is_marker:
            blocks.append(current)
            current = None
            continue
        if fenced:
            current.append(line)
    return blocks


@pytest.fixture
def matching():
    """The units matching every pattern, case-insensitive."""

    def found(units, *patterns):
        return [unit for unit in units if all(re.search(p, unit, re.IGNORECASE) for p in patterns)]

    return found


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
        for block in fenced_block_lines(raw)
        if any(line.strip().startswith("Status:") for line in block)
    ]
    assert templates, "brainstorm's The ledger carries no fenced template holding a Status: line"
    return templates[0]


def _to_spec_vocabulary_units():
    found = reader.units(reader.read_section(_text(TO_SPEC_SKILL), "Writing rules"))
    return [unit for unit in found if re.search(VOCABULARY_LEAD, unit, re.IGNORECASE)]


def _to_tickets_step_one_units():
    return reader.units(step_by_number(reader.read_section(_text(TO_TICKETS_SKILL), "Process"), 1))


GLOSSARY_READERS = {
    "to-spec-vocabulary-is-fixed": _to_spec_vocabulary_units,
    "to-tickets-process-step-1": _to_tickets_step_one_units,
}


@pytest.fixture
def glossary_reader_units():
    """Units of the named downstream glossary reader: to-spec's "Vocabulary is fixed" paragraph or
    to-tickets' Process step 1."""

    def units_of(name):
        return GLOSSARY_READERS[name]()

    return units_of


@pytest.fixture
def to_spec_input_gate_units():
    """Units of to-spec's "Input gate" section, where its one input, the brainstorm ledger, is named."""
    return reader.units(reader.read_section(_text(TO_SPEC_SKILL), "Input gate"))


@pytest.fixture
def dispatch_step_four_units():
    """Units of numbered step 4 of implement's level-2 "Dispatch" section, its sub-items included."""
    raw = section_at_level(_text(IMPLEMENT_SKILL), "Dispatch", 2)
    found = reader.units(step_by_number(raw, 4))
    assert found, "implement's level-2 Dispatch section has no numbered step 4"
    return found
