"""The epic orchestrator's wave loop, overlap sequencing and machine-level pacing.

Expected values come from spec two-level-orchestration, Behaviour 3, 4 and 5 and data flow "A
ticket through two levels" step 6, and ticket TLO-05 criteria 1 to 3. The epic runs wave after
wave until no ticket can start, on one-shot's build-stage wave loop; a wave is every ticket whose
blockers are done; the next wave forms once every ticket of the current one merged or stopped.
Overlaps are ordered as implement orders a whole wave, and an overlapping ticket is dispatched only
after the one it overlaps merged. The machine level is read before each dispatch: strained waits,
calm or busy goes ahead, no other cap, heavy commands through the slot wrapper.
"""

import re


def test_epic_runs_wave_after_wave_until_no_ticket_can_start(epic_text):
    plain = re.sub(r"[*_]", "", epic_text)
    assert re.search(r"\b(until no|ends when no)\b[^.]*\bcan start\b", plain, re.IGNORECASE), (
        "the loop does not run until no ticket can start"
    )


def test_epic_uses_one_shots_build_stage_wave_loop(epic_paragraph_with):
    assert epic_paragraph_with(r"\bone-shot\b", r"\bwave\b")


def test_a_wave_is_every_ticket_whose_blockers_are_done(epic_paragraph_with):
    assert epic_paragraph_with(r"\bwave\b", r"\bblockers?\b", r"\bdone\b")


def test_next_wave_forms_once_every_ticket_merged_or_stopped(epic_paragraph_with):
    assert epic_paragraph_with(r"\bwave\b", r"\bmerged\b", r"\bstopped\b")


def test_overlapping_tickets_are_ordered_as_implement_orders_a_whole_wave(epic_paragraph_with):
    assert epic_paragraph_with(r"\boverlap", r"\bwhole wave\b")


def test_an_overlapping_ticket_is_dispatched_only_after_the_one_it_overlaps_merged(
    epic_paragraph_with,
):
    assert epic_paragraph_with(r"\boverlap", r"\bafter\b", r"\bmerged\b")


def test_epic_reads_the_machine_level_before_each_dispatch(epic_paragraph_with):
    assert epic_paragraph_with(r"\bmachine level\b", r"\bdispatch")


def test_strained_level_holds_new_dispatches(epic_paragraph_with):
    assert epic_paragraph_with(r"\bstrained\b", r"\b(wait|hold)")


def test_calm_and_busy_levels_let_the_dispatch_go_ahead(epic_paragraph_with):
    assert epic_paragraph_with(r"\bcalm\b", r"\bbusy\b")


def test_no_other_cap_limits_concurrent_orchestrators(epic_text):
    assert re.search(r"\bno\b[^.]*\bcap\b", epic_text, re.IGNORECASE), "no sentence rules out a cap"


def test_heavy_commands_keep_going_through_the_slot_wrapper(epic_text):
    assert re.search(r"\bslot\b", epic_text, re.IGNORECASE)
