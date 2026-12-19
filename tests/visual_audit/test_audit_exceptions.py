"""An audit exception is the only way to accept a measured finding.

Expected values come from spec frontend-visual-suite Behaviour 12 (given an audit exception row in the
design doc matching a finding's selector and check, when the audit measures, then that finding is
accepted and counted as an exception) and the script's docstring (exit 0: it ran and measured nothing;
exit 1: the report holds measured findings; the last line of the report is the summary).

The page is a clean one plus a 13 px padding on #excepted (fixtures/marked.html). The base run has no
Audit exceptions table; two runs copy the selector the base run's padding finding carries into a row, once
with the check `padding` and once with `margin`. A row must name a part of the page (#208): one covering
the whole page is ignored and reported, one for `main *` accepts, and a matching row also takes a stress
finding off the list. Accepted findings hide no others: they do not use up the overflow check's limit of
6 elements, and a stress finding no row matches stays listed when the same element had another finding of
that check accepted in the normal render (fixtures/partly-excepted.html). Runs (conftest.py):
exception_base_run, exception_accept_run, exception_other_check_run, exception_whole_page_run,
exception_scoped_run, exception_stress_run, exception_partial_run, ghost_run.
"""

import re


def test_off_scale_value_without_an_exception_blocks(exception_base_run):
    assert exception_base_run.returncode == 1, exception_base_run.describe()


def test_exception_row_matching_selector_and_check_accepts_the_finding(exception_accept_run):
    assert exception_accept_run.returncode == 0, exception_accept_run.describe()


def test_accepted_finding_is_counted_as_an_exception(exception_accept_run):
    counted = re.findall(r"exception", exception_accept_run.last_line(), re.IGNORECASE)

    assert counted != [], exception_accept_run.describe()


def test_exception_row_for_another_check_leaves_the_finding_measured(exception_other_check_run):
    assert exception_other_check_run.returncode == 1, exception_other_check_run.describe()


def test_exception_row_for_the_whole_page_accepts_nothing(exception_whole_page_run):
    assert exception_whole_page_run.returncode == 1, exception_whole_page_run.describe()


def test_exception_row_for_the_whole_page_is_reported_as_ignored(exception_whole_page_run):
    ignored = [line for line in exception_whole_page_run.report.splitlines() if "ignored" in line and "whole page" in line]

    assert len(ignored) == 1, exception_whole_page_run.describe()


def test_exception_row_for_a_part_of_the_page_accepts_the_findings_in_it(exception_scoped_run):
    assert exception_scoped_run.returncode == 0, exception_scoped_run.describe()


def test_exception_row_takes_matching_stress_findings_off_the_list(ghost_run, exception_stress_run):
    assert ghost_run.stress_naming("rtl-trap", "rtl-anchor") != [], ghost_run.describe()
    assert exception_stress_run.stress_naming("rtl-trap", "rtl-anchor") == [], exception_stress_run.describe()


def test_accepted_overflow_findings_leave_room_for_one_outside_the_named_part(exception_partial_run):
    assert exception_partial_run.naming("overflow", "wide-outside") != [], exception_partial_run.describe()


def test_stress_finding_no_row_matches_stays_listed_beside_an_accepted_one(exception_partial_run):
    _, _, after = exception_partial_run.report.partition("## Accepted exceptions")
    accepted = after.partition("\n## ")[0]
    # A stress line opens with `<route> <width> <state>: `, so its check stands after that colon.
    overlaps = [f for f in exception_partial_run.stress_naming("meets-both") if ": overlap " in f.line]
    listed = [f for f in overlaps if "#unnamed-part" in f.measured]

    assert "meets-both" in accepted, exception_partial_run.describe()
    assert listed != [], exception_partial_run.describe()
