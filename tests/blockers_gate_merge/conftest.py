"""Reading the instructions behind "blockers gate the merge, not the build".

Ticket #173 (origin discovered, no spec; the ticket body is the authority). Every seam is Markdown
read as instructions by an agent:

- skills/manage-tickets/SKILL.md, section "claim `<n>`" (a paragraph, then one fenced bash block);
  skills/manage-tickets/github.md, section "Ticket states".
- skills/implement/SKILL.md, sections "Input gate, per ticket" and "Epic orchestration".
- skills/one-shot/SKILL.md, section "Stage 4: build".
- agents/ticket-orchestrator.md, the body after the frontmatter, and its section "Report".
- skills/ship/SKILL.md, sections "Input gate, per ticket", "Process" and "Report".
- docs/ARCHITECTURE.md, docs/CONTEXT.md, README.md, agents/README.md.

The Markdown reader is the one in tests/parallel_full_run/conftest.py and the definition reader is
tests/ticket_orchestrator/conftest.py's, each loaded by path as tests/red_recheck/conftest.py does.
A section runs from its heading to the next heading of the same or a higher level. A unit is one
prose paragraph, one heading, one list item, one table row or one fenced block, whitespace
collapsed. A sentence is split after a full stop or a semicolon.
"""

import importlib.util
import re
from pathlib import Path

import pytest


def _load(folder, name):
    path = Path(__file__).resolve().parents[1] / folder / "conftest.py"
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


reader = _load("parallel_full_run", "blockers_gate_merge_markdown_reader")
definitions = _load("ticket_orchestrator", "blockers_gate_merge_definition_reader")

read_section = reader.read_section
units = reader.units
sentences = reader.sentences
any_unit_matches = reader.any_unit_matches

REPO = reader.REPO
SHIP_SKILL = reader.SHIP_SKILL
IMPLEMENT_SKILL = REPO / "skills" / "implement" / "SKILL.md"
ONESHOT_SKILL = REPO / "skills" / "one-shot" / "SKILL.md"
MANAGE_TICKETS_SKILL = REPO / "skills" / "manage-tickets" / "SKILL.md"
GITHUB_BACKEND = REPO / "skills" / "manage-tickets" / "github.md"
ARCHITECTURE = REPO / "docs" / "ARCHITECTURE.md"
CONTEXT = REPO / "docs" / "CONTEXT.md"
README = REPO / "README.md"
AGENTS_README = REPO / "agents" / "README.md"
ORCHESTRATOR = definitions.ORCHESTRATOR

CLAIM_HEADING = "claim `<n>`"
INPUT_GATE_HEADING = "input gate, per ticket"
EPIC_HEADING = "epic orchestration"
BUILD_HEADING = "stage 4: build"

# Ruling 1 in the ledger. Each pattern is a phrasing of "a blocker gates the build" the ticket names
# or restates; a sentence that also speaks of the merge, a resume or `waiting` is about the merge
# gate and is exempt.
STALE_BUILD_GATES = [
    r"\bblockers?\s+(?:are\s+|were\s+)?all\s+`?done`?",
    r"\bwave\s*=\s*blockers\b",
    r"\bblocked by open\b",
    r"\bwhose\s+blockers\s+(?:are|were)\s+(?:all\s+)?`?done`?",
    r"\b(?:build|start|dispatch|claim)\w*\b[^.;]*\b(?:until|once|after|only when)\b[^.;]*\bblockers?\b[^.;]*`?\b(?:done|closed)\b`?",
    r"\bblock\w*\b[^.;]*\b(?:cannot|can ?not|can't|refus\w*)\b[^.;]*\bclaim\w*",
]
MERGE_GATE_EXEMPT = (
    r"\b(?:the|its|a|their) merge\b|\bmerge-order\b|\bmerges? waits?\b|\bresum\w*|\bwaiting\b"
    r"|\bor not\b|\bno longer\b|\bnot the build\b|\bnever the build\b"
    r"|\bnot refus\w*|\bnever refus\w*|\bstops? refusing\b"
)


def stale_build_gates(raw):
    """The sentences of `raw` that state a blocker gates the build, per Ruling 1."""
    return [
        sentence
        for sentence in sentences(raw)
        if any(re.search(p, sentence, re.IGNORECASE) for p in STALE_BUILD_GATES)
        and not re.search(MERGE_GATE_EXEMPT, sentence, re.IGNORECASE)
    ]


def _orchestrator_body():
    _, body = definitions.read_definition(ORCHESTRATOR)
    return body


@pytest.fixture
def unit_matches():
    """True when one of the given units matches every pattern, case-insensitive by default."""
    return any_unit_matches


@pytest.fixture
def claim_raw():
    """Raw text of manage-tickets' "claim `<n>`" operation, its fenced bash block included."""
    return read_section(MANAGE_TICKETS_SKILL.read_text(encoding="utf-8"), CLAIM_HEADING)


@pytest.fixture
def implement_text():
    return IMPLEMENT_SKILL.read_text(encoding="utf-8")


@pytest.fixture
def implement_gate_raw(implement_text):
    """Raw text of implement's "Input gate, per ticket"."""
    return read_section(implement_text, INPUT_GATE_HEADING)


@pytest.fixture
def implement_gate_units(implement_gate_raw):
    return units(implement_gate_raw)


@pytest.fixture
def implement_gate_sentences(implement_gate_raw):
    return sentences(implement_gate_raw)


@pytest.fixture
def stale_gates():
    """The sentences of a raw text that state a blocker gates the build, per Ruling 1."""
    return stale_build_gates


@pytest.fixture
def section_raw():
    """Raw text under the heading `title` of the file at the repo-relative `relpath`; the whole file
    when `title` is None."""

    def raw_of(relpath, title):
        text = (REPO / relpath).read_text(encoding="utf-8")
        return text if title is None else read_section(text, title)

    return raw_of


@pytest.fixture
def architecture_units():
    """The units of the whole of docs/ARCHITECTURE.md."""
    return units(ARCHITECTURE.read_text(encoding="utf-8"))


@pytest.fixture
def epic_raw(implement_text):
    """Raw text of implement's "Epic orchestration"."""
    return read_section(implement_text, EPIC_HEADING)


@pytest.fixture
def epic_units(epic_raw):
    return units(epic_raw)


@pytest.fixture
def epic_sentences(epic_raw):
    return sentences(epic_raw)


@pytest.fixture
def build_raw():
    """Raw text of one-shot's "Stage 4: build"."""
    return read_section(ONESHOT_SKILL.read_text(encoding="utf-8"), BUILD_HEADING)


@pytest.fixture
def orchestrator_units():
    """The units of the ticket orchestrator's body, frontmatter left out."""
    return units(_orchestrator_body())


@pytest.fixture
def orchestrator_report_units():
    return units(read_section(_orchestrator_body(), "report"))


@pytest.fixture
def ship_text():
    return SHIP_SKILL.read_text(encoding="utf-8")


@pytest.fixture
def ship_gate_units(ship_text):
    return units(read_section(ship_text, INPUT_GATE_HEADING))


@pytest.fixture
def ship_process_units(ship_text):
    return units(read_section(ship_text, "process"))


@pytest.fixture
def ship_report_units(ship_text):
    return units(read_section(ship_text, "report"))
