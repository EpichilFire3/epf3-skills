"""devops Release runs the full run on a hotfix branch before its merge into main.

Expected values come from spec rerun-radius, Behaviour 21, and ticket RR-09 criterion 4. The full
run runs only before a merge into main, and on a hotfix branch before its merge.

The seam is skills/devops/release.md, sections "The full run before a merge into main" and "Hotfix".
"""

HOTFIX = r"\bhotfix\b"
FULL_RUN = r"\bfull[- ]run\b"
BEFORE = r"\bbefore\b"
MERGE = r"\bmerg\w*"


def test_a_hotfix_branch_gets_the_full_run_before_its_merge(hotfix_units, unit_matches):
    assert unit_matches(hotfix_units, HOTFIX, FULL_RUN, BEFORE, MERGE), (
        "release.md does not run the full run on a hotfix branch before its merge"
    )
