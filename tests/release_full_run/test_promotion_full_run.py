"""devops Release runs the full run on the merged tree before the promotion pull request, or reuses one.

Expected values come from spec rerun-radius, Behaviour 21 and data flow "Promotion to main", the
vocabulary entry "Full run", and ticket RR-09 criteria 1 and 2. The full run runs in devops Release
before the promotion pull request of the integration branch is opened, on the integration branch's
tree after main is merged into it. A green full run recorded on the same tree is reused: Release runs
none and names it. The release summary carries the full run's summary line. A full run goes through
the slot wrapper; its command is owned by run-tests' Process step 4. A recorded result is read with
`suite-history.py result --kind K`, keyed by tree.

The seam is skills/devops/release.md, sections "The full run before a merge into main" and
"Promotion to production".
"""

FULL_RUN = r"\bfull[- ]run\b"
MAIN = r"\bmain\b"
MERGED = r"\bmerged\b|\bafter\b[^.;]*\bmerg\w*"
TREE = r"\btree\b"
BEFORE = r"\bbefore\b"
PULL_REQUEST = r"\bpull request\b|\bPR\b"
SUMMARY_LINE = r"\bfull[- ]run(?:'s)? summary\b|\bsummary line\b"
RELEASE_SUMMARY = r"\brelease summary\b|\bpull request\b"
FULL_RUN_ROW = r"\bfull[- ]run`?\s*\||\bfull[- ]run\b[^.;]*\brow\b|\brow\b[^.;]*\bfull[- ]run\b"
RUNNER_SUMMARY = r"\bsummary line\b|\b(runner|run|test run)(?:'s)? summary\b|\bsummary\b"
RUN_TESTS_FULL_RUN = r"\brun-tests\b|\bepf3-slot\b|\bslot wrapper\b"
SUITE_HISTORY = r"\bsuite-history(\.py)?\b"
RESULT = r"\bresult\b"
KIND_FULL = r"--kind\s+full\b"
GREEN = r"\bgreen\b"
RECORDED = r"\brecord\w*|\bsuite[- ]history\b"
RUNS_NONE = r"\breus\w*|\bskip\w*|\bruns? none\b|\bno full[- ]run\b|\bnot run\b|\binstead\b"
REUSED = r"\breus\w*|\brecorded\b"
NAMES_IT = (
    r"\b(name[sd]?|naming|cit(e|es|ed|ing)|quot(e|es|ed|ing)|shows?|prints?|lists?|carr(y|ies))\b"
    r"|\bin the (release )?summary\b"
)


def test_release_runs_the_full_run_on_the_tree_after_main_is_merged(promotion_units, unit_matches):
    assert unit_matches(promotion_units, FULL_RUN, MAIN, MERGED, TREE), (
        "release.md does not run the full run on the integration branch's tree after main is merged into it"
    )


def test_release_runs_the_full_run_before_the_promotion_pull_request(promotion_units, unit_matches):
    assert unit_matches(promotion_units, FULL_RUN, BEFORE, PULL_REQUEST), (
        "release.md does not run the full run before the promotion pull request opens"
    )


def test_release_summary_carries_the_full_run_summary_line(release_units, unit_matches):
    in_the_release_summary = unit_matches(release_units, SUMMARY_LINE, RELEASE_SUMMARY)
    on_the_full_run_row = unit_matches(release_units, FULL_RUN_ROW, RUNNER_SUMMARY)
    assert in_the_release_summary or on_the_full_run_row, (
        "release.md does not put the full run's summary line in the release summary"
    )


def test_release_full_run_uses_the_run_tests_full_run(full_run_units, unit_matches):
    assert unit_matches(full_run_units, FULL_RUN, RUN_TESTS_FULL_RUN), (
        "release.md's full run section does not run the full run through run-tests' full run or the slot wrapper"
    )


def test_release_looks_up_a_recorded_full_run_in_the_suite_history(promotion_units, unit_matches):
    assert unit_matches(promotion_units, SUITE_HISTORY, RESULT, KIND_FULL), (
        "release.md does not look up a recorded full run with `suite-history.py result --kind full`"
    )


def test_release_runs_no_full_run_when_a_green_one_is_recorded_on_the_tree(promotion_units, unit_matches):
    assert unit_matches(promotion_units, GREEN, RECORDED, TREE, RUNS_NONE), (
        "release.md does not reuse a green full run recorded on the same tree in place of running one"
    )


def test_release_names_the_reused_full_run(promotion_units, unit_matches):
    assert unit_matches(promotion_units, REUSED, FULL_RUN, NAMES_IT), (
        "release.md does not name the recorded full run it reuses"
    )
