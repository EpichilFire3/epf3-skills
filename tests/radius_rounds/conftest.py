"""Reading the instructions behind run-tests' rounds: radius runs, the wide run when due, green.

Spec rerun-radius, Behaviour 12, 14, 15, 17, 20 and 25. Every seam is Markdown read as instructions
by an agent:

- skills/run-tests/SKILL.md, section "Process", numbered step 4 (bold title "Run"), whose
  bold-labelled paragraphs include "The radius run.", "The wide run, when due." and "New-test time,
  from the first radius run.".
- skills/run-tests/SKILL.md, section "Ledger", a fenced ROUND block, each row a lowercase label then
  its value; a row may run onto unlabelled, deeper-indented continuation lines (the radius row does).
- skills/run-tests/SKILL.md, section "Report", a fenced TESTS RUN block and the paragraphs under it.
- skills/implement/ledger.md, section "Header".
- the two stack profiles, section "Commands, run by the orchestrator, never by the author".
- skills/implement-tests/surface-bundle.md, section "What the bundle carries", the Runner row.
- skills/run-tests/triager-prompt.md and agents/test-author.md, whole files.

The Markdown reader is the one in tests/parallel_full_run/conftest.py, loaded by path as
tests/serial_rerun/conftest.py does. A section runs from its heading to the next heading of the same
or a higher level; a `#` line inside a fenced block is no heading. A unit is one prose paragraph, one
heading, one list item, one table row or one fenced block, whitespace collapsed. A step is a
top-level numbered item found by its bold title. A labelled paragraph is the unit of the step that
opens with the bold label, through the units before the next unit that opens in bold.
"""

import importlib.util
import re
from pathlib import Path

import pytest

_READER_PATH = Path(__file__).resolve().parents[1] / "parallel_full_run" / "conftest.py"
_reader_spec = importlib.util.spec_from_file_location("radius_rounds_markdown_reader", _READER_PATH)
reader = importlib.util.module_from_spec(_reader_spec)
_reader_spec.loader.exec_module(reader)

read_section = reader.read_section
units = reader.units
sentences = reader.sentences
cells = reader.cells
step_cell = reader.step_cell
command_rows = reader.command_rows
any_unit_matches = reader.any_unit_matches
unit_matches = reader.unit_matches
sentence_matches = reader.sentence_matches
run_tests_text = reader.run_tests_text

REPO = reader.REPO
PROFILES = {"pytest": reader.PYTEST_PROFILE, "jest": reader.JEST_PROFILE}
IMPLEMENT_LEDGER = REPO / "skills" / "implement" / "ledger.md"
SURFACE_BUNDLE = REPO / "skills" / "implement-tests" / "surface-bundle.md"
TRIAGER_PROMPT = REPO / "skills" / "run-tests" / "triager-prompt.md"
TEST_AUTHOR = REPO / "agents" / "test-author.md"

# The ROUND block's row labels, as the bundle lists them.
ROUND_LABELS = [
    "radius",
    "wide",
    "plugin check",
    "runner",
    "slowest",
    "suite",
    "new-test",
    "serial rerun",
    "test-unslop",
    "hashes",
    "domains",
    "triage",
    "dispatch",
    "hash check",
    "result",
]

_FENCE = re.compile(r"^\s*(`{3,}|~{3,})")
_LIST_MARKER = re.compile(r"^(\d+\.|[-*+])\s+")


def _step_raw(process_raw, title):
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


def _opens_in_bold(unit):
    return _LIST_MARKER.sub("", unit, count=1).startswith("**")


def _fenced_blocks(raw):
    """The inner lines of every fenced block of `raw`, fence markers left out."""
    blocks = []
    current = None
    fence = None
    for line in raw.splitlines():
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


@pytest.fixture
def run_step_units(run_tests_text):
    """The units of run-tests' Process step "Run"."""
    return units(_step_raw(read_section(run_tests_text, "process"), "Run"))


