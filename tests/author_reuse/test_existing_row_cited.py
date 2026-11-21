"""The test author cites an existing test on an `existing` row instead of writing a new one.

Expected values come from spec test-time-budget, Behaviour 17, data flow "Test author's matrix"
steps 1 and 2, and ticket TTB-06 criterion 1. Before writing a test for a criterion or covered spec
item, the author searches the test directory for the criterion's seam. When an existing test already
proves it, the author writes no new test and records a matrix row with status `existing` and that
test's id.
"""

import re

TABLE ="the plan-and-matrix table"


def test_author_searches_the_test_directory_for_the_seam_before_writing(author_units, unit_matches):
    assert unit_matches(
        author_units, r"\bsearch", r"\btest director(y|ies)\b", r"\bseams?\b", r"\b(before|first)\b"
    ), "no instruction to search the test directory for the criterion's seam before writing"


def test_plan_and_matrix_table_lists_existing_as_a_status(author_section_text, existing_status):
    assert re.search(existing_status, author_section_text(TABLE), re.IGNORECASE), (
        "the table section does not name `existing` as a status"
    )


def test_existing_row_records_the_cited_test_id(
    author_section_units, unit_matches, existing_status
):
    assert unit_matches(author_section_units(TABLE), existing_status, r"\b(test )?ids?\b"), (
        "the table section does not say an `existing` row carries the cited test's id"
    )


def test_existing_row_means_no_new_test_is_written(author_units, unit_matches, existing_status):
    no_new_test = r"\bno new test\b|\bwrites? no\b|\b(not|never)\s+(write|writes|written)\b"

    assert unit_matches(author_units, existing_status, no_new_test), (
        "no instruction says an `existing` row means no new test is written"
    )
