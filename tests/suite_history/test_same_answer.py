"""The same history and the same run give the same answer, every time the script runs.

Seam: `suite-history.py record` (ledger, Bundle, Signatures), run twice with the same arguments.

Spec test-time-budget, Behaviour 14: the append, the baseline lookup and the growth decision are a
deterministic script, so the same history gives the same answer on every run. The bundle's
signature: running it twice with the same arguments appends once and prints the same line. Ticket
TTB-04 criterion 6. The seam is invoked twice in one test because the criterion is about two runs.
"""

PYTEST_12_IN_2457 = "12 passed in 2457.00s (0:40:57)\n"
PYTEST_14_IN_2750 = "14 passed in 2750.00s (0:45:50)\n"


def test_same_run_recorded_twice_prints_the_same_line(repo, commit, run_record, record_earlier):
    earlier = commit(repo, "earlier tree")
    record_earlier(repo, ticket="141", sha=earlier, workers="1", summary=PYTEST_12_IN_2457)
    later = commit(repo, "tree under test")
    first = run_record(repo, ticket="143", sha=later, workers="1", summary=PYTEST_14_IN_2750)

    second = run_record(repo, ticket="143", sha=later, workers="1", summary=PYTEST_14_IN_2750)

    assert (second.returncode, second.stdout) == (0, first.stdout)


def test_same_run_recorded_twice_leaves_one_line(repo, commit, history_of, run_record, history_rows_for):
    sha = commit(repo, "tree under test")
    run_record(repo, ticket="143", sha=sha, workers="1", summary=PYTEST_12_IN_2457)

    run_record(repo, ticket="143", sha=sha, workers="1", summary=PYTEST_12_IN_2457)

    assert history_rows_for(history_of(repo), sha) == [("2026-11-21", "143", sha, 12, 1, 2457)]
