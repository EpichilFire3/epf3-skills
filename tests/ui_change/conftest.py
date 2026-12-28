"""Reading skills/ui-change/, the instructions for a vague request and for several versions of a screen.

Spec upstream-adoption, Behaviour 26 and 50; ticket #219, criteria 11 and 12. The Markdown reader is
tests/parallel_full_run/conftest.py's, loaded by path. A unit is one paragraph, heading, list item, table
row or fenced block, backticks and bold markers removed.
"""

import importlib.util
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
UI_CHANGE = REPO / "skills" / "ui-change"


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


_reader = _load("ui_change_markdown_reader", REPO / "tests" / "parallel_full_run" / "conftest.py")

unit_matches = _reader.unit_matches


def _plain_units(text):
    return [unit.replace("`", "").replace("**", "") for unit in _reader.units(text)]


@pytest.fixture
def skill_text():
    return (UI_CHANGE / "SKILL.md").read_text(encoding="utf-8")


@pytest.fixture
def name_the_change_units(skill_text):
    """The units of the skill's "Name the change" section."""
    return _plain_units(_reader.read_section(skill_text, "Name the change"))


@pytest.fixture
def words_units():
    """The units of words.md, the guide behind a vague request."""
    return _plain_units((UI_CHANGE / "words.md").read_text(encoding="utf-8"))


@pytest.fixture
def versions_units(skill_text):
    """The units of the skill's "Several versions" section and of variants.md."""
    section = _reader.read_section(skill_text, "Several versions")
    return _plain_units(section) + _plain_units((UI_CHANGE / "variants.md").read_text(encoding="utf-8"))
