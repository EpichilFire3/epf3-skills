"""Recon's refresh reports a change that breaks a stated invariant as a divergence and leaves it be.

Expected values come from spec rerun-radius, Behaviour 51: "Recon's refresh, which asks whether a
change broke an invariant, reports the break as a divergence naming the invariant and the changed
lines. It does not rewrite that section." and "The map's invariant is never edited to fit the
change." Ticket RR-17 criterion 1: "Given a change that breaks a stated invariant, when recon
refreshes, then it reports a divergence naming the invariant and the changed lines, and leaves the
section unchanged."

The seam is the "Refresh" section of skills/recon/SKILL.md, read one unit (paragraph or list item)
at a time. Every clause is looked for in a unit that also names the invariant.
"""

INVARIANT = r"\binvariants?\b"
BROKEN = r"\b(break|breaks|broke|broken|breaking|contradict\w*|violat\w*|conflict\w*)\b"
DIVERGENCE = r"\bdiverg\w*"
NAMES_THE_INVARIANT = r"\b(nam\w*|quot\w*|cit(e|es|ed|ing)|identif\w*)\b[^.;]{0,40}\binvariants?\b"
CHANGED_LINES = r"\bchanged lines?\b|\blines?\b[^.;]{0,40}\bchang\w*|\bchang\w*[^.;]{0,40}\blines?\b"
NOT_REWRITTEN = (
    r"\b(not|never|no)\b[^.;]{0,40}\b(rewrit|edit|chang|updat|touch|modif|amend|fix)\w*"
    r"|\bunchanged\b|\buntouched\b|\bas it (is|stands)\b"
)


def test_refresh_reports_a_broken_invariant_as_a_divergence(refresh_units, unit_matches):
    assert unit_matches(refresh_units, INVARIANT, BROKEN, DIVERGENCE), (
        "recon SKILL.md's Refresh section does not report a change that breaks an invariant as a "
        f"divergence: {refresh_units!r}"
    )


def test_refresh_divergence_names_the_invariant(refresh_units, unit_matches):
    assert unit_matches(refresh_units, DIVERGENCE, NAMES_THE_INVARIANT), (
        "recon SKILL.md's Refresh section reports an invariant divergence without naming the invariant"
    )


def test_refresh_divergence_names_the_changed_lines(refresh_units, unit_matches):
    assert unit_matches(refresh_units, INVARIANT, DIVERGENCE, CHANGED_LINES), (
        "recon SKILL.md's Refresh section reports an invariant divergence without the changed lines"
    )


def test_refresh_leaves_a_broken_invariant_unchanged(refresh_units, unit_matches):
    assert unit_matches(refresh_units, INVARIANT, BROKEN, NOT_REWRITTEN), (
        "recon SKILL.md's Refresh section does not leave the section of a broken invariant unchanged"
    )
