"""A red full run in devops Release stops the promotion with a `/diagnose` line per failure, filing nothing.

Expected values come from spec rerun-radius, Failure 43, data flow "Promotion to main" step 3, the
rejected option "Filing a bug ticket per failure of a red full run at Release", the vocabulary entry
"Parallel-unsafe test", and ticket RR-09 criterion 3. A red full run (after the serial rerun of its
failures) stops the promotion: no pull request is opened. The release summary lists each failing test
with a `/diagnose <test id>` line. Nothing is filed. A test green only through the serial rerun is
reported as parallel-unsafe, not a stop.

The seam is skills/devops/release.md, sections "The full run before a merge into main" and
"Promotion to production".
"""

RED = r"\bred\b"
NO_PULL_REQUEST = r"\b(no|not|never|nor|without)\b[^.;]*(\bpull request\b|\bPR\b)"
DIAGNOSE_LINE = r"/diagnose\s+<[^>]*\bid\b[^>]*>"
EACH = r"\b(each|every)\b"
FAILURE = r"\bfail\w*"
RED_OR_FAILURE = r"\bred\b|\bfail\w*"
NOT_FILED = (
    r"\b(no|nothing|never|not|nor)\b[^.;]*?"
    r"(\bfil(e|es|ed|ing)\b|\bissues?\b|\btickets?\b)"
)
SERIAL = r"\bserial\w*"
RERUN = r"\bre-?run\w*"
PARALLEL_UNSAFE = r"\bparallel[- ]unsafe\b"
REPORTED = r"\breport\w*|\bsummary\b|\bnam(e|es|ed|ing)\b|\blist\w*"
NOT_A_STOP = (
    r"\b(not|never|no|nor|without)\b(\s+\w+){0,3}\s+(stop\w*|block\w*|halt\w*)"
    r"|n't\s+(stop\w*|block\w*|halt\w*)"
)


def test_a_red_full_run_opens_no_pull_request(promotion_sentences, unit_matches):
    assert unit_matches(promotion_sentences, RED, NO_PULL_REQUEST), (
        "release.md does not say a red full run opens no pull request"
    )


def test_a_red_full_run_lists_each_failure_with_a_diagnose_line(promotion_units, unit_matches):
    assert unit_matches(promotion_units, DIAGNOSE_LINE, EACH, FAILURE), (
        "release.md does not list each failing test with a `/diagnose <test id>` line"
    )


def test_a_red_full_run_files_nothing(promotion_sentences, unit_matches):
    assert unit_matches(promotion_sentences, RED_OR_FAILURE, NOT_FILED), (
        "release.md does not say nothing is filed for a red full run"
    )


def test_the_full_run_failures_get_a_serial_rerun_before_red(full_run_units, unit_matches):
    assert unit_matches(full_run_units, SERIAL, RERUN, FAILURE), (
        "release.md's full run section gives the full run's failures no serial rerun"
    )


def test_a_test_green_only_on_the_serial_rerun_is_reported_parallel_unsafe(promotion_units, unit_matches):
    assert unit_matches(promotion_units, PARALLEL_UNSAFE, SERIAL, REPORTED), (
        "release.md does not report a test green only on the serial rerun as parallel-unsafe"
    )


def test_a_parallel_unsafe_test_does_not_stop_the_promotion(promotion_sentences, unit_matches):
    assert unit_matches(promotion_sentences, PARALLEL_UNSAFE, NOT_A_STOP), (
        "release.md does not say a parallel-unsafe test is not a stop"
    )
