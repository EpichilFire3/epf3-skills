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
tests/suite_history/conftest.py loads them; the numbered-step reader is tests/author_reuse/conftest.py's
`step`, loaded the same way. A section runs from its heading to the next heading of the same or a
higher level. A unit is one prose paragraph, one heading, one list item, one table row or one fenced
block, whitespace collapsed; its sentences split after a full stop or a semicolon. A step is a
numbered item found by its bold title, up to the next step at the same or a shallower indent.
"""

import importlib.util
import re
from pathlib import Path

import pytest


def _load(folder, name):
    """The conftest of tests/<folder>, loaded by path under the module name `name`."""
    path = Path(__file__).resolve().parents[1] / folder / "conftest.py"
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


reader = _load("parallel_full_run", "implementer_verify_markdown_reader")
step = _load("author_reuse", "implementer_verify_step_reader").step

unit_matches = reader.unit_matches

REPO = reader.REPO
WORKER = REPO / "skills" / "implement" / "worker.md"
IMPLEMENTER = REPO / "agents" / "implementer.md"
IMPLEMENT_PROFILES = {
    name: REPO / "skills" / "implement" / "profiles" / f"{name}.md"
    for name in ("python-fastapi", "typescript-nestjs", "typescript-nextjs", "typescript-react-vite")
}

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


def unexcused(sentences, *patterns):
    """The sentences matching every pattern and none of the excuses, case-insensitive."""
    return [
        sentence
        for sentence in sentences
        if all(re.search(pattern, sentence, re.IGNORECASE) for pattern in patterns)
        and not any(re.search(excuse, sentence, re.IGNORECASE) for excuse in EXCUSES)
    ]


@pytest.fixture
def unexcused_sentences():
    """The sentences matching every given pattern and none of the excuses."""
    return unexcused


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
def verify_step_sentences(worker_process_raw):
    """The sentences of the worker's Verify step, its collapsed text made plain first."""
    return reader.sentences(plain(step(worker_process_raw, "Verify")))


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
