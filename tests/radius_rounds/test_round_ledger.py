"""What a round writes to its ledger, and the green status with its sha and tree.

Expected values come from spec rerun-radius, Behaviour 15 (each stage writes a radius block to its
ledger, with the command and its summary line verbatim), Behaviour 17 (run-tests records green with
the sha and the tree), Behaviour 25 (the first radius run's per-test durations give the ticket's
new-test time) and data flow "A pipeline ticket" step 3 (green: the implementer's wide run still
covers the tree), and ticket RR-06 criteria 3, 4 and 5.

The seams are skills/run-tests/SKILL.md, sections "Ledger" (the fenced ROUND block, each row a
lowercase label then its value, the radius row running onto continuation lines), "Process" step 4 "Run" and "Report", and skills/implement/ledger.md,
section "Header". The new-test time comes from `suite-history.py newtime` (bundle, Signatures).
"""

NEW_TEST = "New-test time"

COVERING = r"\bcover(s|ed|ing)?\b"
SUMMARY_LINE = r"\bsummary line\b"
VERBATIM = r"\bverbatim\b"
NEWTIME = r"\bnewtime\b"
FIRST_RADIUS = r"\bfirst radius run\b|\bround 1\b"
GREEN = r"\bgreen\b"
SHA = r"\bsha\b"
TREE = r"\btree\b"


def test_round_block_has_a_radius_row(round_labels):
    assert "radius" in round_labels, f"the ROUND block has no radius row; its rows are {round_labels!r}"


def test_round_block_has_a_new_test_row(round_labels):
    assert "new-test" in round_labels, f"the ROUND block has no new-test row; its rows are {round_labels!r}"


def test_round_block_wide_row_names_the_covering_run(round_row, unit_matches):
    value = round_row("wide")

    assert unit_matches([value], COVERING), f"the ROUND block's wide row does not name the covering run: {value!r}"


def test_radius_block_carries_the_summary_line_verbatim(run_step_units, round_row, unit_matches):
    assert unit_matches([*run_step_units, round_row("radius")], SUMMARY_LINE, VERBATIM), (
        "neither step 4 nor the ROUND block's radius row writes the command's summary line verbatim"
    )


def test_new_test_time_comes_from_the_first_radius_run_through_newtime(run_paragraph, unit_matches):
    paragraph = run_paragraph(NEW_TEST)

    assert unit_matches([paragraph], NEWTIME, FIRST_RADIUS), (
        f"step 4 does not take the new-test time from the first radius run with `newtime`: {paragraph!r}"
    )


def test_report_records_green_with_the_sha_and_the_tree(report_units, unit_matches):
    assert unit_matches(report_units, GREEN, SHA, TREE), (
        "run-tests' Report section never records green with the sha and the tree"
    )


def test_ledger_header_status_reads_green_with_a_sha_and_a_tree(ledger_header_units, unit_matches):
    assert ledger_header_units != [], "skills/implement/ledger.md has no Header section to read"

    assert unit_matches(ledger_header_units, GREEN, SHA, TREE), (
        "the ledger Header grammar never has the status read green with a sha and a tree"
    )
