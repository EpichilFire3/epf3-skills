"""The hygiene check's run inside run-tests' test-unslop pass checks the cited item is covered.

Spec dispatch-binding-and-test-edits; ticket DBT-02, acceptance criteria 7 and 8.

- Behaviour 17: run inside the test-unslop pass, "the hygiene check also checks that the cited item
  is one the ticket covers. A skip citing an item the ticket does not cover is reported as a hygiene
  finding, exactly as an unlicensed skip is."
- Behaviour 18: both runs treat every skip form as a skip, under the same licence rule.
- Behaviour 16: without the ticket, a run checks the form only.

The bundle names the run: `check-test-hygiene.py --covers "<the ticket's Covers text>" <file>...`;
without `--covers` the check reads the licence's form only. A run with findings exits 1 and an output
line names the test file and the line number; a run without exits 0. Each sample holds one skip and
nothing else the check reports.

The Covers text given is a ticket's Covers line: Behaviour 12 and 13 and Failure 27 are covered.
Behaviour 17 is not. Behaviour 130 is not either, though a covered item's text is its prefix.
"""

import pytest

COVERS = "Behaviour 12, 13, Failure 27. Spec `.epf3/spec/sample.md`."
UNLICENSED = "needs the git history"
CITES_COVERED = "needs the git history (Behaviour 13)"
CITES_UNCOVERED = "needs the git history (Behaviour 17)"

COVERED = [
    pytest.param("marker_skip.py.txt", CITES_COVERED, id="marker"),
    pytest.param("marker_skipif.py.txt", CITES_COVERED, id="conditional_marker"),
    pytest.param("pytest_call.py.txt", CITES_COVERED, id="pytest_call"),
    pytest.param("missing_import.py.txt", CITES_COVERED, id="missing_import"),
    pytest.param("testcase_own_call.py.txt", CITES_COVERED, id="test_case_own_call"),
    pytest.param("bare_imported_call.py.txt", CITES_COVERED, id="bare_imported_call"),
    pytest.param("js_skip_method.test.ts.txt", CITES_COVERED, id="js_skip_method"),
    pytest.param("marker_skip.py.txt", "needs the git history (Failure 27)", id="marker_citing_a_failure_item"),
]

# (template in fixtures/, reason, line of the skip in the sample)
UNCOVERED = [
    pytest.param("marker_skip.py.txt", CITES_UNCOVERED, 4, id="marker"),
    pytest.param("marker_skipif.py.txt", CITES_UNCOVERED, 6, id="conditional_marker"),
    pytest.param("pytest_call.py.txt", CITES_UNCOVERED, 5, id="pytest_call"),
    pytest.param("missing_import.py.txt", CITES_UNCOVERED, 3, id="missing_import"),
    pytest.param("testcase_own_call.py.txt", CITES_UNCOVERED, 6, id="test_case_own_call"),
    pytest.param("bare_imported_call.py.txt", CITES_UNCOVERED, 5, id="bare_imported_call"),
    pytest.param("js_skip_method.test.ts.txt", CITES_UNCOVERED, 1, id="js_skip_method"),
    pytest.param(
        "marker_skip.py.txt", "needs the git history (Behaviour 130)", 4, id="marker_citing_a_longer_number"
    ),
]

WITHOUT_A_LICENCE = [
    pytest.param("marker_skip.py.txt", UNLICENSED, id="marker"),
    pytest.param("marker_skipif.py.txt", UNLICENSED, id="conditional_marker"),
    pytest.param("pytest_call.py.txt", UNLICENSED, id="pytest_call"),
    pytest.param("js_skip_method.test.ts.txt", UNLICENSED, id="js_skip_method"),
    pytest.param("missing_import.py.txt", UNLICENSED, id="missing_import"),
    pytest.param("testcase_own_call.py.txt", UNLICENSED, id="test_case_own_call"),
    pytest.param("bare_imported_call.py.txt", UNLICENSED, id="bare_imported_call"),
    pytest.param("js_conditional.test.ts.txt", UNLICENSED, id="js_conditional"),
    pytest.param("marker_bare.py.txt", "", id="bare_marker_no_reason"),
]


@pytest.mark.parametrize("template, reason", COVERED)
def test_covers_run_passes_a_skip_citing_an_item_the_ticket_covers(
    covers_run, sample_with, template, reason
):
    sample = sample_with(template, reason)

    result = covers_run(sample, COVERS)

    assert result.returncode == 0, f"stdout {result.stdout!r}, stderr {result.stderr!r}"


@pytest.mark.parametrize("template, reason, line", UNCOVERED)
def test_covers_run_reports_a_skip_citing_an_item_the_ticket_does_not_cover(
    covers_run, sample_with, template, reason, line
):
    sample = sample_with(template, reason)

    result = covers_run(sample, COVERS)

    assert result.returncode == 1, f"stdout {result.stdout!r}, stderr {result.stderr!r}"


@pytest.mark.parametrize("template, reason, line", UNCOVERED)
def test_covers_run_names_the_line_of_a_skip_citing_an_uncovered_item(
    covers_run, flagged_lines, sample_with, template, reason, line
):
    sample = sample_with(template, reason)

    result = covers_run(sample, COVERS)

    text = result.stdout + result.stderr
    assert flagged_lines(text, sample, {line}) == {line}, text


@pytest.mark.parametrize("template, reason", WITHOUT_A_LICENCE)
def test_covers_run_reports_an_unlicensed_skip_as_a_finding(
    covers_run, sample_with, template, reason
):
    sample = sample_with(template, reason)

    result = covers_run(sample, COVERS)

    assert result.returncode == 1, f"stdout {result.stdout!r}, stderr {result.stderr!r}"


def test_command_run_without_covers_passes_a_right_form_citation(sensor, sample_with):
    sample = sample_with("marker_skip.py.txt", CITES_UNCOVERED)

    result = sensor(sample)

    assert result.returncode == 0, f"stdout {result.stdout!r}, stderr {result.stderr!r}"


def test_command_run_without_covers_reports_an_unlicensed_skip_as_a_finding(sensor, sample_with):
    sample = sample_with("marker_skip.py.txt", UNLICENSED)

    result = sensor(sample)

    assert result.returncode == 1, f"stdout {result.stdout!r}, stderr {result.stderr!r}"
