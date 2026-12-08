"""The implementer reports a needed test change as blocked with a Test change field.

Spec dispatch-binding-and-test-edits, Behaviour 10; ticket DBT-02, acceptance criterion 1: "its
branch carries the source change committed and its blocked report's Test change field names only
the test file, with the spec item that requires its change." The implementer's instructions are
agents/implementer.md and skills/implement/worker.md; a statement may sit in either. The technical
constraint "a test change rides on blocked with a field" rules out a new status.
"""

TEST_CHANGE = r"(?i)\btest change\b"
IMPLEMENTER_DOCS = ("implementer", "worker")


def test_implementer_instructions_report_a_test_change_as_blocked(has_sentence_with):
    assert has_sentence_with(IMPLEMENTER_DOCS, TEST_CHANGE, r"(?i)\bblocked\b"), (
        "no sentence ties the Test change field to a blocked report"
    )


def test_implementer_instructions_name_the_spec_item_for_each_test_file(has_sentence_with):
    assert has_sentence_with(IMPLEMENTER_DOCS, TEST_CHANGE, r"(?i)\bspec item"), (
        "no sentence gives each test file in the Test change field its spec item"
    )


def test_implementer_instructions_commit_the_code_part_before_reporting_the_test_change(
    has_sentence_with,
):
    assert has_sentence_with(
        IMPLEMENTER_DOCS, TEST_CHANGE, r"(?i)\bcommit\w*", r"(?i)\b(code|source)\b"
    ), "no sentence has the code part committed before the Test change is reported"


def test_implementer_instructions_name_test_files_only_in_the_test_change_field(has_sentence_with):
    # Spec Behaviour 10: "The field names test files only." The sentence may name the field as
    # "Test change" or as "the field".
    assert has_sentence_with(
        IMPLEMENTER_DOCS,
        r"(?i)\b(test change|the field)\b",
        r"(?i)\bonly\b",
        r"(?i)\btest files?\b",
    ), "no sentence limits the Test change field to test files"
