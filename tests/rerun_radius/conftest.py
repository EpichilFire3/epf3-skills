"""Reading the instruction files and the `## Agent workflow` blocks behind the wide run.

Spec rerun-radius, Behaviour 30, 36, 37 and 38. Every seam is Markdown read as instructions by an
agent:

- skills/setup-skills/SKILL.md, section "Onboard": the onboarding template of the `## Agent
  workflow` block sits in a fenced block there.
- skills/sync-skills/SKILL.md, section "6. Onboard drift" (its step number may change).
- skills/implement-tests/profiles/python-pytest.md and typescript-jest.md, section "Commands, run by
  the orchestrator, never by the author", a table with columns Step, Command, If absent.
- /home/sahil/projects/json-rag/CLAUDE.md, section "Agent workflow".

A section runs from its heading to the next heading of the same or a higher level; a `#` line inside
a fenced block is no heading. A unit is one prose paragraph, one heading, one list item, one table
row or one fenced block, whitespace collapsed. A table row's cells are split on `|` outside inline
code.
"""

import re
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
SETUP_SKILL = REPO / "skills" / "setup-skills" / "SKILL.md"
SYNC_SKILL = REPO / "skills" / "sync-skills" / "SKILL.md"
PROFILES = {
    "python-pytest": REPO / "skills" / "implement-tests" / "profiles" / "python-pytest.md",
    "typescript-jest": REPO / "skills" / "implement-tests" / "profiles" / "typescript-jest.md",
}
JSON_RAG_CLAUDE = Path("/home/sahil/projects/json-rag/CLAUDE.md")

COMMANDS = r"^commands, run by the orchestrator, never by the author$"
ONBOARD = r"^onboard$"
NOT_YET = r"^not yet$"
ONBOARD_DRIFT = r"^(\d+\.\s*)?onboard drift$"
AGENT_WORKFLOW = r"^agent workflow$"
AGENT_WORKFLOW_LINE = "## Agent workflow"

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


def _spans(lines, pattern):
    """(start, end) of every heading whose title matches `pattern`, through its section."""
    fenced = _fence_flags(lines)
    headings = [
        (index, match)
        for index, match in ((i, _HEADING.match(line)) for i, line in enumerate(lines))
        if match and not fenced[index]
    ]
    found = []
    for position, (index, match) in enumerate(headings):
        if not re.search(pattern, match.group(2).strip(), re.IGNORECASE):
            continue
        level = len(match.group(1))
        end = len(lines)
        for later, later_match in headings[position + 1 :]:
            if len(later_match.group(1)) <= level:
                end = later
                break
        found.append((index, end))
    return found


def sections_where(text, pattern):
    """The raw text under every heading whose title matches `pattern`."""
    lines = text.splitlines()
    return ["\n".join(lines[start + 1 : end]) for start, end in _spans(lines, pattern)]


def without_subsections(raw, pattern):
    """`raw` with every subsection whose heading matches `pattern`, heading included, cut out."""
    lines = raw.splitlines()
    cut = set()
    for start, end in _spans(lines, pattern):
        cut.update(range(start, end))
    return "\n".join(line for index, line in enumerate(lines) if index not in cut)


def fenced_blocks(raw):
    """The inner lines of every fenced block of `raw`, fence markers left out."""
    lines = raw.splitlines()
    blocks = []
    current = None
    fence = None
    for line in lines:
        marker = _FENCE.match(line)
        if marker and fence is None:
            fence = marker.group(1)[0]
            current = []
            continue
        if marker and marker.group(1)[0] == fence:
            blocks.append(current)
            fence = None
            current = None
            continue
        if current is not None:
            current.append(line)
    return blocks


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


def plain(unit):
    """`unit` with backticks and bold markers removed and whitespace collapsed."""
    return " ".join(unit.replace("`", "").replace("**", "").split())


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


def _command_rows(path):
    raw = "\n".join(sections_where(path.read_text(encoding="utf-8"), COMMANDS))
    return [
        unit
        for unit in units(raw)
        if unit.startswith("|") and cells(unit) and plain(cells(unit)[0]).lower() != "step"
    ]


def _onboard_raw():
    raw = "\n".join(sections_where(SETUP_SKILL.read_text(encoding="utf-8"), ONBOARD))
    return without_subsections(raw, NOT_YET)


def _entries(lines):
    """The entries of a fenced block's lines: a line indented deeper than the entry it follows, and
    not starting a list item, continues that entry; a blank line ends an entry. Stripped."""
    found = []
    base = None
    for line in lines:
        if not line.strip():
            base = None
            continue
        indent = len(line) - len(line.lstrip())
        if found and base is not None and indent > base and not _LIST_ITEM.match(line):
            found[-1] = found[-1] + " " + line.strip()
            continue
        found.append(line.strip())
        base = indent
    return found


@pytest.fixture
def onboard_template_entries():
    """The entries of the fenced block or blocks in setup-skills' Onboard section (its Not yet
    subsection cut out) that carry a `## Agent workflow` line, in order."""
    return [
        entry
        for block in fenced_blocks(_onboard_raw())
        if any(line.strip() == AGENT_WORKFLOW_LINE for line in block)
        for entry in _entries(block)
    ]


@pytest.fixture
def onboard_prose_units():
    """Plain units of setup-skills' Onboard section outside its fenced blocks."""
    return [plain(unit) for unit in units(_onboard_raw()) if not _FENCE.match(unit)]


@pytest.fixture
def onboard_drift_units():
    """Plain units of sync-skills' Onboard drift section."""
    text = SYNC_SKILL.read_text(encoding="utf-8")
    return [plain(unit) for raw in sections_where(text, ONBOARD_DRIFT) for unit in units(raw)]


@pytest.fixture(params=sorted(PROFILES), ids=sorted(PROFILES))
def profile_rows(request):
    """The Commands table rows of one stack profile, header rows left out, each split into its
    plain cells."""
    return [[plain(cell) for cell in cells(row)] for row in _command_rows(PROFILES[request.param])]


@pytest.fixture
def json_rag_block_units():
    """Plain units of json-rag's `## Agent workflow` section: one per bulleted line, wrapped lines
    joined."""
    text = JSON_RAG_CLAUDE.read_text(encoding="utf-8")
    return [plain(unit) for raw in sections_where(text, AGENT_WORKFLOW) for unit in units(raw)]
