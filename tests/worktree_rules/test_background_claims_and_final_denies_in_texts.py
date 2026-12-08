"""The skill, agent and hook texts make no background-only claim, and the implementer's rules make a
deny final.

Spec dispatch-binding-and-test-edits, Behaviour 22: "No skill text, agent text or hook documentation
(the write guard's own included) says that an implementer always runs in the background or that a
subagent's dispatch returns at launch." Behaviour 9: the implementer's own rules say the same as
the guard's deny: the implementer reports blocked and never writes that path another way. Ticket
DBT-01, criteria 6 and 8.

Seams: the Markdown under skills/ and agents/, the hook scripts under skills/*/hooks/ (their
docstrings are the hook documentation), README.md and docs/ARCHITECTURE.md, read as units and
sentences with the worktree_rules readers. A sentence that negates what it names is excused
(conftest NEGATION). docs/MISTAKES.md and spec documents record the wrong claim as history and are
left out (ledger, Rulings).
"""

from pathlib import Path

REPO = Path(__file__).resolve().parents[2]

TEXTS = sorted(
    [str(path.relative_to(REPO)) for path in (REPO / "skills").rglob("*.md")]
    + [str(path.relative_to(REPO)) for path in (REPO / "agents").glob("*.md")]
    + [str(path.relative_to(REPO)) for path in (REPO / "skills").glob("*/hooks/*.py")]
    + ["README.md", "docs/ARCHITECTURE.md"]
)

ALWAYS_BACKGROUND = (r"\bimplementers?\b", r"\balways\s+(runs?|running|is|are)\b[^.]*\bbackground\b")
RETURNS_AT_LAUNCH = (r"\b(subagent|nested|orchestrator)", r"\breturns?\b[^.]*\bat launch\b")


def test_no_text_says_an_implementer_always_runs_in_the_background(file_units, unexcused):
    claims = [(relative, sentence) for relative in TEXTS for sentence in unexcused(file_units(relative), *ALWAYS_BACKGROUND)]

    assert claims == []


def test_no_text_says_a_subagents_dispatch_returns_at_launch(file_units, unexcused):
    claims = [(relative, sentence) for relative in TEXTS for sentence in unexcused(file_units(relative), *RETURNS_AT_LAUNCH)]

    assert claims == []


def test_implementer_rules_say_a_denied_write_is_reported_blocked(file_units, matching):
    found = matching(file_units("agents/implementer.md"), r"\bden(y|ies|ied)\b", r"\bblocked\b")

    assert found != []
