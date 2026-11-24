"""Reading diagnose's instructions behind how it verifies a fix and what it records.

Spec rerun-radius, Behaviour 23 and 22, and the technical constraint that a full run MUST NOT run
for diagnose. Every seam is Markdown read as instructions by an agent:

- skills/diagnose/SKILL.md, section "Process", numbered steps found by bold title: "Verify, here."
  (bold-labelled bullets), "Fix review." and "Commit.".
- skills/diagnose/SKILL.md, sections "Ledger" (paragraphs and a bold "Resume." paragraph) and
  "Report" (a fenced DIAGNOSED block).
- skills/diagnose/fixing.md, section "Applying it".

The section, unit and sentence readers are tests/parallel_full_run/conftest.py's and the step reader
is tests/author_reuse/conftest.py's `step_raw`, loaded by path the way
tests/implementer_verify/conftest.py loads them. A section runs from its heading to the next heading
of the same or a higher level. A unit is one prose paragraph, one heading, one list item, one table
row or one fenced block, whitespace collapsed; its sentences split after a full stop or a semicolon.
A step is a numbered item found by its bold title, up to the next step at the same or a shallower
indent.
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


reader = _load("parallel_full_run", "diagnose_verify_markdown_reader")
step_raw = _load("author_reuse", "diagnose_verify_step_reader").step_raw

unit_matches = reader.unit_matches

REPO = reader.REPO
DIAGNOSE_SKILL = REPO / "skills" / "diagnose" / "SKILL.md"
FIXING = REPO / "skills" / "diagnose" / "fixing.md"

WORKER = REPO / "skills" / "implement" / "worker.md"

VERIFY_STEP = "Verify, here"
WORKER_VERIFY_STEP = "Verify"
FIX_REVIEW_STEP = "Fix review"
COMMIT_STEP = "Commit"

FULL_RUN = r"\bfull[- ](run|suite)s?\b|\bfull test suite\b|\bwhole (test )?suite\b|\bentire (test )?suite\b"

# A sentence naming a full run is excused when a negator stands within four words before it, when
# the full run is the run displaced, or when it names another stage, whose full run the constraint
# allows (Behaviour 21).
NEGATED = r"(\b(not|never|no|nor|without)\b|n't\b)(\W+\w+){0,4}?\W+(" + FULL_RUN + ")"
DISPLACED = r"\b(instead of|rather than|in place of)\s+(an?\s+|the\s+)?(" + FULL_RUN + ")"
OTHER_STAGE = r"\bRelease\b|\bmerges? into main\b|\bbefore main\b|\bhotfix\b|\bdevops\b"
EXCUSES = (NEGATED, DISPLACED, OTHER_STAGE)


def plain(unit):
    """`unit` with backticks and bold markers removed and whitespace collapsed."""
    return " ".join(unit.replace("`", "").replace("**", "").split())


def plain_units(raw):
    return [plain(unit) for unit in reader.units(raw)]


def sentences_of(raw):
    """The sentences of every unit of `raw`, each unit made plain first."""
    return [sentence for unit in plain_units(raw) for sentence in reader.sentences(unit)]


@pytest.fixture
def diagnose_text():
    return DIAGNOSE_SKILL.read_text(encoding="utf-8")


@pytest.fixture
def diagnose_process_raw(diagnose_text):
    return reader.read_section(diagnose_text, "process")


@pytest.fixture
def diagnose_process_units(diagnose_process_raw):
    """The plain units of diagnose's Process section."""
    return plain_units(diagnose_process_raw)


@pytest.fixture
def verify_step_units(diagnose_process_raw):
    """The plain units of diagnose's Process step "Verify, here.": its opening line and bullets."""
    return plain_units(step_raw(diagnose_process_raw, VERIFY_STEP))


@pytest.fixture
def worker_verify_step_units():
    """The plain units of the implementer worker's Process step "Verify.", which diagnose's verify
    step points to as `worker.md` step 6, Test runs."""
    worker_text = WORKER.read_text(encoding="utf-8")
    return plain_units(step_raw(reader.read_section(worker_text, "process"), WORKER_VERIFY_STEP))


@pytest.fixture
def verify_step_sentences(verify_step_units):
    return [sentence for unit in verify_step_units for sentence in reader.sentences(unit)]


@pytest.fixture
def diagnose_ledger_units(diagnose_text):
    """The plain units of diagnose's Ledger section."""
    return plain_units(reader.read_section(diagnose_text, "ledger"))


@pytest.fixture
def diagnose_place_sentences(diagnose_text, diagnose_process_raw):
    """The sentences of one named place of diagnose's verification path."""
    fixing_text = FIXING.read_text(encoding="utf-8")
    places = {
        "verify-step": lambda: step_raw(diagnose_process_raw, VERIFY_STEP),
        "fix-review-step": lambda: step_raw(diagnose_process_raw, FIX_REVIEW_STEP),
        "commit-step": lambda: step_raw(diagnose_process_raw, COMMIT_STEP),
        "ledger": lambda: reader.read_section(diagnose_text, "ledger"),
        "report": lambda: reader.read_section(diagnose_text, "report"),
        "fixing-applying-it": lambda: reader.read_section(fixing_text, "applying it"),
    }

    def place(name):
        return sentences_of(places[name]())

    return place


@pytest.fixture
def unexcused_full_runs():
    """The sentences naming a full run that no excuse covers, case-insensitive."""

    def found(sentences):
        return [
            sentence
            for sentence in sentences
            if re.search(FULL_RUN, sentence, re.IGNORECASE)
            and not any(re.search(excuse, sentence, re.IGNORECASE) for excuse in EXCUSES)
        ]

    return found
