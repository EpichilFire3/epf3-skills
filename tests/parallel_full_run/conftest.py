"""Reading the four instruction files behind the parallel full run.

Spec test-time-budget, Behaviour 1, 2, 3, 5, 6 and 7. Every seam is Markdown read as instructions by
an agent:

- skills/implement-tests/profiles/python-pytest.md, the pytest stack profile. Section "Commands, run
  by the orchestrator, never by the author" holds a table whose first column, headed "Step", names
  each command row.
- skills/implement-tests/profiles/typescript-jest.md, the jest stack profile, same section and table.
- skills/run-tests/SKILL.md, sections "Ledger", "Process" and "Report".
- skills/ship/SKILL.md, section "Process".

A section runs from its heading to the next heading of the same or a higher level; a `#` line inside
a fenced block is no heading. A unit is one prose paragraph, one heading, one list item, one table
row or one fenced block, whitespace collapsed. A table row's cells are split on `|` outside inline
code, so a pipe inside a command does not split it.
"""

import re
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
PYTEST_PROFILE = REPO / "skills" / "implement-tests" / "profiles" / "python-pytest.md"
JEST_PROFILE = REPO / "skills" / "implement-tests" / "profiles" / "typescript-jest.md"
RUN_TESTS_SKILL = REPO / "skills" / "run-tests" / "SKILL.md"
SHIP_SKILL = REPO / "skills" / "ship" / "SKILL.md"

COMMANDS = "Commands, run by the orchestrator, never by the author"
PROFILES = {"pytest": PYTEST_PROFILE, "jest": JEST_PROFILE}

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


def cells(row):
    """The cells of one table row, split on `|` outside inline code and not escaped."""
    parts = []
    current = []
    in_code = False
    for index, char in enumerate(row):
        if char == "`":
            in_code = not in_code
        if char == "|" and not in_code and (index == 0 or row[index - 1] != "\\"):
            parts.append("".join(current).strip())
            current = []
            continue
        current.append(char)
    parts.append("".join(current).strip())
    if parts and parts[0] == "":
        parts = parts[1:]
    if parts and parts[-1] == "":
        parts = parts[:-1]
    return parts


def step_cell(row):
    """The first cell of a table row, bold markers removed."""
    found = cells(row)
    return found[0].replace("*", "").strip() if found else ""


def command_rows(path):
    """The rows of the Commands section's table, header rows left out."""
    raw = read_section(path.read_text(encoding="utf-8"), COMMANDS)
    return [
        unit
        for unit in units(raw)
        if unit.startswith("|") and step_cell(unit).lower() != "step"
    ]


def any_unit_matches(found, *patterns, flags=re.IGNORECASE):
    return any(all(re.search(p, unit, flags) for p in patterns) for unit in found)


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
def row_step():
    """The Step cell of a Commands table row."""
    return step_cell


@pytest.fixture
def python_command_rows():
    """The Commands table rows of the pytest stack profile.

    Named without the `pytest_` prefix: pytest reads a conftest function so named as a hook.
    """
    return command_rows(PYTEST_PROFILE)


@pytest.fixture
def jest_command_rows():
    return command_rows(JEST_PROFILE)


@pytest.fixture
def profile_command_rows():
    """The Commands table rows of the stack profile named `pytest` or `jest`."""

    def rows_of(name):
        return command_rows(PROFILES[name])

    return rows_of


@pytest.fixture
def run_tests_text():
    return RUN_TESTS_SKILL.read_text(encoding="utf-8")


@pytest.fixture
def run_tests_process_text(run_tests_text):
    """Collapsed text of run-tests' Process section."""
    return " ".join(read_section(run_tests_text, "process").split())


@pytest.fixture
def run_tests_ledger_units(run_tests_text):
    return units(read_section(run_tests_text, "ledger"))


@pytest.fixture
def run_tests_report_units(run_tests_text):
    return units(read_section(run_tests_text, "report"))


@pytest.fixture
def python_full_run_units(run_tests_text):
    """Units of the whole pytest profile and of run-tests' Process, where the full run is defined."""
    profile = units(PYTEST_PROFILE.read_text(encoding="utf-8"))
    return profile + units(read_section(run_tests_text, "process"))


@pytest.fixture
def ship_process_text():
    """Collapsed text of ship's Process section."""
    return " ".join(read_section(SHIP_SKILL.read_text(encoding="utf-8"), "process").split())
