"""Implement's input gate: no skip for an open blocker; the settled-contract checks stay.

Expected values come from ticket #173, What to build "Implement's input gate" ("drops the
open-blocker skip. The frozen-spec and open-questions checks stay: a ticket builds only against a
settled contract.") and acceptance criterion 2 ("Implement's input gate no longer skips a ticket
for an open blocker, and still skips one whose spec is not frozen or has a blocking open
question."). Seam: skills/implement/SKILL.md, section "Input gate, per ticket".
"""

import re

BLOCKER = r"\bblock(?:er|ers|ed)\b"
SKIP = r"\bskip\w*"
# A negation of the skip itself ("does not skip", "no longer skips", "no skip"), not a negation
# inside the blocker's condition ("a blocker that is not `done`").
NEGATED = r"(?:\bno longer\b|\bnever\b|\bnot\b|n't\b)\s+(?:\w+\s+){0,2}skip\w*|\bno (?:reason to )?skip\w*"


def test_input_gate_has_no_skip_for_an_open_blocker(implement_gate_raw, implement_gate_sentences):
    assert implement_gate_raw.strip(), "implement has no `Input gate, per ticket` section"
    skips_for_a_blocker = [
        sentence
        for sentence in implement_gate_sentences
        if re.search(BLOCKER, sentence, re.IGNORECASE)
        and re.search(SKIP, sentence, re.IGNORECASE)
        and not re.search(NEGATED, sentence, re.IGNORECASE)
    ]
    assert skips_for_a_blocker == []


def test_input_gate_still_skips_a_spec_that_is_not_frozen(implement_gate_units, unit_matches):
    assert unit_matches(implement_gate_units, r"\bfrozen\b", SKIP), (
        "the input gate no longer skips a ticket whose spec is not frozen"
    )


def test_input_gate_still_skips_a_blocking_open_question(implement_gate_units, unit_matches):
    assert unit_matches(implement_gate_units, r"\bopen questions?\b", SKIP), (
        "the input gate no longer skips a ticket with a blocking open question"
    )
