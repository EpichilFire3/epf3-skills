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
    run_tests_process, run_step, sentence_matches, existing_status
):
    # F31 fixes a behaviour, not a wording: a cited test runs in the focused run, a red focused run
    # is the round's failing set, and nothing in Process excludes or excuses a cited test.
    cited = rf"\bcite[ds]?\b|{existing_status}"
    exclusion = r"\b(exclud\w*|skip\w*|ignor\w*|exempt\w*|excus\w*|waiv\w*)\b"
    no_negation = r"^(?!.*(\bnot\b|\bnever\b|\bno\b|n't))"

    assert sentence_matches(run_step, cited), (
        "the Run step does not put the cited `existing` tests in the focused run"
    )
    assert sentence_matches(run_tests_process, r"\b(fail\w*|red)\b", r"\b(focused|run)\b"), (
        "run-tests Process does not make a red focused run the round's failing set"
    )
    assert not sentence_matches(run_tests_process, cited, exclusion, no_negation), (
        "run-tests Process excludes or excuses a cited `existing` test, so it would not fail "
        "like any other test of the ticket"
    )
