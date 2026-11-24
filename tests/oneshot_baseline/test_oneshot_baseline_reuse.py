"""one-shot's baseline is skipped when a green wide or full run is recorded on the integration tree.

Expected values come from spec rerun-radius, Behaviour 24 ("one-shot's baseline is the wide run on
the integration branch, skipped when a green wide or full run is recorded on that tree"), the
technical constraint that recorded results are keyed by tree hash in the per-repo suite history, and
ticket RR-07 criterion 2 ("whose integration-branch tree has a recorded green wide run, when the
baseline step runs, then it runs no suite and names the recorded run").

Seams: skills/one-shot/SKILL.md, section "Stage 0: prereqs, with the user", step "Baseline.", and
section Ledger. The lookups are `suite-history.py result --kind K [--at REV]`, which prints
`<outcome>  <recorded line>` or `none`, and `suite-history.py covers [--at REV]`, which prints
`yes  <recorded line>` or `no` (bundle, Signatures).
"""

LOOKUP = r"suite-history(\.py)?\s+(result|covers)\b"
INTEGRATION_BRANCH = r"\bintegration branch\b|\bdevelopment\b"
TREE = r"\btree\b|--at\b"
GREEN_FULL = r"\bgreen\b(\W+\w+){0,4}?\W+full[- ]runs?\b|--kind\s+full\b"
ON_RECORD = r"\brecorded\b|\bon record\b|suite-history|\bhistory\b"
GREEN = r"\bgreen\b|\byes\b"
SKIPS = (
    r"\bskip\w*|\bruns? no suite\b|\bruns? nothing\b|\bno suite\b|\bdoes not run\b|\bwithout running\b"
    r"|\bnot run\b|\bnever runs?\b"
)
RECORDED_RUN = r"\brecorded (line|run|result)\b|\bline it prints\b|\bprinted line\b"
NAMES = (
    r"\bnam(e|es|ed|ing)\b|\bcit(e|es|ed|ing)\b|\bquot(e|es|ed|ing)\b|\bwrit(e|es|ten|ing)\b"
    r"|\bcop(y|ies|ied)\b|\bpast(e|es|ed|ing)\b|\bledger\b|\breport"
)
BASELINE = r"\bbaseline\b"


def test_baseline_looks_up_the_suite_history_for_the_tree(baseline_step_units, unit_matches):
    assert unit_matches(baseline_step_units, LOOKUP), (
        "one-shot's Baseline step never looks up a recorded run with `suite-history.py result` or `covers`"
    )


def test_baseline_is_taken_on_the_integration_branch_tree(baseline_step_units, unit_matches):
    assert unit_matches(baseline_step_units, INTEGRATION_BRANCH, TREE), (
        "one-shot's Baseline step does not take the baseline on the integration branch's tree"
    )


def test_baseline_accepts_a_recorded_green_full_run(baseline_step_sentences, unit_matches):
    assert unit_matches(baseline_step_sentences, GREEN_FULL, ON_RECORD), (
        "one-shot's Baseline step does not skip on a green full run recorded on the tree"
    )


def test_baseline_runs_no_suite_when_a_green_run_is_recorded(baseline_step_units, unit_matches):
    assert unit_matches(baseline_step_units, GREEN, ON_RECORD, SKIPS), (
        "one-shot's Baseline step does not run no suite when a green run is recorded on the tree"
    )


def test_baseline_names_the_recorded_run(baseline_step_units, oneshot_ledger_units, unit_matches):
    named_by_the_step = unit_matches(baseline_step_units, RECORDED_RUN, NAMES)
    in_the_ledger_template = unit_matches(oneshot_ledger_units, BASELINE, RECORDED_RUN)

    assert named_by_the_step or in_the_ledger_template, (
        "one-shot's baseline does not name the recorded run it reuses"
    )
