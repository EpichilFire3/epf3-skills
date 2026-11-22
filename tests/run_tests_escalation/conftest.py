"""Reading run-tests' escalation reference, its dispatch payloads and its loop.

Spec rerun-radius, Behaviour 29. Every seam is Markdown read as instructions by an agent:

- skills/run-tests/escalation.md, a lead paragraph and a bulleted list whose items open with bold
  titles, among them "After a failed hash check", "A failure that persisted" and "A failure first
  seen in round 3 or 4".
- skills/run-tests/triager-prompt.md, sections "CODE fix" and "TEST and HARNESS fix", each quoting
  rows of the model table as a Markdown table headed `| Row | Role | Named model | Licensed when |`,
  and each carrying a fenced payload template.
- skills/run-tests/SKILL.md, the loop.

The Markdown reader is the one in tests/parallel_full_run/conftest.py, loaded by path as
tests/serial_rerun/conftest.py does. A section runs from its heading to the next heading of the same
or a higher level; a `#` line inside a fenced block is no heading. A unit is one prose paragraph, one
heading, one list item, one table row or one fenced block, whitespace collapsed. A sentence is split
after a full stop or a semicolon.
"""

import importlib.util
import re
from pathlib import Path

import pytest

_READER_PATH = Path(__file__).resolve().parents[1] / "parallel_full_run" / "conftest.py"
_reader_spec = importlib.util.spec_from_file_location("run_tests_escalation_markdown_reader", _READER_PATH)
reader = importlib.util.module_from_spec(_reader_spec)
_reader_spec.loader.exec_module(reader)

read_section = reader.read_section
units = reader.units
sentences = reader.sentences
cells = reader.cells

REPO = reader.REPO
ESCALATION = REPO / "skills" / "run-tests" / "escalation.md"
TRIAGER_PROMPT = REPO / "skills" / "run-tests" / "triager-prompt.md"
RUN_TESTS_SKILL = reader.RUN_TESTS_SKILL


def _bare(cell):
    """A table cell without bold markers or backticks."""
    return cell.replace("*", "").replace("`", "").strip()


@pytest.fixture
def escalation_item():
    """The list item of escalation.md whose bold title opens with `title`, whitespace collapsed.

    An empty string when no item has that title, so a failing assertion says the item is missing.
    """
    found = units(ESCALATION.read_text(encoding="utf-8"))

    def item(title):
        opener = re.compile(r"^(?:[-*+]|\d+\.)\s+\*\*" + re.escape(title), re.IGNORECASE)
        return " ".join(unit for unit in found if opener.match(unit))

    return item


@pytest.fixture
def triager_section():
    """The raw text of one section of triager-prompt.md."""
    text = TRIAGER_PROMPT.read_text(encoding="utf-8")

    def section(title):
        return read_section(text, title)

    return section


@pytest.fixture
def model_rows(triager_section):
    """The model table rows quoted in one section of triager-prompt.md, as a set of (Row, Role, Named model).

    The header row, whose first cell is `Row`, is left out; cells lose bold markers and backticks.
    """

    def rows(title):
        found = set()
        for unit in units(triager_section(title)):
            if not unit.startswith("|"):
                continue
            row = [_bare(cell) for cell in cells(unit)]
            if row and row[0].lower() == "row":
                continue
            found.add(tuple(row[:3]))
        return found

    return rows


@pytest.fixture
def seam_sentences():
    """The sentences of escalation.md, triager-prompt.md and run-tests' SKILL.md, split unit by unit.

    Splitting within each unit keeps every table row its own sentence, so a header cell such as
    `Licensed when` never joins a data row.
    """
    found = []
    for path in (ESCALATION, TRIAGER_PROMPT, RUN_TESTS_SKILL):
        for unit in units(path.read_text(encoding="utf-8")):
            found.extend(sentences(unit))
    return found
