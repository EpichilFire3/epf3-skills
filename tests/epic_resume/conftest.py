"""Reading skill text for the epic-resume tests: the moved-target test and restart resume.

The seams are Markdown read as instructions by the main thread: skills/implement/SKILL.md (section
"Epic orchestration"), skills/one-shot/SKILL.md (sections "Resume" and "Stage 4: build") and
skills/recover/SKILL.md (its steps and its Report table). A section runs from its heading to the
next heading of the same or a higher level; a `#` line inside a fenced code block is no heading. A
unit is one prose paragraph or one table row, whitespace collapsed, so a phrase matches wherever the
wording wraps and a table row is matched on its own.
"""

import re
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
IMPLEMENT_SKILL = REPO / "skills" / "implement" / "SKILL.md"
ONESHOT_SKILL = REPO / "skills" / "one-shot" / "SKILL.md"
RECOVER_SKILL = REPO / "skills" / "recover" / "SKILL.md"
EPIC_HEADING = "epic orchestration"

_HEADING = re.compile(r"^(#{1,6})\s+(.*?)\s*#*\s*$")
_TABLE_SEPARATOR = re.compile(r"^\|[\s:|-]+\|$")


def _headings_outside_fences(lines):
    """(line index, match) for each heading line outside fenced code blocks."""
    found = []
    fence = None
    for index, line in enumerate(lines):
        marker = re.match(r"^\s*(`{3,}|~{3,})", line)
        if marker:
            if fence is None:
                fence = marker.group(1)[0]
            elif marker.group(1)[0] == fence:
                fence = None
            continue
        if fence is not None:
            continue
        match = _HEADING.match(line)
        if match:
            found.append((index, match))
    return found


def read_section(text, title):
    """The raw text under the heading `title`, up to the next heading of the same or higher level."""
    lines = text.splitlines()
    headings = _headings_outside_fences(lines)
    start = None
    level = 0
    for index, match in headings:
        if match.group(2).strip().lower() == title.lower():
            start = index + 1
            level = len(match.group(1))
            break
    if start is None:
        return ""
    end = len(lines)
    for index, match in headings:
        if index >= start and len(match.group(1)) <= level:
            end = index
            break
    return "\n".join(lines[start:end])


def split_units(raw):
    """(kind, text) for each prose paragraph ("prose") and table row ("row"), whitespace collapsed."""
    found = []
    for block in re.split(r"\n\s*\n", raw):
        rows = [line.strip() for line in block.splitlines() if line.strip().startswith("|")]
        prose = [line for line in block.splitlines() if not line.strip().startswith("|")]
        found.extend(("row", " ".join(row.split())) for row in rows if not _TABLE_SEPARATOR.match(row))
        joined = " ".join(" ".join(prose).split())
        if joined:
            found.append(("prose", joined))
    return found


def _matcher(text):
    def matches(titles, *patterns, flags=re.IGNORECASE):
        found = [unit for title in titles for _, unit in split_units(read_section(text, title))]
        return any(all(re.search(p, unit, flags) for p in patterns) for unit in found)

    return matches


@pytest.fixture
def epic_unit_with():
    """True when one unit of the implement skill's Epic orchestration section matches every pattern."""
    matches = _matcher(IMPLEMENT_SKILL.read_text(encoding="utf-8"))

    def epic(*patterns, flags=re.IGNORECASE):
        return matches([EPIC_HEADING], *patterns, flags=flags)

    return epic


@pytest.fixture
def oneshot_unit_with():
    """True when one unit of any named section of the one-shot skill matches every pattern."""
    return _matcher(ONESHOT_SKILL.read_text(encoding="utf-8"))


@pytest.fixture
def recover_units():
    """(kind, text) for every prose paragraph and table row of the whole recover skill."""
    return split_units(RECOVER_SKILL.read_text(encoding="utf-8"))
