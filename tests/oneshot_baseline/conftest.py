"""Reading one-shot's instructions behind its baseline run.

Spec rerun-radius, Behaviour 24 (with 22 cited) and the technical constraint that a full run MUST NOT
run for one-shot's baseline. Every seam is Markdown read as instructions by the main thread:

- skills/one-shot/SKILL.md, section "Stage 0: prereqs, with the user", numbered steps found by bold
  title, among them "Baseline.".
- skills/one-shot/SKILL.md, section "Ledger" and the fenced run-ledger template under it.

The section, unit and sentence readers are tests/parallel_full_run/conftest.py's and the step reader
is tests/author_reuse/conftest.py's `step_raw`, loaded by path the way
tests/implementer_verify/conftest.py loads them. A section runs from its heading to the next heading
of the same or a higher level; a `#` line inside a fenced block is no heading. A unit is one prose
paragraph, one heading, one list item, one table row or one fenced block, whitespace collapsed; its
sentences split after a full stop or a semicolon. A step is a numbered item found by its bold title,
up to the next step at the same or a shallower indent.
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


reader = _load("parallel_full_run", "oneshot_baseline_markdown_reader")
step_raw = _load("author_reuse", "oneshot_baseline_step_reader").step_raw

unit_matches = reader.unit_matches

REPO = reader.REPO
ONESHOT_SKILL = REPO / "skills" / "one-shot" / "SKILL.md"
PREREQS = "Stage 0: prereqs, with the user"
BASELINE_STEP = "Baseline"

FULL_RUN = r"\bfull[- ](run|suite)s?\b|\bfull test suite\b|\bwhole (test )?suite\b|\bentire (test )?suite\b"

# A sentence naming a full run is excused when a negator stands within four words before it, when
# the full run is the run displaced, or when it reads a green full run already recorded (Behaviour
# 24 skips the baseline on one), which runs nothing.
NEGATED = r"(\b(not|never|no|nor|without)\b|n't\b)(\W+\w+){0,4}?\W+(" + FULL_RUN + ")"
DISPLACED = r"\b(instead of|rather than|in place of)\s+(an?\s+|the\s+)?(" + FULL_RUN + ")"
RECORDED_FULL = (
    r"\bgreen\s+(wide\s+(runs?\s+)?or\s+)?full[- ]runs?\b",
    r"\brecorded\s+(green\s+)?(wide\s+(runs?\s+)?or\s+)?full[- ]runs?\b",
    r"\bfull[- ]runs?\s+((is|are|was|already)\s+)*(recorded|on record)\b",
    r"--kind\s+full\b",
)
EXCUSES = (NEGATED, DISPLACED, *RECORDED_FULL)


def plain(unit):
    """`unit` with backticks and bold markers removed and whitespace collapsed."""
    return " ".join(unit.replace("`", "").replace("**", "").split())


@pytest.fixture
def oneshot_text():
    return ONESHOT_SKILL.read_text(encoding="utf-8")


@pytest.fixture
def baseline_step_units(oneshot_text):
    """The plain units of Stage 0's step "Baseline.": its opening paragraph and any items under it."""
    return [plain(unit) for unit in reader.units(step_raw(reader.read_section(oneshot_text, PREREQS), BASELINE_STEP))]


@pytest.fixture
def baseline_step_sentences(baseline_step_units):
    return [sentence for unit in baseline_step_units for sentence in reader.sentences(unit)]


@pytest.fixture
def oneshot_ledger_units(oneshot_text):
    """The plain units of one-shot's Ledger section, its fenced template one unit."""
    return [plain(unit) for unit in reader.units(reader.read_section(oneshot_text, "ledger"))]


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
