"""With no run recorded on the integration tree, one-shot's baseline is the wide run, never the full run.

Expected values come from spec rerun-radius, Behaviour 24 ("one-shot's baseline is the wide run on
the integration branch"), the technical constraints that a full run MUST NOT run for one-shot's
baseline and that recorded results are keyed by tree hash with run kind and outcome in the per-repo
suite history, ticket RR-07 criterion 3 ("Given no recorded run on that tree, then the baseline runs
the wide run, not the full run") and the ticket's Demo (a second start on the same integration tree
skips the baseline).

Seam: skills/one-shot/SKILL.md, section "Stage 0: prereqs, with the user", step "Baseline.". The
record command is `suite-history.py record ... --kind radius|wide|full --outcome green|red` (bundle,
Signatures).
"""

WIDE_RUN = r"\bwide[- ]run\b"
NOTHING_RECORDED = (
    r"\bnone\b|\botherwise\b|\bno\b[^.;]*\b(recorded|on record)\b|\bnot recorded\b"
    r"|\bnothing\b[^.;]*\brecorded\b|\bwithout a recorded\b|\belse\b"
)
RECORD = r"suite-history(\.py)?\s+record\b"
KIND_WIDE = r"--kind\s+wide\b"


def test_baseline_runs_the_wide_run_when_no_run_is_recorded(baseline_step_sentences, unit_matches):
    assert unit_matches(baseline_step_sentences, WIDE_RUN, NOTHING_RECORDED), (
        "one-shot's Baseline step does not run the wide run when no run is recorded on the tree"
    )


def test_baseline_runs_no_full_run(baseline_step_sentences, unexcused_full_runs):
    assert baseline_step_sentences != [], "one-shot's Stage 0 has no Baseline step to read"

    assert unexcused_full_runs(baseline_step_sentences) == [], "one-shot's Baseline step still runs the full run"


def test_baseline_records_its_wide_run_in_the_suite_history(baseline_step_units, unit_matches):
    assert unit_matches(baseline_step_units, RECORD, KIND_WIDE), (
        "one-shot's Baseline step does not record its wide run with `suite-history.py record --kind wide`, "
        "so a second start on the same tree finds nothing to skip on"
    )