@pytest.fixture
def run_paragraph(run_step_units):
    """The collapsed text of the labelled paragraph of step "Run" whose bold label opens with
    `label`, through the units before the next bold opening; "" when no paragraph has that label."""

    def paragraph(label):
        opener = re.compile(r"^\*\*\s*" + re.escape(label), re.IGNORECASE)
        collected = []
        inside = False
        for unit in run_step_units:
            stripped = _LIST_MARKER.sub("", unit, count=1)
            if _opens_in_bold(unit):
                inside = opener.match(stripped) is not None
            if inside:
                collected.append(stripped)
        return " ".join(collected)

    return paragraph


@pytest.fixture
def round_block_lines(run_tests_text):
    """The lines of the fenced block or blocks in run-tests' Ledger section that hold `ROUND`."""
    blocks = _fenced_blocks(read_section(run_tests_text, "ledger"))
    return [line for block in blocks if any("ROUND" in line for line in block) for line in block]


@pytest.fixture
def round_labels(round_block_lines):
    """The ROUND block row labels, of the bundle's list, that open a line of the block."""
    found = []
    for label in ROUND_LABELS:
        pattern = re.compile(r"^\s*" + re.escape(label) + r"(?![\w-])")
        if any(pattern.match(line) for line in round_block_lines):
            found.append(label)
    return found


def _indent(line):
    return len(line) - len(line.lstrip())


def _opens_with_a_round_label(line):
    return any(re.match(r"^\s*" + re.escape(label) + r"(?![\w-])", line) for label in ROUND_LABELS)


@pytest.fixture
def round_row(round_block_lines):
    """The value of the first ROUND block row opening with `label`, label cut off; "" when none.

    A row is its label line plus the unlabelled continuation lines below it that are indented deeper
    than the label line, up to a blank line or the next labelled line."""

    def row(label):
        pattern = re.compile(r"^\s*" + re.escape(label) + r"(?![\w-])\s*:?\s*(.*)$")
        for index, line in enumerate(round_block_lines):
            match = pattern.match(line)
            if not match:
                continue
            parts = [match.group(1)]
            for follow in round_block_lines[index + 1 :]:
                if not follow.strip() or _indent(follow) <= _indent(line) or _opens_with_a_round_label(follow):
                    break
                parts.append(follow)
            return " ".join(" ".join(parts).split())
        return ""

    return row


@pytest.fixture
def report_units(run_tests_text):
    """The units of run-tests' Report section: the TESTS RUN block and the paragraphs under it."""
    return units(read_section(run_tests_text, "report"))


@pytest.fixture
def ledger_header_units():
    """The units of skills/implement/ledger.md's Header section: the template and its bullets."""
    return units(read_section(IMPLEMENT_LEDGER.read_text(encoding="utf-8"), "header"))


@pytest.fixture
def profile_steps():
    """The plain Step cells of the Commands table of the profile named `pytest` or `jest`."""

    def steps(name):
        return [step_cell(row).replace("`", "") for row in command_rows(PROFILES[name])]

    return steps


@pytest.fixture
def profile_rows_named():
    """The Commands table rows of the profile named `pytest` or `jest` whose Step cell matches `pattern`."""

    def rows(name, pattern):
        return [row for row in command_rows(PROFILES[name]) if re.search(pattern, step_cell(row), re.IGNORECASE)]

    return rows


@pytest.fixture
def runner_row():
    """The Runner row of surface-bundle.md's "What the bundle carries" table, cells joined by ` | `,
    backticks and bold markers removed; "" when there is none."""
    raw = read_section(SURFACE_BUNDLE.read_text(encoding="utf-8"), "what the bundle carries")
    for unit in units(raw):
        if not unit.startswith("|"):
            continue
        row = [cell.replace("`", "").replace("*", "").strip() for cell in cells(unit)]
        if row and row[0].lower() == "runner":
            return " | ".join(row)
    return ""


@pytest.fixture
def glossary_file_units():
    """The units of triager-prompt.md or agents/test-author.md, by the name `triager` or `author`."""
    paths = {"triager": TRIAGER_PROMPT, "author": TEST_AUTHOR}

    def found(name):
        return units(paths[name].read_text(encoding="utf-8"))

    return found
