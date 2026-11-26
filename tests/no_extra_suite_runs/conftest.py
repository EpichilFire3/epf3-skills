"""Reading ship's instructions and every skill line that names a coverage command.

Ticket #184, criteria 1 and 6. Every seam is Markdown or Python read as text:

- skills/ship/SKILL.md, the whole file, read as plain units (one prose paragraph, one heading, one list
  item, one table row or one fenced block, whitespace collapsed, backticks and bold markers removed).
- every `.md` and `.py` file under skills/ and docs/, scanned line by line for a coverage command.

The unit reader is tests/parallel_full_run/conftest.py's, loaded by path, as tests/ship_reuse_by_tree
does.

A coverage command is a line naming a coverage flag or tool (`--cov`, `--coverage`, `coverage run`,
`coverage report`, `nyc`, `c8`, and the like) together with a test runner (pytest, jest, vitest, mocha,
npm, npx, yarn, pnpm, `python -m`, `uv run`, or the coverage tool itself). In Markdown only the text in
backticks or in a fenced block is a command; prose about a coverage run is not. A command line that
continues with a trailing backslash is one line. A line that forbids the command (a negator such as
never, not, no, forbidden) is not a command it runs.
"""

import importlib.util
import re
from pathlib import Path

import pytest

_READER_PATH = Path(__file__).resolve().parents[1] / "parallel_full_run" / "conftest.py"
_reader_spec = importlib.util.spec_from_file_location("no_extra_suite_runs_markdown_reader", _READER_PATH)
reader = importlib.util.module_from_spec(_reader_spec)
_reader_spec.loader.exec_module(reader)

unit_matches = reader.unit_matches

REPO = reader.REPO
SHIP_SKILL = reader.SHIP_SKILL

SCAN_ROOTS = ("skills", "docs")
SCAN_SUFFIXES = (".md", ".py")
SLOT_WRAPPER = "epf3-slot"

COVERAGE_TOOL = re.compile(
    r"(?<![\w-])(--cov(?![\w])|--coverage\b|coverage\s+(run|report|html|xml|combine|erase)\b|nyc\b|c8\b)"
)
TEST_RUNNER = re.compile(
    r"(?<![\w-])(pytest|jest|vitest|mocha|npm|npx|yarn|pnpm|uv\s+run|python3?\s+-m|nyc|c8|coverage\s+run)(?![\w-])"
)
FORBIDDEN = re.compile(r"\b(no|not|never|nor|without|forbidden|forbids?|prohibit\w*)\b|n't\b", re.IGNORECASE)
BACKTICK_SPAN = re.compile(r"`([^`]+)`")


def _plain(unit):
    return " ".join(unit.replace("`", "").replace("**", "").split())


def _logical_lines(lines):
    """(first line number, text) of each line, a trailing-backslash line joined to the next."""
    joined = []
    current = []
    first = 0
    for number, line in enumerate(lines, start=1):
        if not current:
            first = number
        current.append(line.rstrip("\\ \t") if line.rstrip().endswith("\\") else line)
        if not line.rstrip().endswith("\\"):
            joined.append((first, " ".join(part.strip() for part in current)))
            current = []
    if current:
        joined.append((first, " ".join(part.strip() for part in current)))
    return joined


def _names_a_coverage_command(text):
    return bool(COVERAGE_TOOL.search(text) and TEST_RUNNER.search(text))


def coverage_command_lines(path):
    """The (line number, text) of each line of `path` that names a coverage command it runs."""
    lines = path.read_text(encoding="utf-8").splitlines()
    if path.suffix == ".py":
        return [(number, text) for number, text in _logical_lines(lines) if _names_a_coverage_command(text)]
    fenced = reader._fence_flags(lines)
    fenced_numbers = {index + 1 for index, is_fenced in enumerate(fenced) if is_fenced}
    found = []
    for number, text in _logical_lines(lines):
        if number in fenced_numbers:
            if _names_a_coverage_command(text) and not text.lstrip().startswith(("```", "~~~")):
                found.append((number, text))
        else:
            spans = " ".join(BACKTICK_SPAN.findall(text))
            if _names_a_coverage_command(spans) and not FORBIDDEN.search(text):
                found.append((number, text))
    return found


@pytest.fixture
def ship_units():
    return [_plain(unit) for unit in reader.units(SHIP_SKILL.read_text(encoding="utf-8"))]


@pytest.fixture
def coverage_commands_outside_the_slot_wrapper():
    """`path:line: text` for every skill or doc line that names a coverage command without epf3-slot."""
    offenders = []
    for root in SCAN_ROOTS:
        for path in sorted((REPO / root).rglob("*")):
            if path.suffix not in SCAN_SUFFIXES or "__pycache__" in path.parts or not path.is_file():
                continue
            for number, text in coverage_command_lines(path):
                if SLOT_WRAPPER not in text:
                    offenders.append(f"{path.relative_to(REPO)}:{number}: {text.strip()}")
    return offenders
