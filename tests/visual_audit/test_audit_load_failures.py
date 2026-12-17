"""A screen that fails to load is a measured finding, and the audit goes on with the next screen.

Expected values come from spec frontend-visual-suite Failure 3 (a screen whose navigation errors, whose
response status is 400 or more, or whose page throws an uncaught error is a measured finding on that
screen, and the audit goes on with the next) and Behaviour 18 with the technical constraint "one render
per screen per state per width, with no retry".

Each run (conftest.py, load_failure_run) lists the failing screen first and /after.html second. The
next screen is a clean page whose only measured value is a 13 px padding on #after-marker, so a finding
that does not name #after-marker comes from the failing screen. Causes: /bad.html answers 400 (the
bound), /flaky.html answers 500 the first time only (a retry would render it clean), /throws.html throws
an uncaught error, /hangup.html closes the connection with no response.
"""


def test_failing_screen_is_a_measured_finding(load_failure_run):
    from_failing = [f for f in load_failure_run.findings() if "after-marker" not in f.line]

    assert from_failing != [], load_failure_run.describe()


def test_audit_goes_on_with_the_next_screen_after_a_failing_one(load_failure_run):
    assert load_failure_run.naming("padding", "after-marker") != [], load_failure_run.describe()
