"""A run-tests domain escalates to Opus only for a failure that persisted, or after a failed hash check.

Expected values come from spec rerun-radius, Behaviour 29: "A domain escalates to Opus when a test in
it was dispatched in an earlier round and still fails, or in the round after a failed hash check. A
failure first seen in round 3 or 4 takes the round 1 and 2 rows: a cheaper repair for a `TEST`
verdict, the pinned implementer for `CODE`." Ticket RR-12's criteria name the rows: a first-seen
round-3 `TEST` failure goes out on the repair step-down row, not the escalation row; a test dispatched
in round 1 that still fails in round 2 goes out on the escalation row; a failed hash check escalates
the next round as today. The spec rejects "Escalation by round number (today), and round 4 always
escalating".

The seam is skills/run-tests/escalation.md, item by bold title, and for the round-number negative
every sentence of escalation.md, triager-prompt.md and run-tests' SKILL.md.
"""

import re

FIRST_SEEN = "A failure first seen in round 3 or 4"
PERSISTED = "A failure that persisted"
HASH_CHECK = "After a failed hash check"

# Verdicts as the spec writes them, in capitals.
TEST_VERDICT = r"\bTEST\b"
CODE_VERDICT = r"\bCODE\b"

STEP_DOWN_ROW = r"(?i)\brepair step-down\b"
PINNED = r"(?i)\bpin(ned)?\b"
IMPLEMENTER = r"(?i)\bimplementer\b"
ESCALATION_ROW = r"(?i)\brun-tests escalation\b|\bescalation row\b|\bopus\b"
DISPATCHED = r"(?i)\bdispatch\w*"
EARLIER_ROUND = r"(?i)\b(an\s+)?(earlier|previous|prior|last)\s+rounds?\b|\bround\s+before\b"
STILL_FAILS = r"(?i)\bstill\s+(fail\w*|red)\b|\bfail\w*\s+again\b"
NEXT_ROUND = r"(?i)\b(next|following)\s+round\b|\bround\s+after\b"

# The negative: a sentence pairing round 3 or 4 with Opus or the escalation row, with no condition.
ROUND_3_OR_4 = r"(?i)\brounds?\s+(3|4|three|four)\b"
ESCALATION_MODEL = r"(?i)\bopus\b|\bescalation row\b|\brun-tests escalation\b"
CONDITION = (
    r"(?i)\b(when|if|only|unless|still|earlier|previous|prior|hash|not|never|no|neither|nor|unlike|except|again)\b"
    r"|n't|\brather than\b|\binstead of\b|\bpersist\w*|\bsurviv\w*"
)


def test_a_failure_first_seen_in_round_3_or_4_with_a_test_verdict_takes_the_repair_step_down_row(
    escalation_item,
):
    item = escalation_item(FIRST_SEEN)

    assert re.search(TEST_VERDICT, item), (
        f"escalation.md's item '{FIRST_SEEN}' does not name the TEST verdict: {item!r}"
    )
    assert re.search(STEP_DOWN_ROW, item), (
        f"escalation.md's item '{FIRST_SEEN}' does not send a TEST verdict to the repair step-down row: "
        f"{item!r}"
    )


def test_a_failure_first_seen_in_round_3_or_4_with_a_code_verdict_takes_the_pinned_implementer(
    escalation_item,
):
    item = escalation_item(FIRST_SEEN)

    assert re.search(CODE_VERDICT, item), (
        f"escalation.md's item '{FIRST_SEEN}' does not name the CODE verdict: {item!r}"
    )
    assert re.search(PINNED, item), (
        f"escalation.md's item '{FIRST_SEEN}' does not pin the CODE verdict's implementer: {item!r}"
    )
    assert re.search(IMPLEMENTER, item), (
        f"escalation.md's item '{FIRST_SEEN}' does not send a CODE verdict to the implementer: {item!r}"
    )


def test_a_failure_that_persisted_goes_out_on_the_escalation_row(escalation_item):
    item = escalation_item(PERSISTED)

    assert re.search(ESCALATION_ROW, item), (
        f"escalation.md has no item '{PERSISTED}' sending the domain to the run-tests escalation row "
        f"(Opus): {item!r}"
    )


def test_a_failure_that_persisted_is_a_test_dispatched_in_an_earlier_round_that_still_fails(
    escalation_item,
):
    item = escalation_item(PERSISTED)

    assert re.search(DISPATCHED, item), (
        f"escalation.md's item '{PERSISTED}' does not define it as a test that was dispatched: {item!r}"
    )
    assert re.search(EARLIER_ROUND, item), (
        f"escalation.md's item '{PERSISTED}' does not place the dispatch in an earlier round: {item!r}"
    )
    assert re.search(STILL_FAILS, item), (
        f"escalation.md's item '{PERSISTED}' does not say the test still fails: {item!r}"
    )


def test_the_round_after_a_failed_hash_check_escalates(escalation_item):
    item = escalation_item(HASH_CHECK)

    assert re.search(NEXT_ROUND, item), (
        f"escalation.md's item '{HASH_CHECK}' does not name the next round: {item!r}"
    )
    assert re.search(ESCALATION_ROW, item), (
        f"escalation.md's item '{HASH_CHECK}' does not escalate that round for the domain: {item!r}"
    )


def test_no_seam_escalates_to_opus_by_round_number_alone(seam_sentences):
    by_round_number = [
        sentence
        for sentence in seam_sentences
        if re.search(ROUND_3_OR_4, sentence)
        and re.search(ESCALATION_MODEL, sentence)
        and not re.search(CONDITION, sentence)
    ]

    assert by_round_number == [], (
        "a run-tests seam still sends round 3 or 4 to Opus or the escalation row by its number alone"
    )
