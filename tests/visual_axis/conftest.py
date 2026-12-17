"""Reading the instructions behind the Visual axis at ship and the visual reviewer.

Spec frontend-visual-suite, Behaviour 9 to 16 and Failure 1, 2, 7 and 8 (ticket #206, FVS-03).
Every seam here is Markdown read as instructions by an agent:

- skills/ship/, every Markdown file in the folder, read together as ship's text;
- skills/ship/SKILL.md, section "Report";
- skills/ship/reviewer-prompt.md, the reviewer payload;
- agents/visual-reviewer.md, the new role's definition (frontmatter and body);
- agents/ship-reviewer.md, the Standards and Spec axes' definition;
- the files that list the pipeline roles (bundle, "Lists of pipeline roles").

The Markdown reader is the one in tests/parallel_full_run/conftest.py and the definition reader is
tests/ticket_orchestrator/conftest.py's, each loaded by path as tests/blockers_gate_merge/conftest.py
does. A unit is one prose paragraph, one heading, one list item, one table row or one fenced block,
whitespace collapsed. A sentence is split after a full stop or a semicolon.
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


reader = _load("parallel_full_run", "visual_axis_markdown_reader")
definitions = _load("ticket_orchestrator", "visual_axis_definition_reader")

read_section = reader.read_section
units = reader.units
sentences = reader.sentences
any_unit_matches = reader.any_unit_matches

REPO = reader.REPO
SHIP_DIR = REPO / "skills" / "ship"
SHIP_SKILL = SHIP_DIR / "SKILL.md"
REVIEWER_PROMPT = SHIP_DIR / "reviewer-prompt.md"
AGENTS = REPO / "agents"
VISUAL_REVIEWER = AGENTS / "visual-reviewer.md"
SHIP_REVIEWER = AGENTS / "ship-reviewer.md"


def _text(path):
    return path.read_text(encoding="utf-8")


def _ship_raw():
    return "\n\n".join(_text(path) for path in sorted(SHIP_DIR.glob("*.md")))


@pytest.fixture
def unit_matches():
    """True when one of the given units matches every pattern, case-insensitive by default."""
    return any_unit_matches


@pytest.fixture
def sentence_units():
    """The sentences of every given unit, as units of their own."""

    def split(found):
        return [sentence for unit in found for sentence in sentences(unit)]

    return split


@pytest.fixture
def ship_raw():
    """Raw text of every Markdown file under skills/ship/, joined."""
    return _ship_raw()


@pytest.fixture
def ship_units(ship_raw):
    """The units of every Markdown file under skills/ship/."""
    return units(ship_raw)


@pytest.fixture
def ship_report_raw():
    """Raw text of skills/ship/SKILL.md's "Report" section."""
    return read_section(_text(SHIP_SKILL), "report")


@pytest.fixture
def reviewer_prompt_raw():
    return _text(REVIEWER_PROMPT)


@pytest.fixture
def reviewer_prompt_units(reviewer_prompt_raw):
    return units(reviewer_prompt_raw)


@pytest.fixture
def visual_reviewer_frontmatter():
    frontmatter, _ = definitions.read_definition(VISUAL_REVIEWER)
    return frontmatter


@pytest.fixture
def visual_reviewer_body():
    _, body = definitions.read_definition(VISUAL_REVIEWER)
    return body


@pytest.fixture
def visual_reviewer_units(visual_reviewer_body):
    return units(visual_reviewer_body)


@pytest.fixture
def visual_reviewer_text(visual_reviewer_body):
    """The visual reviewer's body, whitespace collapsed."""
    return " ".join(visual_reviewer_body.split())


@pytest.fixture
def ship_reviewer_units():
    _, body = definitions.read_definition(SHIP_REVIEWER)
    return units(body)


@pytest.fixture
def repo_text():
    """Text of the file at the repo-relative path."""

    def text_of(relpath):
        return _text(REPO / relpath)

    return text_of
