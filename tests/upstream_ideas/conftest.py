"""Reading the skill, agent and doc files that took the outside ideas worth having.

Spec upstream-adoption, Behaviour 8 to 23 and 54, Failure 56; ticket UA-02. Every seam is Markdown
read as instructions, by its path from the repo root, except the lane table, which is the module
string LANES of skills/setup-skills/hooks/session-brief.py.

The Markdown reader is the one in tests/author_reuse/conftest.py, loaded by path. A section runs from
its heading to the next heading of the same or a higher level. A unit is one prose paragraph, one
heading, one list item, one table row or one fenced block, whitespace collapsed. A sentence is split
after a full stop or a semicolon, inside one unit. YAML frontmatter is left out of units and read
through `frontmatter_value`. Patterns match case-insensitively.
"""

import importlib.util
import re
from pathlib import Path

import pytest

_READER_PATH = Path(__file__).resolve().parents[1] / "author_reuse" / "conftest.py"
_reader_spec = importlib.util.spec_from_file_location("upstream_ideas_markdown_reader", _READER_PATH)
reader = importlib.util.module_from_spec(_reader_spec)
_reader_spec.loader.exec_module(reader)

REPO = reader.REPO


def _text(relative):
    return (REPO / relative).read_text(encoding="utf-8")


def _body(relative):
    return reader._body(_text(relative))


@pytest.fixture
def body_text():
    """The text of a repo file after its frontmatter, whitespace collapsed."""

    def found(relative):
        return " ".join(_body(relative).split())

    return found


@pytest.fixture
def file_units():
    """The units of the given repo files, frontmatter left out, joined in the order given."""

    def found(*relatives):
        return [unit for relative in relatives for unit in reader.units(_body(relative))]

    return found


@pytest.fixture
def section_units():
    """The units of one section of a repo file; fails when the section is absent or empty."""

    def found(relative, title):
        units = reader.units(reader.read_section(_body(relative), title))
        assert units != [], f"{relative} has no section headed {title!r}, or it is empty"
        return units

    return found


@pytest.fixture
def sentences_of():
    """The sentences of the given units, split unit by unit."""

    def found(units):
        return [sentence for unit in units for sentence in reader.sentences(unit)]

    return found


@pytest.fixture
def matching():
    """The units matching every pattern, case-insensitive."""

    def found(units, *patterns):
        return [unit for unit in units if all(re.search(p, unit, re.IGNORECASE) for p in patterns)]

    return found


@pytest.fixture
def frontmatter_value():
    """The value of a top-level frontmatter key, its indented and list lines included, whitespace
    collapsed; empty when the key is absent."""

    def found(relative, key):
        lines = _text(relative).splitlines()
        assert lines[0].strip() == "---", f"{relative} does not open with frontmatter"
        end = [line.strip() for line in lines].index("---", 1)
        block = "\n".join(lines[1:end])
        match = re.search(rf"^{re.escape(key)}:(.*(?:\n(?![A-Za-z_][\w-]*:).*)*)", block, re.MULTILINE)
        return " ".join(match.group(1).split()) if match else ""

    return found


@pytest.fixture
def lane_lines():
    """The lines of LANES, the lane table of the session brief."""
    path = REPO / "skills" / "setup-skills" / "hooks" / "session-brief.py"
    spec = importlib.util.spec_from_file_location("upstream_ideas_session_brief", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.LANES.splitlines()
