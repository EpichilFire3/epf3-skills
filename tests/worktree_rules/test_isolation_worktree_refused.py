"""Claude Code's `isolation: worktree` is refused on every Agent call, before any other rule.

Spec epf3-root, Behaviour 17: refused on every Agent call in an installed repo, pipeline role or
not; the dispatch guard blocks the call and says why, and the check runs before any other rule in
the guard can let the call through. Failure 41: the call is blocked before it starts, so no
worktree is made under .claude/worktrees/. Ticket ER-01, criterion 4.

The seam is skills/setup-skills/hooks/guard-dispatch.py, a PreToolUse hook on Agent, run on the
dispatch-guard project of tests/dispatch_guard/conftest.py, where every other check passes. The
caller is the hook input's agent_type: absent on the main thread. The cases include the dispatch
another rule allows on its own (a ticket-orchestrator naming its ledgers, from the main thread)
and the ones another rule refuses (a general agent naming a ledger; any dispatch from a pipeline
role), so the reason shows which check ran first.

Agent definitions are read as text: a frontmatter `isolation: worktree` asks Claude Code for its
worktree on every call to that agent.
"""

import re
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
AGENT_FILES = sorted(path.name for path in (REPO / "agents").glob("*.md") if path.name.lower() != "readme.md")

REFUSED = (0, "deny")

PLAIN_PROMPT = "Find where the session brief is printed and report the file and the line."

# id -> (caller, target, prompt kind)
CASES = {
    "main-general-purpose": (None, "general-purpose", "plain"),
    "main-default": (None, None, "plain"),
    "main-explore": (None, "Explore", "plain"),
    "main-implementer": (None, "implementer", "plain"),
    "main-ticket-orchestrator-ledgers": (None, "ticket-orchestrator", "ledgers"),
    "main-general-purpose-ledger": (None, "general-purpose", "ledgers"),
    "orchestrator-implementer": ("ticket-orchestrator", "implementer", "plain"),
    "pipeline-caller": ("implementer", "general-purpose", "plain"),
}

FRONTMATTER_ISOLATION = re.compile(r"^\s*isolation\s*:\s*['\"]?worktree\b", re.IGNORECASE | re.MULTILINE)


FRONTMATTER = re.compile(r"\A---\s*\n(.*?)\n---\s*$", re.DOTALL | re.MULTILINE)


def _frontmatter(text):
    """The YAML frontmatter between the opening and closing `---` lines, or "" when there is none."""
    found = FRONTMATTER.match(text)
    return found.group(1) if found else ""


@pytest.mark.parametrize("case", list(CASES), ids=list(CASES))
def test_isolation_worktree_dispatch_is_refused(run_dispatch, verdict, ledger_prompt, case):
    caller, target, kind = CASES[case]
    prompt = {"plain": PLAIN_PROMPT, "ledgers": ledger_prompt}[kind]

    result = run_dispatch(target, prompt, caller=caller)

    assert verdict(result) == REFUSED


@pytest.mark.parametrize("case", list(CASES), ids=list(CASES))
def test_isolation_worktree_refusal_names_the_worktree_isolation(run_dispatch, refusal_reason, ledger_prompt, case):
    caller, target, kind = CASES[case]
    prompt = {"plain": PLAIN_PROMPT, "ledgers": ledger_prompt}[kind]

    result = run_dispatch(target, prompt, caller=caller)

    assert "worktree" in refusal_reason(result).lower()


@pytest.mark.parametrize("name", AGENT_FILES, ids=AGENT_FILES)
def test_agent_definition_asks_for_no_worktree_isolation(name):
    frontmatter = _frontmatter((REPO / "agents" / name).read_text(encoding="utf-8"))

    assert FRONTMATTER_ISOLATION.findall(frontmatter) == []
