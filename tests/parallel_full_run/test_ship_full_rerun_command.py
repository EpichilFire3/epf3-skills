"""Ship's full reruns after a fix wave use run-tests' full command, parallel under the same conditions.

Expected values come from spec test-time-budget, Behaviour 7, data flow "Full run in ship after a
fix wave" step 2, and ticket TTB-02 criterion 5. ship's own full runs (the reruns after a fix wave)
use the same full command as run-tests, so they are parallel under the same conditions.

The seam is the Process section of skills/ship/SKILL.md, read sentence by sentence because the
bundle does not name the step that reruns the full suite.
"""

FULL = r"\bfull\b"
RUN_TESTS_COMMAND = (r"\brun-tests\b", r"\b(same|command)\b")
PARALLEL_CONDITION = r"\bparallel\w*|\bxdist\b|\bplugin\b|EPF3_SLOTS|--slots"


def test_ship_reruns_the_full_suite_with_the_run_tests_full_command(ship_process_text, sentence_matches):
    assert sentence_matches(ship_process_text, FULL, *RUN_TESTS_COMMAND), (
        "ship Process does not rerun the full suite with the same full command as run-tests"
    )


def test_ship_full_rerun_goes_parallel_under_the_same_conditions(ship_process_text, sentence_matches):
    assert sentence_matches(ship_process_text, FULL, PARALLEL_CONDITION), (
        "ship Process does not make its full rerun parallel under run-tests' conditions"
    )
