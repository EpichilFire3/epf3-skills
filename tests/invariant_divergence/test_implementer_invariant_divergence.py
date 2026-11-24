"""The implementer reports a requirement that would break an invariant as `divergence`, quoting both.

Expected values come from spec rerun-radius, Behaviour 51: "When a change contradicts an invariant
stated in the architecture map, that is a divergence and the ticket stops. The map's invariant is
never edited to fit the change." and "The implementer reports a ticket or spec requirement that
would break an invariant as `divergence`, quoting both." Ticket RR-17 criterion 2: "Given a ticket
or spec requirement that would break an invariant, when the implementer meets it, then it reports
`divergence` quoting both and changes nothing for that item."

The seam is the implementer: skills/implement/worker.md, section "Discovered work, divergence,
blocked", and agents/implementer.md, section "Statuses", read together one unit (paragraph or list
item) at a time. Every clause is looked for in a unit that also names the invariant.
"""

INVARIANT = r"\binvariants?\b"
BREAKS = r"\b(break|breaks|broke|broken|breaking|contradict\w*|violat\w*|conflict\w*)\b"
REQUIREMENT = r"\b(ticket|spec|requirement)s?\b"
DIVERGENCE = r"\bdivergence\b"
QUOTES_BOTH = (
    r"\bquot\w*\b[^.;]{0,15}\bboth\b"
    r"|\bquot\w*\b[^.;]{0,60}\b(requirement|ticket|spec)\b[^.;]{0,40}\binvariants?\b"
    r"|\bquot\w*\b[^.;]{0,60}\binvariants?\b[^.;]{0,40}\b(requirement|ticket|spec)\b"
)
CHANGES_NOTHING = (
    r"\bchang\w* nothing\b"
    r"|\bnothing\b[^.;]{0,30}\b(chang|edit|implement|writ|buil|touch)\w*"
    r"|\b(not|never|no)\b[^.;]{0,30}\b(chang|edit|implement|writ|buil|touch|modif)\w*"
    r"|\bunchanged\b|\buntouched\b"
)
ARCHITECTURE_MAP = r"ARCHITECTURE\.md|\barchitecture map\b|\bthe map\b|\bcodebase map\b"


def test_implementer_reports_a_requirement_that_breaks_an_invariant_as_divergence(
    implementer_units, unit_matches
):
    assert unit_matches(implementer_units, INVARIANT, BREAKS, REQUIREMENT, DIVERGENCE), (
        "neither worker.md's 'Discovered work, divergence, blocked' nor implementer.md's 'Statuses' "
        f"reports a ticket or spec requirement that breaks an invariant as divergence: {implementer_units!r}"
    )


def test_implementer_divergence_quotes_both(implementer_units, unit_matches):
    assert unit_matches(implementer_units, INVARIANT, DIVERGENCE, QUOTES_BOTH), (
        "the implementer's invariant divergence does not quote both the requirement and the invariant"
    )


def test_implementer_changes_nothing_for_an_item_that_breaks_an_invariant(
    implementer_units, unit_matches
):
    assert unit_matches(implementer_units, INVARIANT, BREAKS, CHANGES_NOTHING), (
        "the implementer's text does not change nothing for an item that would break an invariant"
    )


def test_implementer_invariant_is_the_architecture_maps(implementer_units, unit_matches):
    assert unit_matches(implementer_units, INVARIANT, DIVERGENCE, ARCHITECTURE_MAP), (
        "the implementer's invariant divergence does not name the invariant as one stated in the "
        "architecture map (docs/ARCHITECTURE.md)"
    )
