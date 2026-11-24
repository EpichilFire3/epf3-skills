"""What diagnose's ledger shows after verifying a fix, and the result it records with the tree.

Expected values come from spec rerun-radius, Behaviour 23 ("diagnose verifies a fix with the radius
run and the wide run once, and records the result; ship reuses it under behaviour 22"), Behaviour 22
("Every recorded result carries the tree hash, the run kind (radius, wide or full) ... and the
outcome"; "run-tests' or diagnose's green, recorded with a tree, stands for that tree as a whole"),
the technical constraint that recorded results are keyed by tree hash with run kind and outcome in
the per-repo suite history, and ticket RR-07 criterion 1 ("its ledger shows a radius block and one
wide run ... and green with a sha and a tree").

Seams: skills/diagnose/SKILL.md, section Ledger, and section Process with its step "Verify, here.";
for the record, also skills/implement/worker.md step "Verify." that diagnose's verify step points to.
The record command is `suite-history.py record ... --kind radius|wide|full --outcome green|red`
(bundle, Signatures).
"""

RADIUS = r"\bradius\b"
RADIUS_BLOCK = r"\bradius block\b"
WIDE_RUN = r"\bwide[- ]run\b"
LEDGER = r"\bledger\b"
GREEN = r"\bgreen\b"
SHA = r"\bsha\b"
TREE = r"\btree\b"
RECORD = r"suite-history(\.py)?\s+record\b"
KIND_WIDE = r"--kind\s+wide\b"
OUTCOME = r"--outcome\b"
WORKER_DOC = r"\bworker\.md\b"
TEST_RUNS = r"\bTest runs\b"


def test_ledger_shows_the_radius_block(diagnose_ledger_units, diagnose_process_units, unit_matches):
    in_ledger_section = unit_matches(diagnose_ledger_units, RADIUS)
    pasted_by_a_step = unit_matches(diagnose_process_units, RADIUS_BLOCK, LEDGER)

    assert in_ledger_section or pasted_by_a_step, "diagnose's ledger does not hold the radius block"


def test_ledger_shows_the_wide_run(diagnose_ledger_units, verify_step_units, unit_matches):
    in_ledger_section = unit_matches(diagnose_ledger_units, WIDE_RUN)
    written_by_verify = unit_matches(verify_step_units, WIDE_RUN, LEDGER)

    assert in_ledger_section or written_by_verify, "diagnose's ledger does not hold the wide run"


def test_ledger_records_green_with_a_sha_and_a_tree(diagnose_ledger_units, verify_step_units, unit_matches):
    in_ledger_section = unit_matches(diagnose_ledger_units, GREEN, SHA, TREE)
    written_by_verify = unit_matches(verify_step_units, GREEN, SHA, TREE, LEDGER)

    assert in_ledger_section or written_by_verify, "diagnose's ledger never records green with a sha and a tree"


def test_verify_records_the_wide_run_in_the_suite_history(
    diagnose_process_units, verify_step_units, worker_verify_step_units, unit_matches
):
    recorded_in_diagnose = unit_matches(diagnose_process_units, RECORD, KIND_WIDE, OUTCOME)
    points_to_worker = unit_matches(verify_step_units, WORKER_DOC, TEST_RUNS)
    recorded_by_worker_step = unit_matches(worker_verify_step_units, RECORD, KIND_WIDE, OUTCOME)

    assert recorded_in_diagnose or (points_to_worker and recorded_by_worker_step), (
        "diagnose does not record the wide run with `suite-history.py record --kind wide --outcome`, "
        "neither in its Process nor in the worker.md Test runs step its verify step points to, "
        "so the suite history gets no result keyed by the tree for ship to reuse"
    )
