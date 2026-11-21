"""The serial rerun at its two edges: a parallel run with no failures, and a rerun that crashes.

Expected values come from spec test-time-budget, Behaviour 8 ("When a parallel full run has failures,
run-tests reruns only the failing tests, serially") and the epic orchestrator's ruling for ticket
TTB-03: "read rule 8 as: a parallel run with zero failures has no rerun; a rerun that itself crashes
is an ordinary failure."

The seam is skills/run-tests/SKILL.md and skills/ship/SKILL.md, read sentence by sentence across both
files: the ruling lets either file state each reading.
"""

RERUN = r"\bre-?run\w*"
ZERO_FAILURES = (
    r"\b(zero|no)\s+failures?\b"
    r"|\bwithout\s+(any\s+)?failures?\b"
    r"|\bnothing\s+fail\w*"
    r"|\bno\s+tests?\s+fail\w*"
)
NO_RERUN = (
    r"\bno\s+(serial\s+)?re-?run\b"
    r"|\b(not|never)\s+(be\s+)?re-?run\w*"
    r"|\bnothing\s+(to\s+|is\s+)?(be\s+)?re-?run\w*"
    r"|\bskip\w*\s+the\s+(serial\s+)?re-?run\b"
)
CRASH = r"\bcrash\w*"
ORDINARY_FAILURE = (
    r"\bordinary\s+failure"
    r"|\btriag\w*"
    r"|\bred\b"
    r"|\b(as|is|are|counts?)\s+(as\s+)?(an?\s+|the\s+)?(real\s+|plain\s+)?failures?\b"
    r"|\bnot\s+green\b"
    r"|\bfail\w*\s+the\s+(suite|run)\b"
)


def test_a_parallel_run_with_zero_failures_has_no_rerun(skill_sentences, unit_matches):
    assert unit_matches(skill_sentences, ZERO_FAILURES, NO_RERUN), (
        "neither run-tests nor ship says a parallel run with zero failures has no rerun"
    )


def test_a_serial_rerun_that_crashes_is_an_ordinary_failure(skill_sentences, unit_matches):
    # The ruling's reading, in either skill's words: a crashing rerun is a failure (the suite is red,
    # the ordinary failure path), not a parallel-unsafe test. No literal vocabulary is required.
    assert unit_matches(skill_sentences, RERUN, CRASH, ORDINARY_FAILURE), (
        "neither run-tests nor ship says a serial rerun that itself crashes is an ordinary failure"
        " (the suite red, the ordinary failure path)"
    )
