"""Marker lookups that find feedback issues still find one once it is scoped.

Expected values come from ticket #175, acceptance criterion 6 ("Marker lookups that find feedback
issues (`skill-feedback` duplicate search, `contains("epf3:feedback piece=")`) still find a scoped
one"). Seams (Bundle round 1 (2)): the --jq filter of the `gh issue list` call in
skills/skill-feedback/SKILL.md, section "4. Find a duplicate" (reads an array of issues with
number, title and body; outputs an array of objects with number and title; `<piece>` is the
marker's `piece=` value), and the --jq filter of the `gh issue list` call in
skills/manage-tickets/SKILL.md, section "sweep" (reads an array of issues with createdAt and body;
outputs the earliest createdAt among the epf3 bodies it selects). Each runs under jq over a
hand-written issue array.

A scoped feedback body is the ticket's own shape: the `epf3:ticket` marker line first, the
original feedback body below it, then the two sections.
"""

import json

import pytest

UNSCOPED_BODY = (
    "<!-- epf3:feedback piece=implement kind=rule -->\n"
    "> *AI agent: skill-feedback | owner/name | fix/some-branch*\n"
    "\n"
    "## Concern\n"
    "\n"
    "> addressing a feedback ticket needn't be a new ticket\n"
)

SCOPED_BODY = (
    "<!-- epf3:ticket origin=discovered -->\n"
    "<!-- epf3:feedback piece=implement kind=rule -->\n"
    "> *AI agent: skill-feedback | owner/name | fix/some-branch*\n"
    "\n"
    "## Concern\n"
    "\n"
    "> addressing a feedback ticket needn't be a new ticket\n"
    "\n"
    "## What to build\n"
    "\n"
    "Build on the feedback issue itself.\n"
    "\n"
    "## Acceptance criteria\n"
    "- [ ] Given a scoped feedback issue, then the input gate accepts it.\n"
)


@pytest.mark.parametrize("body", [UNSCOPED_BODY, SCOPED_BODY], ids=["unscoped_control", "scoped"])
def test_duplicate_search_finds_a_feedback_issue_on_the_same_piece(duplicate_search_filter, run_jq, body):
    issues = [{"number": 166, "title": "implement: a feedback issue needs no new ticket", "body": body}]
    done = run_jq(duplicate_search_filter.replace("<piece>", "implement"), issues)
    assert done.returncode == 0, done.stderr
    assert json.loads(done.stdout) == [{"number": 166, "title": "implement: a feedback issue needs no new ticket"}]


def test_sweep_selects_a_scoped_feedback_issue_among_epf3_bodies(sweep_filter, run_jq):
    issues = [
        {"createdAt": "2026-11-01T09:00:00Z", "body": SCOPED_BODY},
        {"createdAt": "2026-01-05T08:00:00Z", "body": "A plain issue with no marker.\n"},
    ]
    done = run_jq(sweep_filter, issues)
    assert done.returncode == 0, done.stderr
    assert done.stdout.strip() == "2026-11-01T09:00:00Z"
