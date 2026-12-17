"""The implementer loads the visual profile after the frontend profile when the ticket changes what
renders.

Expected values come from spec frontend-visual-suite, Behaviour 6 ("Given a ticket whose change
alters what renders, when the implementer loads its profiles, then it reads the core profile, the
frontend profile, the visual profile and the stack profile, in that order. Given a ticket that
changes only hooks or client state, the visual profile is not loaded.") and ticket FVS-02 criterion 1.

Seams: skills/implement/worker.md, section "Process", step "Load the profiles."; agents/implementer.md,
section "Read first". Ruling 7 in the ledger: the order is read from the first mention of each
profile in one sentence of the step, or in the whole step.
"""

# core, then frontend (not the frontend-visual file name), then visual, then stack.
PROFILE_ORDER = (r"\bcore\b", r"\bfrontend\b(?!-visual)", r"\bvisual\b", r"\bstack\b")
VISUAL_PROFILE = r"frontend-visual\b|\bvisual profile\b"


def test_load_step_reads_core_frontend_visual_and_stack_profiles_in_order(
    load_step_text, load_step_sentences, in_order
):
    assert load_step_text != "", "the worker's Process has no step titled `Load the profiles.`"

    assert any(in_order(text, PROFILE_ORDER) for text in [load_step_text, *load_step_sentences]), (
        "the worker's `Load the profiles.` step does not read core, frontend, visual and stack in that order"
    )


def test_load_step_loads_the_visual_profile_when_the_change_alters_what_renders(load_step_sentences, unit_matches):
    assert unit_matches(load_step_sentences, VISUAL_PROFILE, r"\brender"), (
        "the worker's `Load the profiles.` step does not load the visual profile for a change to what renders"
    )


def test_hooks_or_client_state_ticket_does_not_load_the_visual_profile(
    load_step_sentences, implementer_section_sentences, unit_matches, negation
):
    sentences = load_step_sentences + implementer_section_sentences("read first")

    assert unit_matches(sentences, r"\bhooks?\b", r"\bclient state\b", r"\bvisual\b", negation), (
        "neither the load step nor Read first leaves the visual profile out for a hooks or client state ticket"
    )


def test_implementer_read_first_names_the_visual_profile(implementer_section_units, unit_matches):
    assert unit_matches(implementer_section_units("read first"), VISUAL_PROFILE), (
        "the implementer's Read first does not name the visual profile"
    )
