"""A sync with a moved target runs the radius of the incoming diff and the wide run.

Expected values come from spec rerun-radius, Behaviour 19 ("When ship syncs the ticket branch with a
moved target, it runs the radius of the incoming diff and the wide run") and ticket RR-08 criterion 6
("Given a target sync, then ship runs the radius of the incoming diff and the wide run").

Seams: skills/ship/checks.md, subsection "Sync with the target" under "Git state", and the whole of
skills/ship/moved-target.md ("When the target moved" and the paragraphs after it).
"""

RADIUS = r"\bradius\b"
# The incoming diff: what the moved target brought into the ticket branch.
INCOMING = (
    r"\bincoming\b|\bbrought in\b|\bthe sync brought\b|\bthe target's new commits\b"
    r"|\bnew commits (on|of) the target\b|--base\s+\S*(old|previous)\S*"
)
WIDE_RUN = r"\bwide[- ]runs?\b"
# A sentence where no negator stands within four words before the wide run.
NOT_NEGATED_WIDE = r"^(?!.*(\b(not|never|no|nor|without)\b|n't\b)(\W+\w+){0,4}?\W+wide[- ]runs?\b)"
RUNS = r"\bruns?\b|\bthen\b|\band\b"


def test_sync_runs_the_radius_of_the_incoming_diff(sync_units, unit_matches):
    assert unit_matches(sync_units, RADIUS, INCOMING), (
        "the sync with a moved target does not run the radius of the incoming diff"
    )


def test_sync_runs_the_wide_run(sync_sentences, unit_matches):
    assert unit_matches(sync_sentences, WIDE_RUN, RUNS, NOT_NEGATED_WIDE), (
        "the sync with a moved target does not run the wide run"
    )
