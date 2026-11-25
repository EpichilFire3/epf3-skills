"""Agent prompts hand over working files by absolute main-checkout path and skill folders by link.

Spec epf3-root, Behaviour 7: ledgers live in the main checkout's working folders, never inside a
worktree, and are always handed to an agent by absolute path; the same holds for a ticket's worker
sidecar and a summary file; agent prompts do not describe any working folder as belonging to the
worktree. Behaviour 6: prompts give a skill's folder as the installed skill link under the project
directory (`.claude/skills/<name>` resolved from the project root). Ticket ER-01, criterion 8.

Every seam is Markdown read as instructions by an agent: the dispatch prompt files and agent
definitions the bundle names. A handover is a payload field in a fenced block, `<Label>: <value>`;
a field whose value starts with a working folder (`.epf3/implement/...`) is relative, and one whose
value starts with `~`, `$HOME` or a bare `skills/` gives a skill folder other than the project's
link. A sentence that negates what it names ("never in the worktree") is excused.
"""

import re

import pytest

PROMPTS = [
    "skills/implement/implementer-prompt.md",
    "skills/implement-tests/test-author-prompt.md",
    "skills/run-tests/triager-prompt.md",
    "skills/ship/reviewer-prompt.md",
    "skills/diagnose/debugger-prompt.md",
    "skills/diagnose/reviewer-prompt.md",
    "skills/experiment/experimenter-prompt.md",
    "skills/clean-room/documenter-prompt.md",
    "skills/clean-room/reviewer-prompt.md",
    "agents/implementer.md",
    "agents/debugger.md",
    "skills/implement/worker.md",
]

LEDGER_PROMPTS = {
    "implementer": "skills/implement/implementer-prompt.md",
    "test-author": "skills/implement-tests/test-author-prompt.md",
}

FOLDER = (
    r"\.(brainstorm|research|experiment|recon|implement|implement-tests|run-tests|wizard|devops|ship|"
    r"diagnose|dispatch|oneshot)\b"
)
WORKING_THING = rf"(`?{FOLDER}/?`?|\bworking folders?\b|\bledgers?\b|\bsidecars?\b|\bsummary files?\b)"
BELONGS_TO_WORKTREE = (
    rf"\bworktree'?s\s+(own\s+)?{WORKING_THING}"
    rf"|{WORKING_THING}\s+(in|inside|of|under|within)\s+(the|your|its|this|that)\s+worktree\b"
)

RELATIVE_FIELD = re.compile(rf"^\s*[-*]?\s*[A-Za-z][\w /()-]*:\s*[`'\"]?{FOLDER}/")
SKILL_FIELD_ELSEWHERE = re.compile(r"^\s*[-*]?\s*Skills?\b[\w /()-]*:\s*[`'\"]?(~|\$HOME|skills/)", re.IGNORECASE)


@pytest.mark.parametrize("relative", PROMPTS, ids=PROMPTS)
def test_prompt_calls_no_working_folder_the_worktrees(file_units, unexcused, relative):
    belongs = unexcused(file_units(relative), BELONGS_TO_WORKTREE)

    assert belongs == []


@pytest.mark.parametrize("relative", PROMPTS, ids=PROMPTS)
def test_prompt_hands_no_working_file_by_a_relative_path(fenced_lines, relative):
    relative_fields = [line for line in fenced_lines(relative) if RELATIVE_FIELD.search(line)]

    assert relative_fields == []


@pytest.mark.parametrize("name", sorted(LEDGER_PROMPTS), ids=sorted(LEDGER_PROMPTS))
def test_prompt_hands_its_ledger_by_absolute_path(file_units, matching, name):
    units = file_units(LEDGER_PROMPTS[name])

    assert matching(units, r"\bledger\b", r"\babsolute\b") != []


@pytest.mark.parametrize("relative", PROMPTS, ids=PROMPTS)
def test_prompt_gives_no_skill_folder_outside_the_project_link(fenced_lines, relative):
    elsewhere = [line for line in fenced_lines(relative) if SKILL_FIELD_ELSEWHERE.search(line)]

    assert elsewhere == []
