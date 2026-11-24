"""Implement's input gate: a scoped feedback issue is a standalone ticket; an unscoped one is skipped.

Expected values come from ticket #175, What to build "implement's Input gate" ("accepts an issue
carrying `epf3:feedback` (with an `epf3:ticket` marker on its first line and a `## What to build`
and `## Acceptance criteria` section) as a standalone ticket, like an `origin=minidiff` ticket: its
body and the ruling comments on it are the authority; the spec checks do not apply; the claim,
blocker and closed checks do. A feedback issue with neither section is skipped with `not scoped
yet`.") and acceptance criterion 1. Seam: skills/implement/SKILL.md, section "Input gate, per
ticket". Ruling 3 in the ledger: the ticket's terms co-occur in one unit or one sentence.
"""

import re

import pytest

FEEDBACK = r"epf3:feedback|\bfeedback issues?\b"
# A sentence that waives a check ("do not apply", "never", "exempt") does not keep it.
NEGATED = r"\bnot\b|\bnever\b|n't\b|\bno longer\b|\bexempt\w*"


def test_input_gate_accepts_a_feedback_issue_with_the_ticket_marker_and_both_sections(
    implement_gate_raw, implement_gate_units, unit_matches
):
    assert implement_gate_raw.strip(), "implement has no `Input gate, per ticket` section"
    assert unit_matches(
        implement_gate_units, FEEDBACK, r"epf3:ticket", r"what to build", r"acceptance criteria"
    ), "the input gate does not accept a feedback issue carrying the ticket marker and both sections"


def test_input_gate_skips_an_unscoped_feedback_issue_with_not_scoped_yet(implement_gate_units, unit_matches):
    assert unit_matches(
        implement_gate_units, re.escape("not scoped yet"), r"(?i:feedback|\bneither\b|\bsections?\b)", flags=0
    ), "the input gate does not skip an unscoped feedback issue with `not scoped yet`"


@pytest.mark.parametrize(
    "check",
    [r"\bclaim\w*", r"\bblock(?:er|ers|ed)\b", r"\bclosed\b"],
    ids=["claim", "blocker", "closed"],
)
def test_input_gate_keeps_each_check_for_a_feedback_issue(feedback_gate_sentences, check):
    keeping = [
        sentence
        for sentence in feedback_gate_sentences
        if re.search(check, sentence, re.IGNORECASE) and not re.search(NEGATED, sentence, re.IGNORECASE)
    ]
    assert keeping, f"the input gate does not say the `{check}` check still applies to a feedback issue"


def test_input_gate_exempts_a_feedback_issue_from_the_spec_checks(feedback_gate_sentences):
    exempting = [
        sentence
        for sentence in feedback_gate_sentences
        if re.search(r"\bspec\b", sentence, re.IGNORECASE)
        and re.search(r"\bnot\b|\bnever\b|n't\b|\bexempt\w*|\bno spec\b", sentence, re.IGNORECASE)
    ]
    assert exempting, "the input gate does not exempt a feedback issue from the spec checks"


def test_input_gate_takes_a_feedback_issue_body_and_ruling_comments_as_authority(
    implement_gate_units, unit_matches
):
    assert unit_matches(
        implement_gate_units, FEEDBACK, r"\bbody\b", r"\brulings?\b", r"\bcomments?\b", r"\bauthorit\w*"
    ), "the input gate does not name a feedback issue's body and ruling comments as its authority"
