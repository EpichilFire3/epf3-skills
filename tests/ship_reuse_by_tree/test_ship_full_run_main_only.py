"""Ship runs the full run only in a main-only repo, once, in place of the wide run, before its merge.

Expected values come from spec rerun-radius, Behaviour 21 ("The full run runs only before a merge into
main: ... and in ship of a main-only repo, whose every merge is a merge into main, in place of the wide
run. A green full run recorded on the same tree is reused."), Behaviour 18 (a recorded green stands
"except in a main-only repo, where the merge needs a green full run on the tree"), Behaviour 22 ("except
a merge into main, which needs a green full run recorded on the tree"), the technical constraint "A full
run MUST NOT run for ticket work or a merge into the integration branch: not in ... ship of a repo with
an integration branch", the ticket's What to build ("ship runs the full run in place of the wide run and
never merges on a wide-run green"), and ticket RR-08 criteria 4 and 5.

Seams: skills/ship/SKILL.md, Process step 5 "Verify, fresh." and its sub-item "The full run, in a
main-only repo only."; the merge path (step 5, steps 9, 11 and 12, skills/ship/checks.md "Before the
merge"); and for criterion 4 every place ship chooses a suite (step 5 outside the main-only sub-item,
step 8, steps 11 and 12, "Before the merge", checks.md "Sync with the target", skills/ship/moved-target.md).
"""

import re

FULL_RUN = (
    r"\bfull[- ](test[- ])?(run|suite|rerun|re-run)s?\b|\bfull test suite\b|\bwhole (test )?suite\b"
    r"|\bentire (test )?suite\b"
)
MAIN_ONLY_REPO = r"\bmain-only\b|MAIN_ONLY_REPOS"
# A unit about the main-only repo, or about a merge into main, may name the full run.
MAIN_ONLY = MAIN_ONLY_REPO + r"|\binto main\b"
# A sentence naming a full run is excused when a negator stands within four words before it, when the
# full run is the run displaced, or when it names the boundaries the full run belongs to (devops
# Release, a hotfix) or the remote CI ship only reads.
NEGATED = r"(\b(not|never|no|nor|without)\b|n't\b)(\W+\w+){0,4}?\W+(" + FULL_RUN + ")"
DISPLACED = r"\b(instead of|rather than|in place of)\s+(an?\s+|the\s+)?(" + FULL_RUN + ")"
ELSEWHERE = r"\bRelease\b|\bhotfix\b|\bdevops\b|\bCI\b"
EXCUSES = (NEGATED, DISPLACED, ELSEWHERE)
SCOPED_TO_MAIN_ONLY = r"\bmain-only\b[^.;]{0,40}\bonly\b|\bonly\b[^.;]{0,40}\bmain-only\b"
INTEGRATION_BRANCH = r"\bintegration branch\b"
WIDE_RUN = r"\bwide[- ]runs?\b"
IN_PLACE_OF_WIDE = (
    r"\b(in place of|instead of|rather than|replac\w*)\b(\W+\w+){0,2}?\W+wide[- ]runs?\b"
    r"|\bwide[- ]runs?\b[^.;]{0,40}\breplac\w*"
)
ONCE = r"\bonce\b"
GREEN = r"\bgreen\b"
STAGE_GREEN = r"\brun-tests\b|\bdiagnose\b|\brecorded green\b"
EXCEPT = (
    r"\bexcept\b|\bbut\b|\bnot\b|\bnever\b|\bstill\b|\beven\b|\bunless\b|\bneeds?\b|\brequires?\b"
    r"|\bin place of\b|\binstead\b"
)
NOT_ON_WIDE = r"\bin place of\b|\binstead of\b|\brather than\b|\bnot\b|\bnever\b|\breplac\w*"
GREEN_FULL = r"\bgreen\b(\W+\w+){0,3}?\W+full[- ]runs?\b|--kind\s+full\b"
RECORDED = r"\brecorded\b|\bon record\b|suite-history(\.py)?\s+result\b|\bresult\s+--kind\s+full\b"
REUSE = (
    r"\breus\w*|\bruns? no suite\b|\bruns? nothing\b|\bskip\w*|\bstands?\b|\bnot run\b|\bno full run\b"
    r"|\bdoes not run\b"
)


def test_full_run_runs_only_in_a_main_only_repo(verify_units, unit_matches):
    scoped_to_main_only = unit_matches(verify_units, FULL_RUN, SCOPED_TO_MAIN_ONLY)
    refused_for_the_integration_branch = unit_matches(verify_units, NEGATED, INTEGRATION_BRANCH)

    assert scoped_to_main_only or refused_for_the_integration_branch, (
        "step 5 does not confine the full run to a main-only repo"
    )


def test_no_ship_step_runs_a_full_run_outside_a_main_only_repo(run_choice_sentences):
    unexcused = [
        sentence
        for unit, found in run_choice_sentences
        if not re.search(MAIN_ONLY, unit, re.IGNORECASE)
        for sentence in found
        if re.search(FULL_RUN, sentence, re.IGNORECASE)
        and not any(re.search(excuse, sentence, re.IGNORECASE) for excuse in EXCUSES)
    ]

    assert unexcused == [], (
        "ship runs a full run outside a main-only repo, where every merge is into the integration branch"
    )


def test_main_only_repo_runs_the_full_run_in_place_of_the_wide_run(full_run_item_units, unit_matches):
    assert unit_matches(full_run_item_units, FULL_RUN, IN_PLACE_OF_WIDE), (
        "step 5's main-only sub-item does not run the full run in place of the wide run"
    )


def test_main_only_repo_needs_a_green_full_run_despite_a_recorded_green(verify_units, unit_matches):
    assert unit_matches(verify_units, MAIN_ONLY_REPO, STAGE_GREEN, FULL_RUN, EXCEPT), (
        "step 5 lets run-tests' or diagnose's recorded green stand in a main-only repo instead of a green "
        "full run on the tree"
    )


def test_main_only_full_run_runs_once(merge_path_units, unit_matches):
    assert unit_matches(merge_path_units, FULL_RUN, ONCE), (
        "ship does not run the main-only repo's full run once before its merge"
    )


def test_main_only_merge_never_stands_on_a_wide_run_green(merge_path_units, unit_matches):
    assert unit_matches(merge_path_units, MAIN_ONLY_REPO, GREEN, WIDE_RUN, NOT_ON_WIDE), (
        "ship's merge path lets a main-only repo merge on a wide-run green"
    )


def test_main_only_repo_reuses_a_green_full_run_recorded_on_the_tree(verify_units, unit_matches):
    assert unit_matches(verify_units, GREEN_FULL, RECORDED, REUSE), (
        "step 5 does not reuse a green full run recorded on the same tree"
    )
