"""The hygiene check's Stop-hook run reads a skip licence by its form only.

Spec dispatch-binding-and-test-edits; ticket DBT-02, acceptance criteria 6 and 8.

- Behaviour 15: "The test-author may write a test skip whose reason names a spec item (a skip
  licence). A skip without one is refused, as today."
- Behaviour 16: the Stop-hook run "accepts a skip only when its reason cites a spec item in the form
  the ticket's covered-items list uses; it checks the form only".
- Failure 28: "A skip whose reason cites an item in the right form passes the hygiene check's
  Stop-hook run even when the ticket does not cover that item". The accepted citations here are
  items no ticket in this run is given (Behaviour 17; Failure 27, 28).
- Behaviour 18: every skip form counts, today's marker and call forms plus skipping on a missing
  import, a test case's own skip call, a bare imported skip call and a conditional skip on a
  JavaScript test.

The script's docstring gives the form: "cites a spec item in the form of a ticket's Covers line
(`Behaviour 15`, `Failure 27, 28`)", the reason being "the arguments of the skip call". Each sample
holds one skip and nothing else the check reports. The reason of a conditional JavaScript skip is
left out of the licensed table (ledger, ambiguous row).
"""

import pytest

UNLICENSED = "needs the git history"

# (template in fixtures/, reason): a reason citing an item in the Covers form.
LICENSED = [
    pytest.param("marker_skip.py.txt", "needs the git history (Behaviour 17)", id="marker"),
    pytest.param(
        "marker_skipif.py.txt", "needs the git history (Behaviour 17)", id="conditional_marker"
    ),
    pytest.param("pytest_call.py.txt", "needs the git history (Behaviour 17)", id="pytest_call"),
    pytest.param(
        "missing_import.py.txt", "needs the git history (Behaviour 17)", id="missing_import"
    ),
    pytest.param(
        "testcase_own_call.py.txt", "needs the git history (Behaviour 17)", id="test_case_own_call"
    ),
    pytest.param(
        "bare_imported_call.py.txt", "needs the git history (Behaviour 17)", id="bare_imported_call"
    ),
    pytest.param(
        "js_skip_method.test.ts.txt", "needs the git history (Behaviour 17)", id="js_skip_method"
    ),
    pytest.param(
        "marker_skip.py.txt", "needs the git history (Failure 27, 28)", id="marker_citing_an_item_list"
    ),
]

# (template in fixtures/, reason, line of the skip in the sample)
WITHOUT_A_CITATION = [
    pytest.param("marker_skip.py.txt", UNLICENSED, 4, id="marker"),
    pytest.param("marker_skipif.py.txt", UNLICENSED, 6, id="conditional_marker"),
    pytest.param("pytest_call.py.txt", UNLICENSED, 5, id="pytest_call"),
    pytest.param("js_skip_method.test.ts.txt", UNLICENSED, 1, id="js_skip_method"),
    pytest.param("missing_import.py.txt", UNLICENSED, 3, id="missing_import"),
    pytest.param("testcase_own_call.py.txt", UNLICENSED, 6, id="test_case_own_call"),
    pytest.param("bare_imported_call.py.txt", UNLICENSED, 5, id="bare_imported_call"),
    pytest.param("js_conditional.test.ts.txt", UNLICENSED, 1, id="js_conditional"),
    pytest.param("marker_bare.py.txt", "", 4, id="bare_marker_no_reason"),
    pytest.param(
        "marker_skip.py.txt",
        "needs the git history, see the Behaviour section",
        4,
        id="section_word_without_a_number",
    ),
]


@pytest.mark.parametrize("template, reason", LICENSED)
def test_stop_check_allows_a_skip_whose_reason_cites_a_spec_item(
    stop_check, stop_verdict, sample_with, template, reason
):
    sample = sample_with(template, reason)

    result = stop_check(sample)

    decision, _reason = stop_verdict(result)
    assert (result.returncode, decision) == (0, "allow"), (
        f"stdout {result.stdout!r}, stderr {result.stderr!r}"
    )


@pytest.mark.parametrize("template, reason, line", WITHOUT_A_CITATION)
def test_stop_check_refuses_a_skip_without_a_spec_item_citation(
    stop_check, stop_verdict, sample_with, template, reason, line
):
    sample = sample_with(template, reason)

    result = stop_check(sample)

    decision, _reason = stop_verdict(result)
    assert decision == "block", (
        f"exit {result.returncode}, stdout {result.stdout!r}, stderr {result.stderr!r}"
    )


@pytest.mark.parametrize("template, reason, line", WITHOUT_A_CITATION)
def test_stop_check_names_the_line_of_an_unlicensed_skip(
    stop_check, stop_verdict, flagged_lines, sample_with, template, reason, line
):
    sample = sample_with(template, reason)

    result = stop_check(sample)

    _decision, block_reason = stop_verdict(result)
    assert flagged_lines(block_reason, sample, {line}) == {line}, (
        f"exit {result.returncode}, stdout {result.stdout!r}, stderr {result.stderr!r}"
    )
