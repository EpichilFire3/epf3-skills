"""implement commits the brainstorm worktree's docs/ changes into the epic's first ticket, then removes
the brainstorm worktree and its branch.

Ticket #192, What to build item 3 and acceptance criterion 4: when making the worktree for the epic's
first ticket (the lowest key), implement checks whether the epic's brainstorm ledger (`spec=<slug>`
from the epic marker, then `.epf3/brainstorm/<slug>.md`) names a `Worktree:`; if it does, it brings
that worktree's changes under `docs/` into the ticket's worktree with `git apply --3way --index`,
commits them as the ticket branch's first commit, `docs: glossary and ADRs from the <slug>
brainstorm`, carrying the trailers the implementer's commits carry, then removes the brainstorm
worktree and its `docs/<slug>` branch. A worktree with no changes is just removed.

Seam: skills/implement/SKILL.md, level-2 section "Dispatch", numbered step 4 and everything under it.
"""

BRAINSTORM_LEDGER = r"\.epf3/brainstorm/<slug>\.md"
REMOVE = r"\b(remov\w*|delet\w*)\b|\bworktree remove\b|\bbranch -[dD]\b"


def test_step_four_finds_the_brainstorm_ledger_from_the_epic_marker(dispatch_step_four_units, matching):
    assert matching(dispatch_step_four_units, r"spec=<slug>") != []


def test_step_four_reads_the_brainstorm_ledger_path(dispatch_step_four_units, matching):
    assert matching(dispatch_step_four_units, BRAINSTORM_LEDGER) != []


def test_step_four_checks_the_ledger_for_a_worktree_line(dispatch_step_four_units, matching):
    assert matching(dispatch_step_four_units, r"\bWorktree:") != []


def test_step_four_runs_only_for_the_epic_first_ticket(dispatch_step_four_units, matching):
    assert matching(dispatch_step_four_units, r"\bbrainstorm\b", r"\bfirst ticket\b|\blowest key\b") != []


def test_step_four_brings_the_docs_changes_over_with_a_three_way_apply(dispatch_step_four_units, matching):
    # A git option before `apply` (e.g. `-C <ticket worktree>`): the option and its optional argument
    # are bare tokens or angle-bracket placeholders, which may hold spaces; nothing crosses a backtick.
    placeholder = r"<[^>`]*>"
    option = rf"-(?:[^\s`<]|{placeholder})+"
    argument = rf"(?:[^\s`<-]|{placeholder})(?:[^\s`<]|{placeholder})*"
    git_options = rf"(?:\s+{option}(?:\s+{argument})?)*"
    apply_with_flags = rf"\bgit\b{git_options}\s+apply\b(?=[^`]*--3way\b)(?=[^`]*--index\b)"
    assert matching(dispatch_step_four_units, apply_with_flags) != []


def test_step_four_commits_them_with_the_quoted_message(dispatch_step_four_units, matching):
    assert matching(dispatch_step_four_units, r"docs: glossary and ADRs from the <slug> brainstorm") != []


def test_step_four_makes_it_the_ticket_branch_first_commit(dispatch_step_four_units, matching):
    assert matching(dispatch_step_four_units, r"\bfirst commit\b") != []


def test_step_four_docs_commit_carries_the_implementer_trailers(dispatch_step_four_units, matching):
    assert matching(dispatch_step_four_units, r"\btrailers?\b", r"\bbrainstorm\b|\bdocs:") != []


def test_step_four_removes_the_brainstorm_worktree(dispatch_step_four_units, matching):
    assert matching(dispatch_step_four_units, REMOVE, r"\bbrainstorm worktree\b|\.worktrees/docs-<slug>") != []


def test_step_four_removes_the_docs_slug_branch(dispatch_step_four_units, matching):
    assert matching(dispatch_step_four_units, REMOVE, r"docs/<slug>") != []


def test_step_four_just_removes_a_worktree_with_no_changes(dispatch_step_four_units, matching):
    assert matching(dispatch_step_four_units, r"\bno changes\b", REMOVE) != []
