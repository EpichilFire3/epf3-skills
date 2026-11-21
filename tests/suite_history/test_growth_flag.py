"""The growth flag: shown when wall time grew more than 10% over the baseline, never otherwise.

Seam: `suite-history.py record` (ledger, Bundle, Signatures), its exit status and the one `Suite`
line it prints. The flag's text is `growth flag` (ledger, Bundle, round 1: run-tests Process step
"Run", "prints one `Suite` line: the test count change or `no baseline`, and `growth flag` when wall
time grew more than 10% over the baseline").

Spec test-time-budget, Behaviour 13: the baseline is the latest earlier line with the same worker
count whose sha is an ancestor of the tree under test; the growth flag shows when wall time grew more
than 10% over the baseline's wall time. Its examples: a baseline of 2,457 s at 1 worker and a run of
2,750 s at 1 worker carries the growth flag (11.9% over); a baseline only at 1 worker and a run at 4
workers says `no baseline` and carries no growth flag. Failure 25: no baseline, no growth flag.
Failure 30: the flag never changes a run's outcome; the bundle's signature says the script exits 0 for
a readable summary. Ticket TTB-04 criteria 2, 3, 4 and 7.

Bounds hand-derived from "more than 10%": over 1,000 s, 1,100 s is exactly 10% and not flagged,
1,101 s is 10.1% and flagged. Wall times are whole seconds (ledger ruling on precision).
"""

import pytest

GROWTH_FLAG = "growth flag"

PYTEST_12_IN_2457 = "12 passed in 2457.00s (0:40:57)\n"
PYTEST_12_IN_2750 = "12 passed in 2750.00s (0:45:50)\n"


def test_run_with_growth_over_its_baseline_exits_0(repo, commit, run_record, record_earlier):
    earlier = commit(repo, "earlier tree")
    record_earlier(repo, ticket="141", sha=earlier, workers="1", summary=PYTEST_12_IN_2457)
    later = commit(repo, "tree under test")

    done = run_record(repo, ticket="143", sha=later, workers="1", summary=PYTEST_12_IN_2750)

    assert done.returncode == 0, done.stderr


@pytest.mark.parametrize(
    ("baseline_summary", "run_summary", "flagged"),
    [
        pytest.param(
            "12 passed in 2457.00s (0:40:57)\n",
            "12 passed in 2750.00s (0:45:50)\n",
            True,
            id="2457s-to-2750s-is-11.9pct-over",
        ),
        pytest.param(
            "12 passed in 1000.00s (0:16:40)\n",
            "12 passed in 1101.00s (0:18:21)\n",
            True,
            id="1000s-to-1101s-is-10.1pct-over",
        ),
        pytest.param(
            "12 passed in 1000.00s (0:16:40)\n",
            "12 passed in 1100.00s (0:18:20)\n",
            False,
            id="1000s-to-1100s-is-exactly-10pct",
        ),
        pytest.param(
            "12 passed in 1000.00s (0:16:40)\n",
            "12 passed in 1000.00s (0:16:40)\n",
            False,
            id="1000s-to-1000s-is-unchanged",
        ),
        pytest.param(
            "12 passed in 1000.00s (0:16:40)\n",
            "12 passed in 900.00s (0:15:00)\n",
            False,
            id="1000s-to-900s-is-faster",
        ),
    ],
)
def test_growth_flag_shows_only_when_wall_time_grew_more_than_10_percent(
    repo, commit, run_record, record_earlier, baseline_summary, run_summary, flagged
):
    earlier = commit(repo, "earlier tree")
    record_earlier(repo, ticket="141", sha=earlier, workers="1", summary=baseline_summary)
    later = commit(repo, "tree under test")

    done = run_record(repo, ticket="143", sha=later, workers="1", summary=run_summary)

    assert (GROWTH_FLAG in done.stdout) == flagged, done.stdout


def test_run_at_another_worker_count_than_its_ancestor_shows_no_growth_flag(
    repo, commit, run_record, record_earlier
):
    earlier = commit(repo, "earlier tree")
    record_earlier(repo, ticket="141", sha=earlier, workers="1", summary=PYTEST_12_IN_2457)
    later = commit(repo, "tree under test")

    done = run_record(repo, ticket="143", sha=later, workers="4", summary=PYTEST_12_IN_2750)

    assert GROWTH_FLAG not in done.stdout, done.stdout


def test_first_full_run_shows_no_growth_flag(repo, commit, run_record):
    sha = commit(repo, "tree under test")

    done = run_record(repo, ticket="143", sha=sha, workers="1", summary=PYTEST_12_IN_2750)

    assert GROWTH_FLAG not in done.stdout, done.stdout


@pytest.mark.parametrize(
    ("older_summary", "latest_summary", "run_summary", "flagged"),
    [
        pytest.param(
            "12 passed in 2000.00s (0:33:20)\n",
            "12 passed in 1000.00s (0:16:40)\n",
            "12 passed in 1150.00s (0:19:10)\n",
            True,
            id="15pct-over-the-latest-line-and-under-the-older",
        ),
        pytest.param(
            "12 passed in 1000.00s (0:16:40)\n",
            "12 passed in 2000.00s (0:33:20)\n",
            "12 passed in 2150.00s (0:35:50)\n",
            False,
            id="7.5pct-over-the-latest-line-and-115pct-over-the-older",
        ),
    ],
)
def test_baseline_is_the_latest_of_two_ancestor_lines(
    repo, commit, run_record, record_earlier, older_summary, latest_summary, run_summary, flagged
):
    older = commit(repo, "older tree")
    record_earlier(repo, ticket="140", sha=older, workers="1", summary=older_summary, date="2026-11-19")
    latest = commit(repo, "latest earlier tree")
    record_earlier(repo, ticket="141", sha=latest, workers="1", summary=latest_summary, date="2026-11-20")
    under_test = commit(repo, "tree under test")

    done = run_record(repo, ticket="143", sha=under_test, workers="1", summary=run_summary)

    assert (GROWTH_FLAG in done.stdout) == flagged, done.stdout
