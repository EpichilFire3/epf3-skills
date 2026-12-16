"""brainstorm records its worktree in the ledger header, next to `Status:`.

Ticket #192, What to build item 1 and acceptance criterion 1: "Record `Worktree: <absolute path>` in
the ledger header, next to `Status:`."

Seam: skills/brainstorm/SKILL.md, section "The ledger", its fenced ledger template (the block whose
header holds a `Status:` line). Next to means the neighbouring non-blank line, above or below.
"""


def test_ledger_template_carries_a_worktree_line_with_an_absolute_path(ledger_template_lines, matching):
    assert matching(ledger_template_lines, r"^Worktree:.*\babsolute\b") != []


def test_ledger_template_worktree_line_sits_next_to_status(ledger_template_lines):
    # The fixture guarantees a Status: line; a missing Worktree: line leaves worktree None and fails.
    status = next(i for i, line in enumerate(ledger_template_lines) if line.startswith("Status:"))
    worktree = next((i for i, line in enumerate(ledger_template_lines) if line.startswith("Worktree:")), None)

    assert worktree in (status - 1, status + 1)
