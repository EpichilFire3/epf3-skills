"""The wave loop dispatches a ticket with an open blocker; "wave = blockers all done" is gone.

Expected values come from ticket #173, What to build "The wave loop" ("dispatches any open ticket
of the epic with a frozen spec when the slot gate allows, blockers done or not") and "one-shot"
("Stage 4 inherits the loop through `implement`'s section; its own text that restates 'blockers
all `done`' is brought in line"), and acceptance criterion 3 ("a ticket with an open blocker and a
frozen spec is dispatched when a slot is free; the 'wave = blockers all done' rule is gone from
implement and one-shot"). Seams: skills/implement/SKILL.md, section "Epic orchestration";
skills/one-shot/SKILL.md, section "Stage 4: build". The stale-rule scan is Ruling 1 in the ledger.
"""

FROZEN = r"\bfrozen\b"
# A wave that admits a ticket whatever the state of its blockers ("blockers done or not").
OPEN_BLOCKER = (
    r"\bblockers?\b[^.;]*\b(?:done or not|or not|open|in flight|still open|not `?done)\b"
    r"|\bopen\b[^.;]*\bblockers?\b|\bregardless\b[^.;]*\bblockers?\b"
)
WAVE = r"\bwave\b"
DISPATCH = r"\bdispatch\w*"
EVERY = r"\b(?:every|each|all|any)\b"


def test_wave_loop_dispatches_a_frozen_spec_ticket_with_an_open_blocker(
    epic_raw, epic_units, epic_sentences, unit_matches
):
    # The wave loop is several statements, not one: the wave is defined as the tickets admitted
    # whatever their blockers, the frozen-spec check stays, and the dispatch step dispatches the
    # whole wave. The three together are "an open-blocker, frozen-spec ticket is dispatched".
    assert epic_raw.strip(), "implement has no `Epic orchestration` section"
    assert unit_matches(epic_sentences, WAVE, OPEN_BLOCKER), (
        "the wave definition does not admit a ticket whose blockers are open"
    )
    assert unit_matches(epic_units, FROZEN), (
        "the wave loop no longer keeps the frozen-spec check before a dispatch"
    )
    assert unit_matches(epic_units, WAVE, DISPATCH, EVERY), (
        "the dispatch step does not dispatch every ticket of the wave"
    )


def test_epic_orchestration_has_no_blockers_done_wave_rule(epic_raw, stale_gates):
    assert epic_raw.strip(), "implement has no `Epic orchestration` section"
    assert stale_gates(epic_raw) == []


def test_build_stage_has_no_blockers_done_wave_rule(build_raw, stale_gates):
    assert build_raw.strip(), "one-shot has no `Stage 4: build` section"
    assert stale_gates(build_raw) == []
