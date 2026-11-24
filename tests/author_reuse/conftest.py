"""Reading the four instruction files behind the test author's `existing` rows and input-size rule.

Spec test-time-budget, Behaviour 17 to 22 and Failure 31 and 32. Every seam is Markdown read as
instructions by an agent:

- agents/test-author.md, the test-author agent definition: YAML frontmatter between `---` lines,
  then a body with sections "The plan-and-matrix table", "Invariants", "Report" and others.
- skills/implement-tests/SKILL.md, section "Process", step "Matrix check".
- skills/run-tests/SKILL.md, section "Process", step "Run".
- skills/implement-tests/profiles/core.md, the core test profile, rules numbered across sections.

A section runs from its heading to the next heading of the same or a higher level; a `#` line inside
a fenced block is no heading. A unit is one prose paragraph, one heading, one list item, one table row or one
fenced block, whitespace collapsed, so a phrase matches wherever the wording wraps and one numbered
rule is matched on its own, never against its neighbours. A step is a top-level numbered item found
by its bold title, so renumbering does not move it.
"""

import re
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
TEST_AUTHOR = REPO / "agents" / "test-author.md"
IMPLEMENT_TESTS_SKILL = REPO / "skills" / "implement-tests" / "SKILL.md"
RUN_TESTS_SKILL = REPO / "skills" / "run-tests" / "SKILL.md"
CORE_PROFILE = REPO / "skills" / "implement-tests" / "profiles" / "core.md"

# The status as the spec writes it, or named as a row or status in prose.
EXISTING = r"`existing`|\bexisting\s+(rows?|status)\b"

_HEADING = re.compile(r"^(#{1,6})\s+(.*?)\s*#*\s*$")
_FENCE = re.compile(r"^\s*(`{3,}|~{3,})")
_LIST_ITEM = re.compile(r"^\s*(\d+\.|[-*])\s+")
_TABLE_SEPARATOR = re.compile(r"^\|[\s:|-]+\|$")


def _fence_flags(lines):
    """For each line, True when it is a fence marker or inside a fenced block."""
    flags = []
    fence = None
    for line in lines:
        marker = _FENCE.match(line)
        if marker:
            if fence is None:
                fence = marker.group(1)[0]
            elif marker.group(1)[0] == fence:
                fence = None
            flags.append(True)
            continue
        flags.append(fence is not None)
    return flags


def _body(text):
    """The text after the YAML frontmatter, or the whole text when there is none."""
    lines = text.splitlines()
    if lines and lines[0].strip() == "---" and "---" in [line.strip() for line in lines[1:]]:
        end = [line.strip() for line in lines].index("---", 1)
        return "\n".join(lines[end + 1 :])
    return text


def read_section(text, title):
    """The raw text under the heading `title`, up to the next heading of the same or higher level."""
    lines = text.splitlines()
    fenced = _fence_flags(lines)
    headings = [
        (index, match)
        for index, match in ((i, _HEADING.match(line)) for i, line in enumerate(lines))
        if match and not fenced[index]
    ]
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


def units(raw):
    """Prose paragraphs, list items, table rows and fenced blocks of `raw`, whitespace collapsed."""
    lines = raw.splitlines()
    fenced = _fence_flags(lines)
    found = []
    current = []

    def close():
        joined = " ".join(" ".join(current).split())
        if joined:
            found.append(joined)
        current.clear()

    in_fence = False
    for line, is_fenced in zip(lines, fenced):
        if is_fenced:
            if not in_fence:
                close()
                in_fence = True
            current.append(line)
            continue
        if in_fence:
            close()
            in_fence = False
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
                found.append(" ".join(stripped.split()))
        elif _LIST_ITEM.match(line):
            close()
            current.append(line)
        else:
            current.append(line)
    close()
    return found


def sentences(text):
    """Sentences of collapsed text, split after a full stop or semicolon."""
    return [part for part in re.split(r"(?<=[.;])\s+", " ".join(text.split())) if part]


def step(process_raw, title):
    """The collapsed text of the numbered step whose bold title is `title`, or "" when absent."""
    return " ".join(step_raw(process_raw, title).split())


def step_raw(process_raw, title):
    """The raw lines of the numbered step whose bold title is `title`, or "" when absent."""
    lines = process_raw.splitlines()
    opening = re.compile(rf"^(\s*)\d+\.\s+\*\*{re.escape(title)}[.:]?\*\*", re.IGNORECASE)
    start = None
    indent = 0
    for index, line in enumerate(lines):
        match = opening.match(line)
        if match:
            start = index
            indent = len(match.group(1))
            break
    if start is None:
        return ""
    collected = [lines[start]]
    for line in lines[start + 1 :]:
        match = re.match(r"^(\s*)\d+\.\s", line)
        if match and len(match.group(1)) <= indent:
            break
        collected.append(line)
    return "\n".join(collected)


def any_unit_matches(found, *patterns, flags=re.IGNORECASE):
    return any(all(re.search(p, unit, flags) for p in patterns) for unit in found)


@pytest.fixture
def existing_status():
    """The regex for the `existing` status; tests take it as a fixture, never by importing conftest."""
    return EXISTING


@pytest.fixture
def unit_matches():
    """True when one of the given units matches every pattern, case-insensitive by default."""
    return any_unit_matches


@pytest.fixture
def sentence_matches():
    """True when one sentence of the given collapsed text matches every pattern."""

    def matches(text, *patterns, flags=re.IGNORECASE):
        return any_unit_matches(sentences(text), *patterns, flags=flags)

    return matches


@pytest.fixture
def author_body():
    return _body(TEST_AUTHOR.read_text(encoding="utf-8"))


@pytest.fixture
def author_units(author_body):
    return units(author_body)


@pytest.fixture
def author_section_units(author_body):
    """Units of the named section of the test-author body."""

    def units_under(title):
        return units(read_section(author_body, title))

    return units_under


@pytest.fixture
def author_section_text(author_body):
    """Collapsed text of the named section of the test-author body."""

    def text_under(title):
        return " ".join(read_section(author_body, title).split())

    return text_under


@pytest.fixture
def matrix_check_step():
    process = read_section(IMPLEMENT_TESTS_SKILL.read_text(encoding="utf-8"), "process")
    return step(process, "Matrix check")


@pytest.fixture
def run_tests_process():
    return read_section(RUN_TESTS_SKILL.read_text(encoding="utf-8"), "process")


@pytest.fixture
def run_step(run_tests_process):
    return step(run_tests_process, "Run")


@pytest.fixture
def profile_rules():
    """The numbered rules of the core test profile, each collapsed, its number kept."""
    found = units(CORE_PROFILE.read_text(encoding="utf-8"))
    return [unit for unit in found if re.match(r"^\d+\.\s", unit)]
