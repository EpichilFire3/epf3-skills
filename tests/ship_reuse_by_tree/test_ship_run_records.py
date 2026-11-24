"""Ship records each run it makes with its tree, kind and outcome, and its ledger shows the radius block.

Expected values come from spec rerun-radius, Behaviour 22 ("Every recorded result carries the tree
hash, the run kind (radius, wide or full), the selection for a radius run, and the outcome"), the
technical constraint "Recorded results are keyed by tree hash with run kind, selection and outcome, in
the per-repo suite history shared by worktrees", the ticket's What to build ("Results are recorded with
tree and kind") and its Demo ("Ship a ticket after a test-only fix wave and read its ledger: one radius
block, no wide or full run").

Seams: skills/ship/SKILL.md, the whole file for the record and section Ledger (with Process for a
step that writes the radius block to the ledger). The record command is `suite-history.py record
--ticket N --sha SHA --workers W --summary FILE [--kind radius|wide|full --outcome green|red [--selection
TESTS]]`, which writes the tree from the sha (bundle, Signatures).
"""

RECORD = r"suite-history(\.py)?\s+record\b"
KIND = r"--kind\b"
OUTCOME = r"--outcome\b"
SELECTION = r"--selection\b"
RECORD_WORD = r"\brecord\w*"
KIND_WORD = r"\bkind\b"
OUTCOME_WORD = r"\boutcome\b"
TREE = r"\btree\b"
SELECTION_WORD = r"\bselection\b"
RADIUS = r"\bradius\b"
RADIUS_BLOCK = r"\bradius block\b"
LEDGER = r"\bledger\b"


def test_ship_records_each_run_with_its_kind_and_outcome(ship_units, unit_matches):
    by_the_command = unit_matches(ship_units, RECORD, KIND, OUTCOME)
    in_prose = unit_matches(ship_units, RECORD_WORD, KIND_WORD, OUTCOME_WORD, TREE)

    assert by_the_command or in_prose, (
        "ship never records the runs it makes with their tree, kind and outcome"
    )


def test_ship_records_a_radius_run_with_its_selection(ship_units, unit_matches):
    by_the_command = unit_matches(ship_units, RECORD, SELECTION)
    in_prose = unit_matches(ship_units, RECORD_WORD, RADIUS, SELECTION_WORD)

    assert by_the_command or in_prose, "ship never records a radius run with its selection"


def test_ship_ledger_holds_the_radius_block(ship_ledger_units, ship_process_units, unit_matches):
    in_ledger_section = unit_matches(ship_ledger_units, RADIUS)
    pasted_by_a_step = unit_matches(ship_process_units, RADIUS_BLOCK, LEDGER)

    assert in_ledger_section or pasted_by_a_step, "ship's ledger does not hold the radius block"
