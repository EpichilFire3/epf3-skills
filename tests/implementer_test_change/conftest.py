"""Reading the instruction documents that route an implementer's test change.

Spec dispatch-binding-and-test-edits, Behaviour 10 to 14 and Failure 27. The behaviour is that of
agents dispatched by Claude Code, which has no seam in the repository's code. What the repository
holds is the agents' instructions, so these tests read them as text, as tests/ticket_orchestrator
does.

A document is split into units: one prose paragraph, one list item, one table row or one heading,
whitespace collapsed. A YAML frontmatter block is left out. A unit is split into sentences after a
`.`, `!` or `?` followed by whitespace. A statement "in one sentence" means one sentence of the
named documents matches every pattern.
"""

import re
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]

DOCS = {
    "implementer": REPO / "agents" / "implementer.md",
    "worker": REPO / "skills" / "implement" / "worker.md",
    "implement_escalation": REPO / "skills" / "implement" / "escalation.md",
    "orchestrator": REPO / "agents" / "ticket-orchestrator.md",
    "test_author": REPO / "agents" / "test-author.md",
    "run_tests": REPO / "skills" / "run-tests" / "SKILL.md",
    "run_tests_escalation": REPO / "skills" / "run-tests" / "escalation.md",
    "unslop_tests": REPO / "skills" / "run-tests" / "unslop-tests.md",
    "core_profile": REPO / "skills" / "implement-tests" / "profiles" / "core.md",
}

UNIT_START = re.compile(r"^\s*([-*+]\s|\d+\.\s|\||#)")
SENTENCE_END = re.compile(r"(?<=[.!?])\s+")


def _body(text):
    """The text with a leading `---` frontmatter block removed."""
    lines = text.splitlines()
    if lines and lines[0].strip() == "---" and "---" in [line.strip() for line in lines[1:]]:
        end = [line.strip() for line in lines[1:]].index("---") + 1
        return "\n".join(lines[end + 1 :])
    return text


def units(text):
    found = []
    current = []
    for line in _body(text).splitlines():
        if not line.strip():
            if current:
                found.append(" ".join(" ".join(current).split()))
            current = []
            continue
        if UNIT_START.match(line) and current:
            found.append(" ".join(" ".join(current).split()))
            current = []
        current.append(line)
    if current:
        found.append(" ".join(" ".join(current).split()))
    return found


def sentences_of(*names):
    found = []
    for name in names:
        for unit in units(DOCS[name].read_text(encoding="utf-8")):
            found.extend(SENTENCE_END.split(unit))
    return found


def doc_text(name):
    """The whole document, whitespace collapsed."""
    return " ".join(DOCS[name].read_text(encoding="utf-8").split())


@pytest.fixture
def has_sentence_with():
    """True when one sentence of the named documents matches every pattern."""

    def matches(names, *patterns):
        return any(
            all(re.search(pattern, sentence) for pattern in patterns)
            for sentence in sentences_of(*names)
        )

    return matches
