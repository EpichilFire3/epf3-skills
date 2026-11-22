"""A history written before runs carried a tree: its six-field lines still give baselines, and lookups read past them.

Seams: `suite-history.py record` (with and without `--kind`), `result` and `covers` (ledger, Bundle,
Signatures), run inside a throwaway repository whose history file holds lines written as the old
script wrote them: date, ticket, sha, test count, workers, wall seconds (ledger, Ruling 1).

Ticket RR-01 (#151) criterion 6: given a history written before this change, when it is read, old
lines still give baselines and Suite lines as today. The bundle's signature: the baseline of a run is
the latest earlier line with the same worker count and run kind (a line without one is a full run)
whose sha is an ancestor of the sha under test; load_rows reads lines of six fields (old) or ten; both
lookups only ever print and exit 0. Spec rerun-radius, Behaviour 22: every recorded result carries the
tree hash, the run kind and the outcome, so an old line is no recorded result (ledger, Ruling 2). The
growth flag shows when wall time grew more than 10% over the baseline (spec test-time-budget,
Behaviour 13): 2,457 s to 2,750 s is 11.9% over.
"""

import pytest

NO_BASELINE = "no baseline"
GROWTH_FLAG = "growth flag"

PYTEST_12_IN_2750 = "12 passed in 2750.00s (0:45:50)\n"

SOURCE = {"src/app.py": "def total(rows):\n    return sum(rows)\n"}
SOURCE_CHANGE = {"src/app.py": "def total(rows):\n    return sum(rows) + 0\n"}


def old_line(sha):
    """A history line as the script wrote it before this change: 12 tests, 1 worker, 2,457 s."""
    return f"2026-11-20\t141\t{sha}\t12\t1\t2457\n"


def test_old_line_is_the_baseline_of_a_run_recorded_without_a_kind(
    repo, write_commit, history_of, run_record
):
    earlier = write_commit(repo, SOURCE, "earlier tree")
    history_of(repo).write_text(old_line(earlier), encoding="utf-8")
    later = write_commit(repo, SOURCE_CHANGE, "tree under test")

    done = run_record(repo, ticket="151", sha=later, workers="1", summary=PYTEST_12_IN_2750)

    assert (done.returncode, NO_BASELINE in done.stdout, GROWTH_FLAG in done.stdout) == (0, False, True), done.stdout


def test_old_line_is_the_baseline_of_a_full_run(repo, write_commit, history_of, record_kind_run):
    earlier = write_commit(repo, SOURCE, "earlier tree")
    history_of(repo).write_text(old_line(earlier), encoding="utf-8")
    later = write_commit(repo, SOURCE_CHANGE, "tree under test")

    done = record_kind_run(repo, sha=later, kind="full", outcome="green", summary=PYTEST_12_IN_2750)

    assert (done.returncode, NO_BASELINE in done.stdout, GROWTH_FLAG in done.stdout) == (0, False, True), done.stdout


@pytest.mark.parametrize(
    ("kind", "selection"),
    [
        pytest.param("wide", None, id="wide"),
        pytest.param("radius", "tests/test_app.py", id="radius"),
    ],
)
def test_old_line_is_not_the_baseline_of_a_wide_or_radius_run(
    kind, selection, repo, write_commit, history_of, record_kind_run
):
    earlier = write_commit(repo, SOURCE, "earlier tree")
    history_of(repo).write_text(old_line(earlier), encoding="utf-8")
    later = write_commit(repo, SOURCE_CHANGE, "tree under test")

    done = record_kind_run(repo, sha=later, kind=kind, outcome="green", selection=selection, summary=PYTEST_12_IN_2750)

    assert NO_BASELINE in done.stdout, done.stdout


def test_result_over_a_history_of_old_lines_answers_none(repo, write_commit, history_of, run_history):
    sha = write_commit(repo, SOURCE, "tree under test")
    history_of(repo).write_text(old_line(sha), encoding="utf-8")

    done = run_history(repo, "result", "--kind", "full")

    assert (done.returncode, done.stdout.splitlines()) == (0, ["none"])


def test_covers_over_a_history_of_old_lines_answers_no(repo, write_commit, history_of, run_history):
    sha = write_commit(repo, SOURCE, "tree under test")
    history_of(repo).write_text(old_line(sha), encoding="utf-8")

    done = run_history(repo, "covers", "--kind", "full")

    assert (done.returncode, done.stdout.splitlines()) == (0, ["no"])


def test_result_finds_a_recorded_run_among_old_lines(
    repo, write_commit, history_of, record_kind_earlier, run_history, ten_field_line
):
    earlier = write_commit(repo, SOURCE, "earlier tree")
    sha = write_commit(repo, SOURCE_CHANGE, "tree under test")
    history_of(repo).write_text(old_line(earlier) + old_line(sha), encoding="utf-8")
    record_kind_earlier(repo, sha=sha, kind="wide", outcome="green")

    done = run_history(repo, "result", "--kind", "wide")

    assert (done.returncode, done.stdout.splitlines()) == (0, [f"green  {ten_field_line(repo, sha)}"])
