"""Reading the three instruction files behind an invariant conflict.

Spec rerun-radius, Behaviour 51 (Addendum 3). Every seam is Markdown read as instructions by an agent:

- skills/recon/SKILL.md, section "Refresh": bold-led paragraphs `**Trigger.**`, `**Scope.**`,
  `**Blocking.**`, `**Write scope.**`.
- skills/implement/worker.md, section "Discovered work, divergence, blocked".
- agents/implementer.md, section "Statuses", one bullet per status.

The Markdown reader is the one in tests/parallel_full_run/conftest.py, loaded by path as
tests/repair_surface/conftest.py does. A section runs from its heading to the next heading of the
same or a higher level; a `#` line inside a fenced block is no heading. A unit is one prose
paragraph, one heading, one list item, one table row or one fenced block, whitespace collapsed.
"""

import importlib.util
from pathlib import Path

import pytest

_READER_PATH = Path(__file__).resolve().parents[1] / "parallel_full_run" / "conftest.py"
_reader_spec = importlib.util.spec_from_file_location(
    "invariant_divergence_markdown_reader", _READER_PATH
)
reader = importlib.util.module_from_spec(_reader_spec)
_reader_spec.loader.exec_module(reader)

read_section = reader.read_section
units = reader.units
unit_matches = reader.unit_matches

REPO = reader.REPO
RECON_SKILL = REPO / "skills" / "recon" / "SKILL.md"
IMPLEMENT_WORKER = REPO / "skills" / "implement" / "worker.md"
IMPLEMENTER_AGENT = REPO / "agents" / "implementer.md"

REFRESH = "Refresh"
DISCOVERED = "Discovered work, divergence, blocked"
STATUSES = "Statuses"


@pytest.fixture
def refresh_units():
    """Units of skills/recon/SKILL.md's "Refresh" section."""
    return units(read_section(RECON_SKILL.read_text(encoding="utf-8"), REFRESH))


@pytest.fixture
def implementer_units():
    """Units of worker.md's "Discovered work, divergence, blocked" and implementer.md's "Statuses"."""
    worker = units(read_section(IMPLEMENT_WORKER.read_text(encoding="utf-8"), DISCOVERED))
    agent = units(read_section(IMPLEMENTER_AGENT.read_text(encoding="utf-8"), STATUSES))
    return worker + agent
