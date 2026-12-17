"""An audit exception is the only way to accept a measured finding.

Expected values come from spec frontend-visual-suite Behaviour 12 (given an audit exception row in the
design doc matching a finding's selector and check, when the audit measures, then that finding is
accepted and counted as an exception) and the script's docstring (exit 0: it ran and measured nothing;
exit 1: the report holds measured findings; the last line of the report is the summary).

The page is a clean one plus a 13 px padding on #excepted (fixtures/marked.html). The base run has no
Audit exceptions table; the other two copy the selector the base run's padding finding carries into a
row, once with the check `padding` and once with `margin`. Runs (conftest.py): exception_base_run,
exception_accept_run, exception_other_check_run.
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
