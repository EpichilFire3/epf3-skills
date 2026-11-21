"""Tests cited on `existing` rows run in the ticket's focused run and fail like its own tests.

Expected values come from spec test-time-budget, Behaviour 20 and Failure 31, data flow "Focused run
to new-test time" step 1 and "Test author's matrix" step 4, and ticket TTB-06 criterion 4. run-tests
reads the matrix and adds the tests cited on `existing` rows to the focused run, so the criterion is
checked in this ticket's rounds. A cited test that fails in the focused run fails like any other test
of the ticket; the author's citation does not excuse it.
"""


def test_run_step_adds_the_tests_cited_on_existing_rows(run_step, sentence_matches, existing_status):
    assert run_step, "run-tests Process has no step titled Run"
    assert sentence_matches(run_step, existing_status, r"\b(cited|cites|cite|matrix|ledger)\b"), (
        "the Run step does not add the tests cited on `existing` rows to the focused run"
    )


def test_a_failing_cited_test_fails_like_any_test_of_the_ticket(
    run_tests_process, sentence_matches
):
    like_any_other = r"\b(like|as) any\b|\bany other\b|\bsame (way|as)\b|\bexcus"

    assert sentence_matches(
        run_tests_process, r"\b(cited|existing)\b", r"\bfail", like_any_other
    ), "run-tests Process does not say a failing cited test fails like any test of the ticket"
