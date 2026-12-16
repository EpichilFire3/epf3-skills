"""brainstorm records its worktree in the ledger header, next to `Status:`.

Ticket #192, What to build item 1 and acceptance criterion 1: "Record `Worktree: <absolute path>` in
the ledger header, next to `Status:`."

Seam: skills/brainstorm/SKILL.md, section "The ledger", its fenced ledger template (the block whose
header holds a `Status:` line). Next to means the neighbouring non-blank line, above or below.
"""


def _index_of(lines, prefix):
    starting = [index for index, line in enumerate(lines) if line.startswith(prefix)]
    return starting[0] if starting else None


def test_ledger_template_carries_a_worktree_line_with_an_absolute_path(ledger_template_lines, matching):
    assert matching(ledger_template_lines, r"^Worktree:.*\babsolute\b") != []


def test_ledger_template_worktree_line_sits_next_to_status(ledger_template_lines):
    status = _index_of(ledger_template_lines, "Status:")
    worktree = _index_of(ledger_template_lines, "Worktree:")

    assert worktree in (status - 1, status + 1)
