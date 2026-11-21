"""A full run whose summary cannot be read: an `unparsed` history line, `timing unparsed`, exit 0.

Seam: `suite-history.py record` (ledger, Bundle, Signatures), its exit status, the history line it
appends and the one `Suite` line it prints, run inside a throwaway repository.

Spec test-time-budget, Addendum 1. Behaviour 34: when a full run's summary line cannot be read, the
suite history line records both wall time and test count as `unparsed`, the report says `timing
unparsed` in place of the test count change and the growth flag, the run's outcome is unchanged, and
a line with `unparsed` wall time is never a baseline. Behaviour 35: a full run green only because its
failures were parallel-unsafe tests records the parallel run's wall time alone. Failure 37: a runner
that crashes before printing a summary falls under 34. Failure 38: every earlier line at the same
worker count `unparsed`, the report says `no baseline`. The bundle's signature: an unreadable summary
prints `Suite  timing unparsed`, the script exits 0 for a readable or unreadable summary, and the
same arguments twice append once. Ticket TTB-08 criteria 1 to 5 (the script side of 3 and 5).
"""

import pytest

# The date the conftest's run_record passes with --date.
DATE = "2026-11-21"

UNPARSED = "unparsed"
NO_BASELINE = "no baseline"
GROWTH_FLAG = "growth flag"
# The signature's line `Suite  timing unparsed`, whitespace collapsed (ledger, Ruling 5).
TIMING_UNPARSED_LINE = "Suite timing unparsed"

PYTEST_10_IN_1000 = "10 passed in 1000.00s (0:16:40)\n"
PYTEST_12_IN_1000 = "12 passed in 1000.00s (0:16:40)\n"
PYTEST_12_IN_1050 = "12 passed in 1050.00s (0:17:30)\n"
PYTEST_12_IN_1150 = "12 passed in 1150.00s (0:19:10)\n"
PYTEST_12_IN_2457 = "12 passed in 2457.00s (0:40:57)\n"
PYTEST_12_IN_2750 = "12 passed in 2750.00s (0:45:50)\n"

PYTEST_INTERNAL_ERROR = (
    "INTERNALERROR> Traceback (most recent call last):\n"
    'INTERNALERROR>   File "/usr/lib/python3.12/site-packages/_pytest/main.py", line 283, in wrap_session\n'
    "INTERNALERROR>     session.exitstatus = doit(config, session)\n"
    "INTERNALERROR> RuntimeError: worker crashed\n"
)

# Output of runs that ended before any summary line was printed.
UNREADABLE = [
    pytest.param("", id="no-output"),
    pytest.param("   \n\n", id="whitespace-only"),
    pytest.param("............F...                                         [ 40%]\n", id="killed-mid-run"),
    pytest.param(PYTEST_INTERNAL_ERROR, id="pytest-internal-error"),
    pytest.param(
        "Fatal Python error: Segmentation fault\n"
        "\n"
        "Current thread 0x00007f3a (most recent call first):\n"
        '  File "/repo/tests/test_a.py", line 3 in test_a\n',
        id="segfault",
    ),
    pytest.param(
        "Error: Cannot find module 'ts-jest'\n"
        "Require stack:\n"
        "- /repo/node_modules/jest-config/build/index.js\n",
        id="jest-crash",
    ),
]


@pytest.mark.parametrize("summary", UNREADABLE)
def test_unreadable_summary_appends_a_line_with_test_count_and_wall_time_unparsed(
    summary, repo, commit, history_of, run_record, history_rows_for
):
    sha = commit(repo, "tree under test")

    run_record(repo, ticket="147", sha=sha, workers="1", summary=summary)

    assert history_rows_for(history_of(repo), sha) == [(DATE, "147", sha, UNPARSED, 1, UNPARSED)]


@pytest.mark.parametrize("summary", UNREADABLE)
def test_unreadable_summary_prints_only_timing_unparsed_over_a_baseline(
    summary, repo, commit, run_record, record_earlier
):
    earlier = commit(repo, "earlier tree")
    record_earlier(repo, ticket="146", sha=earlier, workers="1", summary=PYTEST_10_IN_1000)
    later = commit(repo, "tree under test")

    done = run_record(repo, ticket="147", sha=later, workers="1", summary=summary)

    assert " ".join(done.stdout.split()) == TIMING_UNPARSED_LINE


def test_first_full_run_with_an_unreadable_summary_prints_only_timing_unparsed(repo, commit, run_record):
    sha = commit(repo, "tree under test")

    done = run_record(repo, ticket="147", sha=sha, workers="1", summary=PYTEST_INTERNAL_ERROR)

    assert " ".join(done.stdout.split()) == TIMING_UNPARSED_LINE


