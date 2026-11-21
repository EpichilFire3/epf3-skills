"""Every full run appends one line with six fields to the per-repo suite history.

Seam: `suite-history.py record` (ledger, Bundle, Signatures), run inside a throwaway repository.

Spec test-time-budget, Behaviour 12: one line per full run with date, ticket number, the commit sha
of the tree under test, test count, workers, and wall time in seconds, the wall time read from the
runner's own summary line (pytest's `in <seconds>s`, jest's `Time:`). Failure 26: with no history
yet, the first full run creates it with its own line. Technical constraint: the history is per repo
and not committed; the bundle places it at `<git common dir>/epf3-suite-history.tsv`, shared by the
repo's worktrees. Ticket TTB-04 criteria 1 and 4.
"""

import pytest

# The date the conftest's run_record passes with --date.
DATE = "2026-11-21"

# pytest -q prints its summary as `<n> passed in <s>s`, with `(h:mm:ss)` after a run over a minute.
PYTEST_12_IN_2457 = "............                                             [100%]\n12 passed in 2457.00s (0:40:57)\n"

# jest's closing summary: suites, tests, snapshots, then `Time:`. The test count is 12 tests, not 3 suites.
JEST_12_IN_2457 = (
    "Test Suites: 3 passed, 3 total\n"
    "Tests:       12 passed, 12 total\n"
    "Snapshots:   0 total\n"
    "Time:        2457 s\n"
    "Ran all test suites.\n"
)

SUMMARIES = [
    pytest.param(PYTEST_12_IN_2457, id="pytest-summary"),
    pytest.param(JEST_12_IN_2457, id="jest-summary"),
]


@pytest.mark.parametrize("summary", SUMMARIES)
def test_full_run_appends_one_line_with_its_six_fields(
    summary, repo, commit, history_of, run_record, history_rows_for
):
    sha = commit(repo, "tree under test")
    history = history_of(repo)
    assert not history.exists(), "the arrangement needs a repository with no suite history yet"

    run_record(repo, ticket="143", sha=sha, workers="1", summary=summary)

    assert history_rows_for(history, sha) == [(DATE, "143", sha, 12, 1, 2457)]


def test_history_sits_in_the_git_common_dir_shared_by_worktrees(
    repo, commit, worktree, run_record, history_rows_for
):
    base = commit(repo, "base")
    linked = worktree(repo, "ticket-143", base)

    run_record(linked, ticket="143", sha=base, workers="1", summary=PYTEST_12_IN_2457)

    assert history_rows_for(repo / ".git" / "epf3-suite-history.tsv", base) ==[(DATE, "143", base, 12, 1, 2457)]


def test_recording_a_run_leaves_nothing_to_commit(repo, commit, git, run_record):
    sha = commit(repo, "tree under test")

    run_record(repo, ticket="143", sha=sha, workers="1", summary=PYTEST_12_IN_2457)

    assert git(repo, "status", "--porcelain", "--untracked-files=all") == ""
