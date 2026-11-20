"""The session brief and the architecture invariants name the ticket orchestrator.

Spec two-level-orchestration, Behaviour 27; ticket TLO-03 criterion 4. The session brief's
main-thread rule ("subagents are the leaf workers") and the architecture document's invariants name
the ticket orchestrator as the one subagent that dispatches other agents, and say it writes no
code, tests, verdicts or reviews.

The session brief is the MAIN THREAD paragraph, a string in skills/setup-skills/hooks/session-brief.py.
Ruling in the ledger: it is read from the script's text, from the printed paragraph (the last
"MAIN THREAD (" in the file, not the module docstring's mention) to the next blank line or escaped
paragraph break, with Python string-literal joins and escaped newlines removed. The
invariants are the section of docs/ARCHITECTURE.md under the first heading naming invariants, with
each bullet treated as its own sentence. Text is whitespace-collapsed, so a phrase matches wherever
the wording wraps.
"""

import re
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
SESSION_BRIEF = REPO / "skills" / "setup-skills" / "hooks" / "session-brief.py"
ARCHITECTURE = REPO / "docs" / "ARCHITECTURE.md"

HEADING = re.compile(r"^(#{1,6})\s+(.*?)\s*#*\s*$")
SENTENCE_START = r"(?:^|[.!?]\s)"

# One sentence naming the ticket orchestrator, a subagent, and dispatching.
NAMES_THE_DISPATCHING_SUBAGENT = (
    SENTENCE_START
    + r"(?=[^.!?]*\bticket[- ]orchestrator\b)"
    + r"(?=[^.!?]*\bsub-?agents?\b)"
    + r"(?=[^.!?]*\bdispatch)"
)

# One sentence naming code, tests, verdicts and reviews: the work the orchestrator does not do.
NAMES_THE_WORK_IT_DOES_NOT_DO = (
    SENTENCE_START
    + r"(?=[^.!?]*\bcode\b)"
    + r"(?=[^.!?]*\btests?\b)"
    + r"(?=[^.!?]*\bverdicts?\b)"
    + r"(?=[^.!?]*\breviews?\b)"
)


def _collapse(text):
    return " ".join(text.split())


def main_thread_paragraph():
    source = SESSION_BRIEF.read_text(encoding="utf-8")
    starts = [found.start() for found in re.finditer(r"MAIN THREAD \(", source)]
    rest = source[starts[-1] :] if starts else ""
    end = re.search(r"\n[ \t]*\n|\\n\\n", rest)
    paragraph = rest[: end.start()] if end else rest
    joined = re.sub(r"[\"']\s*\n\s*[fFrR]?[\"']", "", paragraph)
    return _collapse(joined.replace("\\n", " "))


def architecture_invariants():
    lines = ARCHITECTURE.read_text(encoding="utf-8").splitlines()
    start = None
    level = 0
    for index, line in enumerate(lines):
        match = HEADING.match(line)
        if match and "invariant" in match.group(2).lower():
            start = index + 1
            level = len(match.group(1))
            break
    collected = []
    for line in lines[start:] if start is not None else []:
        match = HEADING.match(line)
        if match and len(match.group(1)) <= level:
            break
        collected.append(line)
    bullets_as_sentences = re.sub(r"(?m)^\s*[-*]\s+", ". ", "\n".join(collected))
    return _collapse(bullets_as_sentences)


DOCUMENTS = [main_thread_paragraph, architecture_invariants]
DOCUMENT_IDS = ["session_brief", "architecture_invariants"]


@pytest.mark.parametrize("read_document", DOCUMENTS, ids=DOCUMENT_IDS)
def test_document_names_the_ticket_orchestrator_as_the_subagent_that_dispatches(read_document):
    text = read_document()

    assert re.search(NAMES_THE_DISPATCHING_SUBAGENT, text, re.IGNORECASE), (
        f"no sentence names the ticket orchestrator as the subagent that dispatches: {text[:400]!r}"
    )


@pytest.mark.parametrize("read_document", DOCUMENTS, ids=DOCUMENT_IDS)
def test_document_says_the_ticket_orchestrator_writes_no_code_tests_verdicts_or_reviews(
    read_document,
):
    text = read_document()

    assert re.search(NAMES_THE_WORK_IT_DOES_NOT_DO, text, re.IGNORECASE), (
        f"no sentence names code, tests, verdicts and reviews: {text[:400]!r}"
    )
