"""One-shot's stop table no longer holds a ticket sent `back to run-tests`; a breaker park still does.

Expected values come from spec rerun-radius, Behaviour 28 ("`back to run-tests` is no longer a stop
for the ticket orchestrator, implement or one-shot. Only run-tests' breaker ends the loop.") and
ticket RR-11 criterion 4 ("Given one-shot's table, then `back to run-tests` no longer holds a ticket;
a breaker park still does").

Seam: skills/one-shot/SKILL.md, section "Stage 4: build", its table headed `| Outcome | In a run |`,
one row per ticket end: the Outcome cell first, the In a run cell after it.
"""

import re

BACK = r"\bback to run-tests\b"
PARKED = r"\bparked\b|\bbreaker\b"
HELD = r"\bheld\b|\bholds?\b"
EXEMPT = r"\b(?:not|no|never|nothing|nor|instead|rather|longer)\b|n't\b"


def test_stop_table_does_not_hold_a_ticket_sent_back_to_run_tests(oneshot_stop_rows):
    assert oneshot_stop_rows != [], "one-shot's build stage has no stop table rows to read"

    holding = [
        row
        for row in oneshot_stop_rows
        if re.search(BACK, row[0], re.IGNORECASE)
        and re.search(HELD, " ".join(row[1:]), re.IGNORECASE)
        and not re.search(EXEMPT, " ".join(row[1:]), re.IGNORECASE)
    ]

    assert holding == [], f"one-shot's stop table still holds a ticket for `back to run-tests`: {holding!r}"


def test_stop_table_holds_a_ticket_parked_at_the_breaker(oneshot_stop_rows):
    holding = [
        row
        for row in oneshot_stop_rows
        if re.search(PARKED, row[0], re.IGNORECASE) and re.search(HELD, " ".join(row[1:]), re.IGNORECASE)
    ]

    assert holding != [], f"one-shot's stop table has no row holding a ticket parked at the breaker: {oneshot_stop_rows!r}"
