"""The test author's report lists `existing` rows as tests not written, each with its cited test.

Expected values come from spec test-time-budget, Behaviour 21, data flow "Test author's matrix" step
3, and ticket TTB-06 criterion 5. The report is the "Report" section of the test author's
instructions, a fenced report block and the prose around it, read here as one collapsed text.
"""

import re

REPORT = "report"


def test_report_lists_existing_rows_as_tests_not_written(author_section_text):
    report = author_section_text(REPORT)
    not_written = r"\bnot (written|write)\b|\bchose not\b|\bdid not write\b|\bunwritten\b"

    assert re.search(r"\bexisting\b", report, re.IGNORECASE), "the report does not name `existing` rows"
    assert re.search(not_written, report, re.IGNORECASE), "the report does not list tests not written"


def test_report_gives_the_cited_test_for_each_existing_row(author_section_text):
    report = author_section_text(REPORT)

    assert re.search(r"\bexisting\b", report, re.IGNORECASE), "the report does not name `existing` rows"
    assert re.search(r"\bcit(ed|es|ing|ation)\b|\btest id\b", report, re.IGNORECASE), (
        "the report does not give the test each `existing` row cited"
    )
