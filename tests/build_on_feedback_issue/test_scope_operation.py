"""Manage-tickets' scope operation: documented with a gh snippet, and it files nothing new.

Expected values come from ticket #175, What to build "manage-tickets" ("gains a `scope` operation:
on a feedback issue, prepend the `epf3:ticket origin=<kind>` marker line and append `## What to
build` and `## Acceptance criteria` below the original body, which stays word for word. No new
issue.") and "The `Closes: #<n>` trailer then closes the feedback issue itself; no cross-link
comment is written.", and acceptance criterion 2. Seam: skills/manage-tickets/SKILL.md, section
"scope `<n>`", its prose and its fenced bash block.
"""

import pytest


def test_manage_tickets_documents_scope_with_a_bash_block(scope_raw):
    assert scope_raw.strip(), "manage-tickets has no `scope <n>` section"
    assert "```bash" in scope_raw, "the scope operation carries no fenced bash block"


@pytest.mark.parametrize(
    "call",
    ["gh issue create", "gh issue comment"],
    ids=["no_new_issue", "no_cross_link_comment"],
)
def test_scope_operation_writes_no_new_record(scope_raw, call):
    assert scope_raw.strip(), "manage-tickets has no `scope <n>` section"
    assert call not in scope_raw, f"the scope operation calls `{call}`"
