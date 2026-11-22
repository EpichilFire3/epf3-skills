"""A run recorded with a kind carries its tree hash, run kind, selection and outcome.

Seam: `suite-history.py record --kind radius|wide|full --outcome green|red [--selection TESTS]`
(ledger, Bundle, Signatures), run inside a throwaway repository.

Spec rerun-radius, Behaviour 22: every recorded result carries the tree hash, the run kind (radius,
wide or full), the selection for a radius run, and the outcome. The bundle's signature: with `--kind`
and `--outcome` the line also carries the tree hash of the sha, the run kind, the selection (a radius
run's tests, sorted, `-` for none) and the outcome; Row.line: ten fields when the run carries a tree,
kind and outcome. Ticket RR-01 (#151).
"""

import pytest

SOURCE = {"src/app.py": "def total(rows):\n    return sum(rows)\n"}


@pytest.mark.parametrize(
    ("kind", "outcome", "selection", "recorded_selection"),
    [
        pytest.param("wide", "green", None, "-", id="wide-green"),
        pytest.param("full", "red", None, "-", id="full-red"),
        pytest.param("radius", "red", "tests/unit/test_parse.py", "tests/unit/test_parse.py", id="radius-red-one-test"),
        pytest.param("radius", "green", None, "-", id="radius-green-no-selection"),
    ],
)
def test_run_recorded_with_a_kind_appends_one_line_carrying_tree_kind_selection_and_outcome(
    kind, outcome, selection, recorded_selection, repo, git, write_commit, history_of, record_kind_run
):
    sha = write_commit(repo, SOURCE, "tree under test")
    tree = git(repo, "rev-parse", f"{sha}^{{tree}}")

    record_kind_run(repo, sha=sha, kind=kind, outcome=outcome, selection=selection)

    rows = [line.split("\t") for line in history_of(repo).read_text(encoding="utf-8").splitlines() if sha in line]
    assert [(len(fields), fields[2], *fields[6:]) for fields in rows] == [
        (10, sha, tree, kind, recorded_selection, outcome)
    ]


@pytest.mark.parametrize(
    ("kind", "outcome"),
    [
        pytest.param("slow", "green", id="kind-that-does-not-exist"),
        pytest.param("Wide", "green", id="kind-in-the-wrong-case"),
        pytest.param("wide", "amber", id="outcome-that-does-not-exist"),
    ],
)
def test_record_rejects_a_run_kind_or_outcome_outside_the_named_values(
    kind, outcome, repo, write_commit, history_of, record_kind_run
):
    sha = write_commit(repo, SOURCE, "tree under test")

    done = record_kind_run(repo, sha=sha, kind=kind, outcome=outcome)

    assert (done.returncode, history_of(repo).exists()) == (2, False), done.stderr
