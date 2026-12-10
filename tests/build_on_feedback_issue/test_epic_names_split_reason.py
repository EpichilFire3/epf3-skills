"""To-tickets: every ticket after the first names why it is separate, and a Merge row checks it.

Expected values come from ticket #175, round reopened 2026-12-09, What to build "The epic" ("every
ticket after the first names in its line why it is separate: `Split: window` or `Split: gate
<KEY>`") and "Before it publishes" ("a Merge row: no two tickets that would fit one window together
unless one gates the other, and every ticket after the first carries its split reason in the
epic"), acceptance criteria 4 and 5 of that round. Seams: skills/to-tickets/SKILL.md, section "The
epic" (its fenced markdown block) and section "Before it publishes" (its Ground and Passes-when
table). Rulings 2 and 3 in the ledger.
"""

import re

SPLIT_REASON = re.compile(r"\bSplit: (?:window\b|gate \S+)")


def test_epic_template_ticket_lines_after_the_first_carry_a_split_reason(epic_ticket_lines):
    assert len(epic_ticket_lines) >= 2, "the epic template shows fewer than two ticket lines"
    missing = [line for line in epic_ticket_lines[1:] if not SPLIT_REASON.search(line)]
    assert missing == []


def test_merge_row_fails_two_tickets_that_fit_one_window_without_a_gate(publish_rows, unit_matches):
    assert "merge" in publish_rows, "Before it publishes has no Merge row"
    assert unit_matches(
        [publish_rows["merge"]],
        r"\btwo tickets\b",
        r"\bwindow\b",
        r"\bgat(?:e|es|ing)\b",
    ), "the Merge row does not fail two tickets that fit one window with neither gating the other"


def test_merge_row_requires_a_split_reason_on_every_ticket_after_the_first(publish_rows, unit_matches):
    assert "merge" in publish_rows, "Before it publishes has no Merge row"
    assert unit_matches([publish_rows["merge"]], r"\bsplit\b", r"\bafter the first\b"), (
        "the Merge row does not require a split reason on every ticket after the first"
    )
