"""Ship runs no suite when run-tests' or diagnose's green was recorded on its tree, and quotes the green.

Expected values come from spec rerun-radius, Behaviour 18 ("Ship, before a merge into the integration
branch, uses run-tests' or diagnose's recorded green when it was recorded on ship's tree (behaviour
22)"), Behaviour 22 ("run-tests' or diagnose's green, recorded with a tree, stands for that tree as a
whole: a later stage on the same tree runs no suite"; "A tree that differs from a recorded one only in
the architecture map document counts as the same tree. A reshape of commits that keeps the tree keeps
its results."), data flow "A pipeline ticket" step 4 ("Ship reads the recorded green for the tree and
runs no suite"), and ticket RR-08 criterion 1 ("Given run-tests' green on tree T and a ship run whose
commits were reshaped to the same tree, when ship verifies, then it runs no suite and quotes the
green").

Seam: skills/ship/SKILL.md, Process step 5 "Verify, fresh.", its sub-item "A recorded green stands for
its tree.", and ship's Ledger section for the quoted green.
"""

import pytest

GREEN = r"\bgreen\b"
TREE = r"\btree\b"
# The green is compared with ship's own tree, not taken whatever tree it was recorded on.
SHIP_TREE = (
    r"\^\{tree\}|\bits tree\b|\bship's tree\b|\bsame tree\b|\bHEAD's tree\b|\btree of HEAD\b"
    r"|\bthe tree\b|\bthis tree\b|\bcurrent tree\b|--at\b|\btree <|\btree (hash )?(matches|equals)\b"
)
NO_SUITE = (
    r"\bruns? no suite\b|\bno suite\b|\bruns? nothing\b|\bruns? no tests?\b|\bwithout running\b"
    r"|\bdoes not run\b|\bnot run\b|\bnever runs?\b|\bskip\w*\b|\bno (test )?runs?\b"
    r"|\bno\s+(radius|wide|full)\b[^.;]{0,40}\bruns?\b"
)
QUOTE = (
    r"\bquot\w*|\bcit(e|es|ed|ing)\b|\bnam(e|es|ed|ing)\b|\bcop(y|ies|ied)\b|\bpast(e|es|ed|ing)\b"
    r"|\bwrit(e|es|ten|ing)\b|\brecords? the (green|line)\b"
)
# A reshape keeps the tree: the green is matched by tree, so a squash, reword or rebase keeps it.
RESHAPE = (
    r"\breshap\w*|\brebas\w*|\bsquash\w*|\breword\w*|\bamend\w*|\brewrit\w*|\^\{tree\}"
    r"|\bnot (by |the |its )?(sha|commit)s?\b|\bwhatever (its|the) (commits?|shas?)\b|\bnew shas?\b"
    r"|\bsha\w* (differ|change)\w*"
)
ARCHITECTURE_MAP = r"\barchitecture map\b|ARCHITECTURE\.md|suite-history(\.py)?\s+(result|covers)\b"

STAGES = [
    pytest.param(r"\brun-tests\b", id="run-tests"),
    pytest.param(r"\bdiagnose\b", id="diagnose"),
]


@pytest.mark.parametrize("stage", STAGES)
def test_recorded_green_of_each_stage_stands_for_the_tree(recorded_green_units, unit_matches, stage):
    assert unit_matches(recorded_green_units, stage, GREEN), (
        "step 5's 'A recorded green stands for its tree.' does not reuse this stage's recorded green"
    )


def test_recorded_green_is_matched_on_ship_tree(recorded_green_units, unit_matches):
    assert unit_matches(recorded_green_units, GREEN, TREE, SHIP_TREE), (
        "step 5's recorded-green sub-item does not match the green against ship's own tree"
    )


def test_recorded_green_on_the_tree_runs_no_suite(recorded_green_units, unit_matches):
    assert unit_matches(recorded_green_units, NO_SUITE), (
        "step 5's recorded-green sub-item does not run no suite when the green was recorded on ship's tree"
    )


def test_recorded_green_is_quoted(recorded_green_units, ship_ledger_units, unit_matches):
    quoted_by_the_step = unit_matches(recorded_green_units, GREEN, QUOTE)
    in_the_ledger = unit_matches(ship_ledger_units, GREEN, TREE)

    assert quoted_by_the_step or in_the_ledger, (
        "ship neither quotes the recorded green in step 5 nor carries it with its tree in its ledger"
    )


def test_reshaped_commits_with_the_same_tree_keep_the_green(recorded_green_units, unit_matches):
    assert unit_matches(recorded_green_units, TREE, RESHAPE), (
        "step 5's recorded-green sub-item does not keep the green across a reshape of commits with the same tree"
    )


def test_tree_differing_only_in_the_architecture_map_keeps_the_green(recorded_green_units, unit_matches):
    assert unit_matches(recorded_green_units, ARCHITECTURE_MAP), (
        "step 5's recorded-green sub-item does not count a tree differing only in the architecture map as "
        "the same tree, neither by naming the map nor through the suite-history lookup that applies it"
    )
