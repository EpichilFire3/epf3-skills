"""Reading ship's resume instructions: the reuse of checks already passed.

Spec rerun-radius, Behaviour 27. The seams are Markdown read as instructions by an agent:

- skills/ship/resume.md, the whole file, and its bold paragraph "Reuse on resume.", which carries a
  fenced ledger block. The reuse block runs from the line opening `**Reuse on resume.**` to the next
  heading (or the end of the file), its fenced block included.
- skills/ship/SKILL.md, section "Process", step "Verify, fresh.": the Process units from the one
  holding `**Verify, fresh.**` up to, not including, the one holding `**Review.**`.

The Markdown reader is the one in tests/parallel_full_run/conftest.py, loaded by path as
tests/serial_rerun/conftest.py does. A unit is one prose paragraph, one heading, one list item, one
table row or one fenced block, whitespace collapsed.
"""

import importlib.util
import re
from pathlib import Path

import pytest

_READER_PATH = Path(__file__).resolve().parents[1] / "parallel_full_run" / "conftest.py"
_reader_spec = importlib.util.spec_from_file_location("ship_resume_markdown_reader", _READER_PATH)
reader = importlib.util.module_from_spec(_reader_spec)
_reader_spec.loader.exec_module(reader)

read_section = reader.read_section
units = reader.units
unit_matches = reader.unit_matches

REPO = reader.REPO
SHIP_SKILL = reader.SHIP_SKILL
RESUME = REPO / "skills" / "ship" / "resume.md"

REUSE_TITLE = "**Reuse on resume.**"
VERIFY_TITLE = re.compile(r"\*\*Verify, fresh\.\*\*")
REVIEW_TITLE = re.compile(r"\*\*Review\.\*\*")


def reuse_block_lines(text):
    """The raw lines from the paragraph opening `**Reuse on resume.**` to the next heading."""
    lines = text.splitlines()
    fenced = reader._fence_flags(lines)
    start = next(
        (i for i, line in enumerate(lines) if not fenced[i] and line.strip().startswith(REUSE_TITLE)),
        None,
    )
    if start is None:
        return []
    end = next(
        (i for i in range(start + 1, len(lines)) if not fenced[i] and reader._HEADING.match(lines[i])),
        len(lines),
    )
    return lines[start:end]


def fenced_lines(lines):
    """The lines inside fenced blocks, fence markers left out, whitespace collapsed."""
    return [
        " ".join(line.split())
        for line, is_fenced in zip(lines, reader._fence_flags(lines))
        if is_fenced and not reader._FENCE.match(line) and line.strip()
    ]


def step_units(process_units, title, next_title):
    """The units from the one matching `title` up to, not including, the next one matching `next_title`."""
    start = next((i for i, unit in enumerate(process_units) if title.search(unit)), None)
    if start is None:
        return []
    end = next(
        (i for i in range(start + 1, len(process_units)) if next_title.search(process_units[i])),
        len(process_units),
    )
    return process_units[start:end]


@pytest.fixture
def resume_text():
    return RESUME.read_text(encoding="utf-8")


@pytest.fixture
def resume_units(resume_text):
    """The units of the whole of skills/ship/resume.md."""
    return units(resume_text)


@pytest.fixture
def reuse_units(resume_text):
    """The units of resume.md's "Reuse on resume." paragraph and what follows it up to the next heading."""
    return units("\n".join(reuse_block_lines(resume_text)))


@pytest.fixture
def reuse_ledger_lines(resume_text):
    """The fenced lines of the "Reuse on resume." block, whitespace collapsed."""
    return fenced_lines(reuse_block_lines(resume_text))


@pytest.fixture
def ship_verify_step_units():
    """The units of ship's Process step "Verify, fresh.", its sub-items and sub-paragraphs included."""
    process = units(read_section(SHIP_SKILL.read_text(encoding="utf-8"), "process"))
    return step_units(process, VERIFY_TITLE, REVIEW_TITLE)
