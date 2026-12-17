"""An Audit exceptions row accepts a finding the audit builds outside the page: a screen that fails to load.

Expected values come from spec frontend-visual-suite Behaviour 12 (an audit exception is the only way to
accept a measured finding; a row matching a finding's selector and check accepts it and counts it as an
exception), Failure 3 (a response status of 400 or more is a measured finding on that screen), and the
script's docstring (the exception check names include load, page-error, not-reached and token for the
findings the audit builds outside the page; a row accepts one when its selector is the finding's selector
text as written; exit 0: measured nothing, exit 1: measured findings; the last line is the summary).

The one screen, /bad.html, answers 400; the design doc has no Tokens table. Runs (conftest.py):
load_exception_base_run (no Audit exceptions table), load_exception_accept_run (a row per outside-page
finding of the base run, its check and its selector text, a URL's port moved to this run's),
load_exception_other_check_run (the same selector text with another outside-page check).
"""

import re

OUTSIDE_PAGE_CHECKS = ("load", "page-error", "not-reached", "token")


def test_failing_screen_without_an_exception_is_measured(load_exception_base_run):
    assert load_exception_base_run.returncode == 1, load_exception_base_run.describe()


def test_failing_screen_finding_carries_an_outside_page_check(load_exception_base_run):
    checks = [f.check for f in load_exception_base_run.findings() if f.check in OUTSIDE_PAGE_CHECKS]

    assert checks != [], load_exception_base_run.describe()


def test_exception_row_accepts_the_failing_screen_finding(load_exception_accept_run):
    assert load_exception_accept_run.returncode == 0, load_exception_accept_run.describe()


def test_accepted_failing_screen_finding_is_counted_as_an_exception(load_exception_accept_run):
    counted = re.findall(r"exception", load_exception_accept_run.last_line(), re.IGNORECASE)

    assert counted != [], load_exception_accept_run.describe()


def test_exception_row_for_another_check_leaves_the_failing_screen_measured(load_exception_other_check_run):
    assert load_exception_other_check_run.returncode == 1, load_exception_other_check_run.describe()
