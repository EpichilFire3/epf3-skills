"""Reading the one-shot skill's text for the build-stage orchestration tests.

The seam is skills/one-shot/SKILL.md, Markdown read as instructions by the main thread. The build
stage is the section "Stage 4: build" (numbered steps and a stop table headed "| Outcome | In a run
|"); the run ledger's shape is under "Ledger"; the report under "Stage 5: report and end". A section
runs from its heading to the next heading of the same or a higher level. A unit is one prose
paragraph or one table row, whitespace collapsed, so a phrase matches wherever the wording wraps and
a stop-table row is matched on its own, never against its neighbours.
"""

import re
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
ONESHOT_SKILL = REPO / "skills" / "one-shot" / "SKILL.md"
BUILD_HEADING = "stage 4: build"
LEDGER_HEADING = "ledger"
REPORT_HEADING = "stage 5: report and end"

_HEADING = re.compile(r"^(#{1,6})\s+(.*?)\s*#*\s*$")
_TABLE_SEPARATOR = re.compile(r"^\|[\s:|-]+\|$")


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


def _headings_outside_fences(lines):
    """(line index, match) for each heading line; a `# ` line inside a fenced code block is no heading."""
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


def units(raw):
    """Prose paragraphs and single table rows of a section, whitespace collapsed."""
    found = []
    for block in re.split(r"\n\s*\n", raw):
        rows = [line.strip() for line in block.splitlines() if line.strip().startswith("|")]
        prose = [line for line in block.splitlines() if not line.strip().startswith("|")]
        found.extend(" ".join(row.split()) for row in rows if not _TABLE_SEPARATOR.match(row))
        joined = " ".join(" ".join(prose).split())
        if joined:
            found.append(joined)
    return found


@pytest.fixture
def oneshot_text():
    return ONESHOT_SKILL.read_text(encoding="utf-8")


@pytest.fixture
def oneshot_headings(oneshot_text):
    lines = oneshot_text.splitlines()
    return [m.group(2).strip().lower() for _, m in _headings_outside_fences(lines)]


@pytest.fixture
def build_raw(oneshot_text):
    """Raw text of the build stage, line breaks kept, for table structure."""
    return read_section(oneshot_text, BUILD_HEADING)


@pytest.fixture
def sections_text(oneshot_text):
    """Collapsed text of the named sections, joined by a space."""

    def text_under(*titles):
        return " ".join(" ".join(read_section(oneshot_text, title).split()) for title in titles)

    return text_under


@pytest.fixture
def build_text(sections_text):
    """Collapsed text of the build stage."""
    return sections_text(BUILD_HEADING)


@pytest.fixture
def unit_with_in(oneshot_text):
    """True when one unit of any of the named sections matches every pattern."""

    def matches(titles, *patterns, flags=re.IGNORECASE):
        found = [unit for title in titles for unit in units(read_section(oneshot_text, title))]
        return any(all(re.search(p, unit, flags) for p in patterns) for unit in found)

    return matches


@pytest.fixture
def build_unit_with(unit_with_in):
    """True when one unit of the build stage matches every pattern."""

    def matches(*patterns, flags=re.IGNORECASE):
        return unit_with_in([BUILD_HEADING], *patterns, flags=flags)

    return matches
