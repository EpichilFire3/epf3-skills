"""Reading the implementer's instructions behind its verification.

Spec rerun-radius, Behaviour 10 and 16. Every seam is Markdown read as instructions by an agent:

- skills/implement/worker.md, the implementer worker document. Section "Process" is a numbered step
  list with bold step titles, one of them "Verify."; section "Ledger" names what the worker's ledger
  holds; section "Report" holds the IMPLEMENTED block.
- agents/implementer.md, the implementer subagent's system prompt. Sections "Fix rounds" and
  "Report".
- skills/implement/profiles/python-fastapi.md, typescript-nestjs.md, typescript-nextjs.md and
  typescript-react-vite.md, the implement stack profiles. Section "Verify" holds a table with
  columns Step, Command, If absent.

The section, unit and cell readers are tests/parallel_full_run/conftest.py's, loaded by path the way
tests/suite_history/conftest.py loads them. A section runs from its heading to the next heading of
the same or a higher level. A unit is one prose paragraph, one heading, one list item, one table row
or one fenced block, whitespace collapsed; its sentences split after a full stop or a semicolon.
"""

import importlib.util
import re
from pathlib import Path

import pytest

_READER_PATH = Path(__file__).resolve().parents[1] / "parallel_full_run" / "conftest.py"
_reader_spec = importlib.util.spec_from_file_location("implementer_verify_markdown_reader", _READER_PATH)
reader = importlib.util.module_from_spec(_reader_spec)
_reader_spec.loader.exec_module(reader)

REPO = reader.REPO
WORKER = REPO / "skills" / "implement" / "worker.md"
IMPLEMENTER = REPO / "agents" / "implementer.md"
IMPLEMENT_PROFILES = {
    name: REPO / "skills" / "implement" / "profiles" / f"{name}.md"
    for name in ("python-fastapi", "typescript-nestjs", "typescript-nextjs", "typescript-react-vite")
}

_STEP = re.compile(r"^(\s*)\d+\.\s+")

# A sentence naming a full run is excused when it negates it, names the wide run's
# `Wide-run command` fallback, or describes another stage's run (ledger, Rulings).
NEGATION = r"\b(not|never|no|none|nor|without|instead|rather than|in place of|no longer)\b|n't\b"
FALLBACK = r"Wide-run command|\bfall(s|ing)?\s+back\b|\bfallback\b"
OTHER_STAGE = r"\brun-tests\b|\bship\b|\bRelease\b|\bmerge into main\b|\bbefore main\b"
EXCUSES = (NEGATION, FALLBACK, OTHER_STAGE)


def plain(unit):
    """`unit` with backticks and bold markers removed and whitespace collapsed."""
    return " ".join(unit.replace("`", "").replace("**", "").split())


def sentences_of(raw):
    """The sentences of every unit of `raw`, each unit made plain first."""
    return [sentence for unit in reader.units(raw) for sentence in reader.sentences(plain(unit))]


def step_raw(raw, title):
    """The raw lines of the numbered step whose bold title starts with `title`, up to the next step
    at the same or a shallower indent; empty when there is none."""
    lines = raw.splitlines()
    fenced = reader._fence_flags(lines)
    heading = re.compile(r"^(\s*)\d+\.\s+\*\*\s*" + re.escape(title) + r"\b", re.IGNORECASE)
    start = None
    indent = 0
    for index, line in enumerate(lines):
        found = None if fenced[index] else heading.match(line)
        if found:
            start = index
            indent = len(found.group(1))
            break
    if start is None:
        return ""
    end = len(lines)
    for index in range(start + 1, len(lines)):
        found = None if fenced[index] else _STEP.match(lines[index])
        if found and len(found.group(1)) <= indent:
            end = index
            break
    return "\n".join(lines[start:end])


def unexcused(sentences, *patterns):
    """The sentences matching every pattern and none of the excuses, case-insensitive."""
    return [
        sentence
        for sentence in sentences
        if all(re.search(pattern, sentence, re.IGNORECASE) for pattern in patterns)
        and not any(re.search(excuse, sentence, re.IGNORECASE) for excuse in EXCUSES)
    ]


def matches(found, *patterns):
    """True when one of `found` matches every pattern, case-insensitive."""
    return reader.any_unit_matches(found, *patterns)


@pytest.fixture
def unexcused_sentences():
    """The sentences matching every given pattern and none of the excuses."""
    return unexcused


@pytest.fixture
def any_matches():
    """True when one of the given units or sentences matches every pattern, case-insensitive."""
    return matches


@pytest.fixture
def worker_text():
    return WORKER.read_text(encoding="utf-8")


@pytest.fixture
def worker_process_raw(worker_text):
    return reader.read_section(worker_text, "process")


@pytest.fixture
def worker_process_units(worker_process_raw):
    """The plain units of the worker's Process section."""
    return [plain(unit) for unit in reader.units(worker_process_raw)]


@pytest.fixture
def worker_process_sentences(worker_process_raw):
    return sentences_of(worker_process_raw)


@pytest.fixture
def verify_step_text(worker_process_raw):
    """The plain, collapsed text of the worker's Verify step."""
    return plain(step_raw(worker_process_raw, "Verify"))


@pytest.fixture
def verify_step_sentences(worker_process_raw):
    return sentences_of(step_raw(worker_process_raw, "Verify"))


@pytest.fixture
def worker_ledger_units(worker_text):
    """The plain units of the worker's Ledger section."""
    return [plain(unit) for unit in reader.units(reader.read_section(worker_text, "ledger"))]


@pytest.fixture
def worker_section_sentences(worker_text):
    """The sentences of one section of the worker document."""

    def section(title):
        return sentences_of(reader.read_section(worker_text, title))

    return section


@pytest.fixture
def implementer_text():
    return IMPLEMENTER.read_text(encoding="utf-8")


@pytest.fixture
def implementer_section_sentences(implementer_text):
    """The sentences of one section of the implementer's system prompt."""

    def section(title):
        return sentences_of(reader.read_section(implementer_text, title))

    return section


@pytest.fixture(params=sorted(IMPLEMENT_PROFILES), ids=sorted(IMPLEMENT_PROFILES))
def verify_step_cells(request):
    """The plain Step cells of one implement stack profile's Verify table, header rows left out."""
    raw = reader.read_section(IMPLEMENT_PROFILES[request.param].read_text(encoding="utf-8"), "verify")
    rows = [unit for unit in reader.units(raw) if unit.startswith("|")]
    steps = [plain(reader.step_cell(row)) for row in rows]
    return [step for step in steps if step.lower() != "step"]
