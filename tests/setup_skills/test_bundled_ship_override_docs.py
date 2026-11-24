"""The docs say epf3's /ship replaces Claude Code's bundled /ship, how, and how to undo it.

Ticket #174, What to build: README (the skills table and wherever /ship is introduced) and
docs/CONTEXT.md say that epf3's /ship replaces Claude Code's bundled /ship (ship-local) and
/steward in repos where the skills are installed, how (the skillOverrides entries setup writes:
{"skillOverrides": {"ship-local": "off", "steward": "off"}}), and how to get the bundled ones back
(remove the two entries). Acceptance criteria 5 and 6: README and docs/CONTEXT.md state the
override, its mechanism and how to undo it; skills/ship/SKILL.md keeps `name: ship`.

A unit is one prose paragraph, one list item, one table row or one fenced block, whitespace
collapsed, backticks and bold markers removed, markdown links reduced to their text.
"""

import re
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
README = REPO / "README.md"
CONTEXT = REPO / "docs" / "CONTEXT.md"
SHIP_SKILL = REPO / "skills" / "ship" / "SKILL.md"

DOCS = [
    pytest.param(README, id="readme"),
    pytest.param(CONTEXT, id="context"),
]

BUNDLED = r"\bbundled\b"
SHIP_LOCAL = r"(?<![\w-])ship-local(?![\w-])"
STEWARD = r"(?<![\w-])/?steward(?![\w-])"
CLAUDE_CODE = r"\bbundled\b|\bClaude Code\b"
SKILL_OVERRIDES = r"\bskillOverrides\b"
OFF = r"\boff\b"
REMOVE = r"\b(remove|removing|delete|deleting|drop|dropping)\w*"
UNDO_TARGET = r"\bskillOverrides\b|(?<![\w-])ship-local(?![\w-])|(?<![\w-])steward(?![\w-])"
SHIP_CELL = r"(?<![\w-])/?ship(?![\w-])"

_FENCE = re.compile(r"^\s*(`{3,}|~{3,})")
_LIST_ITEM = re.compile(r"^\s*(\d+\.|[-*])\s+")
_HEADING = re.compile(r"^#{1,6}\s")
_TABLE_SEPARATOR = re.compile(r"^\|[\s:|-]+\|$")
_LINK = re.compile(r"\[([^\]]*)\]\([^)]*\)")


def _plain(text):
    return " ".join(_LINK.sub(r"\1", text).replace("`", "").replace("**", "").split())


def units(text):
    """Paragraphs, list items, headings, table rows and fenced blocks of `text`, plain."""
    found = []
    current = []
    fence = None

    def close():
        joined = _plain(" ".join(current))
        if joined:
            found.append(joined)
        current.clear()

    for line in text.splitlines():
        marker = _FENCE.match(line)
        if fence is not None:
            current.append(line)
            if marker and marker.group(1)[0] == fence:
                close()
                fence = None
            continue
        if marker:
            close()
            fence = marker.group(1)[0]
            current.append(line)
            continue
        stripped = line.strip()
        if not stripped:
            close()
        elif _HEADING.match(line):
            close()
            current.append(line)
            close()
        elif stripped.startswith("|"):
            close()
            if not _TABLE_SEPARATOR.match(stripped):
                found.append(_plain(stripped))
        elif _LIST_ITEM.match(line):
            close()
            current.append(line)
        else:
            current.append(line)
    close()
    return found


def _any_matches(found, *patterns):
    return any(all(re.search(p, unit, re.IGNORECASE) for p in patterns) for unit in found)


def _doc_units(path):
    return units(path.read_text(encoding="utf-8"))


@pytest.mark.parametrize("doc", DOCS)
def test_doc_says_epf3_ship_replaces_the_bundled_ship_local(doc):
    found = _doc_units(doc)

    assert _any_matches(found, BUNDLED, SHIP_LOCAL), (
        f"{doc.relative_to(REPO)} has no unit saying epf3's /ship replaces Claude Code's bundled "
        "/ship (ship-local)"
    )


@pytest.mark.parametrize("doc", DOCS)
def test_doc_says_the_bundled_steward_is_replaced_too(doc):
    found = _doc_units(doc)

    assert _any_matches(found, STEWARD, CLAUDE_CODE), (
        f"{doc.relative_to(REPO)} has no unit saying Claude Code's bundled /steward is replaced"
    )


@pytest.mark.parametrize("doc", DOCS)
def test_doc_states_the_skill_overrides_entries_that_turn_both_off(doc):
    found = _doc_units(doc)

    assert _any_matches(found, SKILL_OVERRIDES, SHIP_LOCAL, STEWARD, OFF), (
        f"{doc.relative_to(REPO)} has no unit naming the skillOverrides entries setup writes "
        '("ship-local": "off", "steward": "off")'
    )


@pytest.mark.parametrize("doc", DOCS)
def test_doc_says_removing_the_entries_brings_the_bundled_skills_back(doc):
    found = _doc_units(doc)

    assert _any_matches(found, REMOVE, UNDO_TARGET), (
        f"{doc.relative_to(REPO)} has no unit saying how to get the bundled /ship and /steward back "
        "(remove the two skillOverrides entries)"
    )


def _first_cell(row):
    cells = row.strip().strip("|").split("|")
    return cells[0].strip()


def test_readme_skills_table_ship_row_names_the_bundled_ship_it_replaces():
    rows = [unit for unit in _doc_units(README) if unit.startswith("|")]
    ship_rows = [row for row in rows if re.search(SHIP_CELL, _first_cell(row))]

    assert any(re.search(SHIP_LOCAL + "|" + BUNDLED, row, re.IGNORECASE) for row in ship_rows), (
        "no README table row for /ship says it replaces Claude Code's bundled /ship (ship-local); "
        f"ship rows found: {ship_rows!r}"
    )


def _frontmatter_name(text):
    lines = text.splitlines()
    assert lines[0].strip() == "---", "skills/ship/SKILL.md does not open with a frontmatter block"
    end = next(i for i, line in enumerate(lines[1:], start=1) if line.strip() == "---")
    names = [
        line.split(":", 1)[1].strip().strip("'\"")
        for line in lines[1:end]
        if re.match(r"^name\s*:", line)
    ]
    return names


def test_ship_skill_keeps_the_name_ship():
    names = _frontmatter_name(SHIP_SKILL.read_text(encoding="utf-8"))

    assert names == ["ship"]
