"""The matrix check holds an `existing` row's test id to the on-disk rule, completeness unchanged.

Expected values come from spec test-time-budget, Behaviour 18, and ticket TTB-06 criterion 2. A test
id on an `existing` row MUST exist on disk, under the same check as a `covered` row's id. A matrix
with `existing` rows passes the same completeness rule as before: every criterion and covered item
has a row, and no row is `missing` or `unsourced`. The check is step "Matrix check" of the
implement-tests skill's Process; the table it reads is defined in the test author's instructions.
"""

import re

import pytest

FAILING_STATUSES = ["missing", "unsourced"]


def test_matrix_check_requires_an_existing_rows_test_id_on_disk(
    matrix_check_step, sentence_matches, existing_status
):
    assert matrix_check_step, "implement-tests Process has no step titled Matrix check"
    assert sentence_matches(matrix_check_step, existing_status, r"\bon disk\b"), (
        "the Matrix check does not require an `existing` row's test id to exist on disk"
    )


def test_plan_and_matrix_table_requires_an_existing_rows_test_id_on_disk(
    author_section_units, unit_matches, existing_status
):
    found = author_section_units("the plan-and-matrix table")

    assert unit_matches(found, existing_status, r"\bon disk\b"), (
        "the table section does not say an `existing` row's test id must exist on disk"
    )


def test_matrix_check_requires_a_row_for_every_criterion(matrix_check_step):
    assert re.search(r"\bevery\b[^.]*\bcriterion\b", matrix_check_step, re.IGNORECASE), (
        "the Matrix check no longer requires a row for every criterion"
    )


@pytest.mark.parametrize("status", FAILING_STATUSES, ids=FAILING_STATUSES)
def test_matrix_check_still_fails_the_status(matrix_check_step, status):
    assert re.search(rf"\b{status}\b", matrix_check_step), f"the Matrix check no longer names `{status}`"