@pytest.mark.parametrize("summary", UNREADABLE)
def test_unreadable_summary_exits_0(summary, repo, commit, run_record):
    sha = commit(repo, "tree under test")

    done = run_record(repo, ticket="147", sha=sha, workers="1", summary=summary)

    assert done.returncode == 0, done.stderr


def test_unreadable_summary_recorded_twice_leaves_one_line(
    repo, commit, history_of, run_record, history_rows_for
):
    sha = commit(repo, "tree under test")
    run_record(repo, ticket="147", sha=sha, workers="1", summary=PYTEST_INTERNAL_ERROR)

    run_record(repo, ticket="147", sha=sha, workers="1", summary=PYTEST_INTERNAL_ERROR)

    assert history_rows_for(history_of(repo), sha) == [(DATE, "147", sha, UNPARSED, 1, UNPARSED)]


@pytest.mark.parametrize(
    ("earlier_runs", "workers"),
    [
        pytest.param([("1", PYTEST_INTERNAL_ERROR)], "1", id="one-unparsed-line"),
        pytest.param([("1", PYTEST_INTERNAL_ERROR), ("1", "")], "1", id="two-unparsed-lines"),
        pytest.param(
            [("1", PYTEST_12_IN_2457), ("4", PYTEST_INTERNAL_ERROR)],
            "4",
            id="unparsed-at-4-workers-readable-only-at-1",
        ),
    ],
)
def test_readable_run_after_only_unparsed_lines_reports_no_baseline(
    earlier_runs, workers, repo, commit, run_record, record_earlier
):
    for index, (earlier_workers, earlier_summary) in enumerate(earlier_runs):
        earlier = commit(repo, f"earlier tree {index}")
        record_earlier(
            repo,
            ticket=f"14{index}",
            sha=earlier,
            workers=earlier_workers,
            summary=earlier_summary,
            date=f"2026-11-1{index}",
        )
    later = commit(repo, "tree under test")

    done = run_record(repo, ticket="147", sha=later, workers=workers, summary=PYTEST_12_IN_2750)

    assert NO_BASELINE in done.stdout, done.stdout


def test_readable_run_after_only_unparsed_lines_shows_no_growth_flag(repo, commit, run_record, record_earlier):
    earlier = commit(repo, "earlier tree")
    record_earlier(repo, ticket="146", sha=earlier, workers="1", summary=PYTEST_INTERNAL_ERROR)
    later = commit(repo, "tree under test")

    done = run_record(repo, ticket="147", sha=later, workers="1", summary=PYTEST_12_IN_2750)

    assert GROWTH_FLAG not in done.stdout, done.stdout


@pytest.mark.parametrize(
    ("run_summary", "flagged"),
    [
        pytest.param(PYTEST_12_IN_1150, True, id="1150s-is-15pct-over-the-older-readable-1000s"),
        pytest.param(PYTEST_12_IN_1050, False, id="1050s-is-5pct-over-the-older-readable-1000s"),
    ],
)
def test_latest_unparsed_line_is_skipped_for_the_older_readable_baseline(
    run_summary, flagged, repo, commit, run_record, record_earlier
):
    older = commit(repo, "older readable tree")
    record_earlier(repo, ticket="145", sha=older, workers="1", summary=PYTEST_12_IN_1000, date="2026-11-19")
    latest = commit(repo, "latest unparsed tree")
    record_earlier(repo, ticket="146", sha=latest, workers="1", summary=PYTEST_INTERNAL_ERROR, date="2026-11-20")
    under_test = commit(repo, "tree under test")

    done = run_record(repo, ticket="147", sha=under_test, workers="1", summary=run_summary)

    assert (NO_BASELINE in done.stdout, GROWTH_FLAG in done.stdout) == (False, flagged), done.stdout


def test_parallel_run_with_failures_records_its_own_wall_time(
    repo, commit, history_of, run_record, history_rows_for
):
    sha = commit(repo, "tree under test")
    parallel_summary = (
        "FAILED tests/test_a.py::test_shared_port - OSError: [Errno 98] Address already in use\n"
        "FAILED tests/test_b.py::test_temp_dir - FileExistsError: /tmp/shared\n"
        "2 failed, 10 passed in 300.00s (0:05:00)\n"
    )

    run_record(repo, ticket="147", sha=sha, workers="4", summary=parallel_summary)

    assert history_rows_for(history_of(repo), sha) == [(DATE, "147", sha, 12, 4, 300)]
