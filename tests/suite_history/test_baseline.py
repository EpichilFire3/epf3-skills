"""The baseline of a full run: the latest earlier line with the same worker count on an ancestor.

Seam: `suite-history.py record` (ledger, Bundle, Signatures) and the one report line it prints,
run inside a throwaway repository whose commits give the ancestry.

Spec test-time-budget, Behaviour 13: the baseline is the latest earlier line in the suite history
with the same worker count whose sha is an ancestor of the tree under test; a serial and a parallel
run are never compared, and the report then says `no baseline`. Failure 25: no such line, the report
says `no baseline` and still shows the test count. Failure 26: no history yet, the first run reports
`no baseline`. Failure 27: a line written by a sibling ticket on its own branch is never the other's
baseline. Ticket TTB-04 criteria 2 (the baseline half), 3, 4 and 5.
"""

import re

NO_BASELINE = "no baseline"

PYTEST_12_IN_2457 = "12 passed in 2457.00s (0:40:57)\n"
PYTEST_12_IN_2750 = "12 passed in 2750.00s (0:45:50)\n"
PYTEST_12_IN_700 = "12 passed in 700.00s (0:11:40)\n"
PYTEST_37_IN_2457 = "37 passed in 2457.00s (0:40:57)\n"


def test_first_full_run_reports_no_baseline(repo, commit, run_record):
    sha = commit(repo, "tree under test")

    done = run_record(repo, ticket="143", sha=sha, workers="1", summary=PYTEST_12_IN_2457)

    assert NO_BASELINE in done.stdout


def test_no_baseline_report_still_shows_the_test_count(repo, commit, run_record):
    sha = commit(repo, "tree under test")

    done = run_record(repo, ticket="143", sha=sha, workers="1", summary=PYTEST_37_IN_2457)

    assert re.search(r"\b37\b", done.stdout.replace(sha, "")), (
        f"the report line does not show the test count 37: {done.stdout!r}"
    )


def test_run_at_another_worker_count_than_its_ancestor_reports_no_baseline(
    repo, commit, run_record, record_earlier
):
    earlier = commit(repo, "earlier tree")
    record_earlier(repo, ticket="141", sha=earlier, workers="1", summary=PYTEST_12_IN_2457)
    later = commit(repo, "tree under test")

    done = run_record(repo, ticket="143", sha=later, workers="4", summary=PYTEST_12_IN_700)

    assert NO_BASELINE in done.stdout


def test_run_with_an_ancestor_line_at_the_same_worker_count_has_a_baseline(
    repo, commit, run_record, record_earlier
):
    earlier = commit(repo, "earlier tree")
    record_earlier(repo, ticket="141", sha=earlier, workers="1", summary=PYTEST_12_IN_2457)
    later = commit(repo, "tree under test")

    done = run_record(repo, ticket="143", sha=later, workers="1", summary=PYTEST_12_IN_2750)

    assert (done.returncode, NO_BASELINE in done.stdout) == (0, False), done.stdout


def test_line_written_on_a_sibling_branch_is_not_a_baseline(
    repo, commit, worktree, run_record, record_earlier
):
    base = commit(repo, "base")
    first_sibling = worktree(repo, "ticket-141", base)
    second_sibling = worktree(repo, "ticket-143", base)
    first_tree = commit(first_sibling, "first sibling's tree")
    second_tree = commit(second_sibling, "second sibling's tree")
    record_earlier(first_sibling, ticket="141", sha=first_tree, workers="1", summary=PYTEST_12_IN_2457)

    done = run_record(second_sibling, ticket="143", sha=second_tree, workers="1", summary=PYTEST_12_IN_2750)

    assert NO_BASELINE in done.stdout
