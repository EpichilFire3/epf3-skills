"""Reading the skills that state the user's preferences, and one-shot's machine check.

Spec upstream-adoption, Behaviour 27 and 51 to 53, Failure 63 and 64; ticket UA-06. The seams are
Markdown read as instructions, by path from the repo root, and `check_resources` of
skills/one-shot/preflight.py.

The Markdown reader is tests/upstream_ideas/conftest.py's, loaded by path. A unit is one prose
paragraph, one heading, one list item, one table row or one fenced block, whitespace collapsed; here
its backticks and bold markers are removed too. Patterns match case-insensitively.
"""

import importlib.util
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


_reader = _load("user_preferences_markdown_reader", REPO / "tests" / "upstream_ideas" / "conftest.py")

file_units = _reader.file_units
section_units = _reader.section_units
matching = _reader.matching


def _plain(units):
    return [" ".join(unit.replace("`", "").replace("**", "").split()) for unit in units]


@pytest.fixture
def plain_units(file_units):
    """The plain units of the given repo files, frontmatter left out."""

    def found(*relatives):
        return _plain(file_units(*relatives))

    return found


@pytest.fixture
def plain_section(section_units):
    """The plain units of one section of a repo file; fails when the section is absent or empty."""

    def found(relative, title):
        return _plain(section_units(relative, title))

    return found


@pytest.fixture
def preflight():
    """A fresh copy of the preflight module, its list of rows empty."""
    return _load("user_preferences_preflight", REPO / "skills" / "one-shot" / "preflight.py")
