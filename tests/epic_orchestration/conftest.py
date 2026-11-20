"""Reading the implement skill's text for the epic-orchestration tests.

The seam is skills/implement/SKILL.md, Markdown read as instructions by the main thread. The epic
behaviour of spec two-level-orchestration is stated under the heading "Epic orchestration"; the
Input and Mode sections say which commands use it. A section runs from its heading to the next
heading of the same or a higher level, so its sub-headings are part of it. Paragraphs are blocks
split on blank lines, whitespace collapsed, so a phrase matches wherever the wording wraps.
"""

import re
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
IMPLEMENT_SKILL = REPO / "skills" / "implement" / "SKILL.md"
EPIC_HEADING = "epic orchestration"

_HEADING = re.compile(r"^(#{1,6})\s+(.*?)\s*#*\s*$")


def read_section(text, title):
    """The raw text under the heading `title`, up to the next heading of the same or higher level."""
    lines = text.splitlines()
    start = None
    level = 0
    for index, line in enumerate(lines):
        match = _HEADING.match(line)
        if match and match.group(2).strip().lower() == title.lower():
            start = index + 1
            level = len(match.group(1))
            break
    if start is None:
        return ""
    collected = []
    for line in lines[start:]:
        match = _HEADING.match(line)
        if match and len(match.group(1)) <= level:
            break
        collected.append(line)
    return "\n".join(collected)


@pytest.fixture
def implement_text():
    return IMPLEMENT_SKILL.read_text(encoding="utf-8")


@pytest.fixture
def implement_headings(implement_text):
    return [m.group(2).strip().lower() for m in map(_HEADING.match, implement_text.splitlines()) if m]


@pytest.fixture
def implement_section(implement_text):
    """Collapsed text under a named heading of the implement skill."""

    def text_under(title):
        return " ".join(read_section(implement_text, title).split())

    return text_under


@pytest.fixture
def epic_text(implement_text):
    """Collapsed text of the Epic orchestration section."""
    return " ".join(read_section(implement_text, EPIC_HEADING).split())


@pytest.fixture
def paragraph_with_in(implement_text):
    """True when one paragraph of any of the named sections matches every pattern."""

    def matches(titles, *patterns, flags=re.IGNORECASE):
        paragraphs = [
            " ".join(block.split())
            for title in titles
            for block in re.split(r"\n\s*\n", read_section(implement_text, title))
            if block.strip()
        ]
        return any(all(re.search(p, para, flags) for p in patterns) for para in paragraphs)

    return matches


@pytest.fixture
def epic_paragraph_with(paragraph_with_in):
    """True when one paragraph of the Epic orchestration section matches every pattern."""

    def matches(*patterns, flags=re.IGNORECASE):
        return paragraph_with_in([EPIC_HEADING], *patterns, flags=flags)

    return matches
