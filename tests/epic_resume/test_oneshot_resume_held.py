"""A held ticket across a resumed one-shot run.

Seam: skills/one-shot/SKILL.md, sections "Resume" and "Stage 4: build" (ledger, Bundle). Spec
two-level-orchestration, Behaviour 41: "an epic run continues when the user runs its command again:
[...] `/one-shot <slug>` by one-shot's Resume. [...] Under one-shot, a ticket the run ledger records
as held stays held and is not re-dispatched, and its skipped dependents stay skipped (31)." Ticket
TLO-08 criterion 3.
"""

RESUME = "resume"
BUILD = "stage 4: build"
HELD = r"\bheld\b"
NOT_REDISPATCHED = r"\b(not|never|no|instead of|rather than)\b[^.]*\bre-?dispatch"


def test_resume_section_covers_a_held_ticket(oneshot_unit_with):
    assert oneshot_unit_with([RESUME], HELD), "Resume says nothing about a held ticket"


def test_resume_reads_held_tickets_from_the_run_ledger(oneshot_unit_with):
    assert oneshot_unit_with([RESUME, BUILD], HELD, r"\b(run )?ledger\b", NOT_REDISPATCHED)


def test_held_ticket_stays_held(oneshot_unit_with):
    assert oneshot_unit_with([RESUME, BUILD], r"\b(stays?|remains?)\s+held\b")


def test_held_ticket_is_not_redispatched(oneshot_unit_with):
    assert oneshot_unit_with([RESUME, BUILD], HELD, NOT_REDISPATCHED)


def test_skipped_dependents_stay_skipped(oneshot_unit_with):
    assert oneshot_unit_with([RESUME, BUILD], r"\bdependents?\b", r"\b(stay|stays|remain|remains)\s+skipped\b")
