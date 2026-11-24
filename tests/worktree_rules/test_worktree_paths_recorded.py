"""Every skill that creates a detached worktree writes its absolute path into its own ledger.

Spec epf3-root, Behaviour 19: ship's merge worktree, diagnose's worktree, one-shot's baseline
worktree, and ship's and diagnose's short-lived scratch worktrees each have their absolute path
written into the creator's ledger when it is created, so one left behind by a step that died is
found and removed. Ticket ER-01, criterion 10.

Every seam is Markdown read as instructions by an agent (bundle): the ledger line grammar in
skills/implement/ledger.md section "Body"; ship's Process step 12; diagnose's Process step 2;
one-shot's section "Stage 0: prereqs, with the user"; skills/ship/commits.md sections "Committing
a working tree" and "Reshaping"; skills/diagnose/investigate.md sections "3. Build the loop" and
"6. Origin" with agents/debugger.md sections "Phases" and "Invariants". The ledger line is
`Worktree: <role> <absolute path>` (check-debug-tags.py docstring, bundle).
"""

import pytest

WORKTREE_LINE = r"\bworktree:"

# id -> the units of that place, from (section_units, numbered_step_units).
PLACES = {
    "implement-ledger-grammar": lambda section, step: section("skills/implement/ledger.md", "Body"),
    "one-shot-baseline": lambda section, step: section("skills/one-shot/SKILL.md", "Stage 0: prereqs, with the user"),
    "ship-scratch": lambda section, step: section("skills/ship/commits.md", "Committing a working tree", "Reshaping"),
    "diagnose-scratch": lambda section, step: (
        section("skills/diagnose/investigate.md", "3. Build the loop", "6. Origin")
        + section("agents/debugger.md", "Phases", "Invariants")
    ),
    "ship-merge-worktree": lambda section, step: step("skills/ship/SKILL.md", "process", 12),
    "diagnose-worktree": lambda section, step: step("skills/diagnose/SKILL.md", "process", 2),
}


@pytest.mark.parametrize("place", sorted(PLACES), ids=sorted(PLACES))
def test_worktree_creator_records_its_worktree_line(section_units, numbered_step_units, matching, place):
    units = PLACES[place](section_units, numbered_step_units)

    assert matching(units, WORKTREE_LINE) != []


def test_worktree_line_grammar_holds_an_absolute_path(section_units, matching):
    units = section_units("skills/implement/ledger.md", "Body")

    assert matching(units, WORKTREE_LINE, r"\babsolute\b") != []
