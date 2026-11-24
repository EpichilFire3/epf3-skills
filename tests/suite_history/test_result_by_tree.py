"""The result recorded for a tree, a run kind and, for a radius run, a selection.

Seam: `suite-history.py result --kind K [--selection TESTS] [--at REV]` (ledger, Bundle, Signatures),
run inside a throwaway repository after `record --kind --outcome` arranged the history.

Spec rerun-radius, Behaviour 22: a stage reuses a result recorded for the same tree and the same kind
(and, for a radius run, the same selection), green or red; a tree that differs from a recorded one only
in the architecture map document counts as the same tree; a reshape of commits that keeps the tree
keeps its results. Technical constraint: recorded results are keyed by tree hash with run kind,
selection and outcome; reuse keyed by commit ancestry alone is ruled out. The bundle's signature: the
newest recorded result for the tree of REV (default HEAD) prints `<outcome>  <recorded line>`, or
`none`; the architecture map is docs/ARCHITECTURE.md; both lookups only ever print and exit 0.
Addendum 5, Behaviour 55: the lookup returns the newest result recorded for a tree, kind and
selection, not the first, so a later run on the tree replaces an earlier one.
Behaviour 21: a green full run recorded on the same tree is reused. Addendum 2, Behaviour 49: the
architecture map's same-tree allowance applies only when no test file names the map. Ticket RR-01 (#151) criteria 1, 2, 4
and 5, and its demo.
"""

import pytest

BASE = {
    "src/app.py": "def total(rows):\n    return sum(rows)\n",
    "tests/test_app.py": "from app import total\n\n\ndef test_total():\n    assert total([1, 2]) == 3\n",
}
SOURCE_CHANGE = {"src/app.py": "def total(rows):\n    return sum(rows) + 0\n"}
TEST_CHANGE = {"tests/test_app.py": "from app import total\n\n\ndef test_total():\n    assert total([1, 2, 3]) == 6\n"}

SELECTION = "tests/unit/test_parse.py"
OTHER_SELECTION = "tests/unit/test_render.py"


@pytest.mark.parametrize("outcome", [pytest.param("green", id="green"), pytest.param("red", id="red")])
def test_result_for_a_tree_answers_the_recorded_outcome_with_its_line(
    outcome, repo, write_commit, record_earlier, run_history, ten_field_line
):
    sha = write_commit(repo, BASE, "tree T")
    record_earlier(repo, sha=sha, kind="wide", outcome=outcome)

    done = run_history(repo, "result", "--kind", "wide")

    assert (done.returncode, done.stdout.splitlines()) == (0, [f"{outcome}  {ten_field_line(repo, sha)}"])


def test_result_for_a_green_full_run_on_the_tree_answers_green_with_its_line(
    repo, write_commit, record_earlier, run_history, ten_field_line
):
    sha = write_commit(repo, BASE, "tree T")
    record_earlier(repo, sha=sha, kind="full", outcome="green")

    done = run_history(repo, "result", "--kind", "full")

    assert (done.returncode, done.stdout.splitlines()) == (0, [f"green  {ten_field_line(repo, sha)}"])


def test_result_for_a_full_run_answers_none_when_only_a_wide_run_is_recorded(
    repo, write_commit, record_earlier, run_history
):
    sha = write_commit(repo, BASE, "tree T")
    record_earlier(repo, sha=sha, kind="wide", outcome="green")

    done = run_history(repo, "result", "--kind", "full")

    assert (done.returncode, done.stdout.splitlines()) == (0, ["none"])


def test_result_survives_a_reworded_commit_with_the_same_tree(
    repo, git, write_commit, record_earlier, run_history, ten_field_line
):
    recorded = write_commit(repo, BASE, "tree T")
    record_earlier(repo, sha=recorded, kind="wide", outcome="green")
    git(repo, "commit", "--amend", "-q", "-m", "tree T, reworded")
    assert git(repo, "rev-parse", "HEAD") != recorded, "the arrangement needs a rewritten head"

    done = run_history(repo, "result", "--kind", "wide")

    assert (done.returncode, done.stdout.splitlines()) == (0, [f"green  {ten_field_line(repo, recorded)}"])


def test_result_survives_squashed_commits_with_the_same_tree(
    repo, git, write_commit, record_earlier, run_history, ten_field_line
):
    base = write_commit(repo, BASE, "base")
    write_commit(repo, SOURCE_CHANGE, "source change")
    recorded = write_commit(repo, TEST_CHANGE, "test change")
    record_earlier(repo, sha=recorded, kind="wide", outcome="green")
    git(repo, "reset", "--soft", "-q", base)
    git(repo, "commit", "-q", "-m", "source and test change, squashed")

    done = run_history(repo, "result", "--kind", "wide")

    assert (done.returncode, done.stdout.splitlines()) == (0, [f"green  {ten_field_line(repo, recorded)}"])


def test_result_on_a_tree_recorded_twice_answers_the_newest_recorded_run(
    repo, git, write_commit, record_earlier, run_history, ten_field_line
):
    first = write_commit(repo, BASE, "tree T")
    record_earlier(repo, sha=first, kind="wide", outcome="green", date="2026-11-20")
    git(repo, "commit", "--amend", "-q", "-m", "tree T, reworded")
    second = git(repo, "rev-parse", "HEAD")
    record_earlier(repo, sha=second, kind="wide", outcome="red", date="2026-11-21")

    done = run_history(repo, "result", "--kind", "wide")

    assert (done.returncode, done.stdout.splitlines()) == (0, [f"red  {ten_field_line(repo, second)}"])


@pytest.mark.parametrize(
    ("first_files", "second_files", "recorded_on", "asked_on"),
    [
        pytest.param(
            {**BASE, "docs/ARCHITECTURE.md": "# Architecture\n\nsrc/app.py sums rows.\n"},
            {"docs/ARCHITECTURE.md": "# Architecture\n\nsrc/app.py sums rows; tests/ checks it.\n"},
            "first",
            "second",
            id="recorded-before-a-map-edit-asked-after",
        ),
        pytest.param(
            {**BASE, "docs/ARCHITECTURE.md": "# Architecture\n\nsrc/app.py sums rows.\n"},
            {"docs/ARCHITECTURE.md": "# Architecture\n\nsrc/app.py sums rows; tests/ checks it.\n"},
            "second",
            "first",
            id="recorded-after-a-map-edit-asked-before",
        ),
        pytest.param(
            BASE,
            {"docs/ARCHITECTURE.md": "# Architecture\n\nsrc/app.py sums rows.\n"},
            "first",
            "second",
            id="map-created-after-the-recorded-tree",
        ),
    ],
)
def test_result_matches_a_tree_differing_only_in_the_architecture_map(
    first_files, second_files, recorded_on, asked_on, repo, write_commit, record_earlier, run_history, ten_field_line
):
    shas = {"first": write_commit(repo, first_files, "first tree")}
    shas["second"] = write_commit(repo, second_files, "architecture map only")
    record_earlier(repo, sha=shas[recorded_on], kind="wide", outcome="green")

    done = run_history(repo, "result", "--kind", "wide", "--at", shas[asked_on])

    assert (done.returncode, done.stdout.splitlines()) == (0, [f"green  {ten_field_line(repo, shas[recorded_on])}"])


MAP = "docs/ARCHITECTURE.md"
MAP_TEXT = "# Architecture\n\nsrc/app.py sums rows.\n"
MAP_EDITED = "# Architecture\n\nsrc/app.py sums rows; tests/ checks it.\n"


@pytest.mark.parametrize(
    ("recorded_on", "asked_on"),
    [
        pytest.param("first", "second", id="recorded-before-a-map-edit-asked-after"),
        pytest.param("second", "first", id="recorded-after-a-map-edit-asked-before"),
    ],
)
def test_result_does_not_match_a_tree_differing_only_in_an_architecture_map_a_test_names(
    recorded_on, asked_on, repo, write_commit, record_earlier, run_history, naming_test
):
    shas = {"first": write_commit(repo, {**BASE, MAP: MAP_TEXT, **naming_test(MAP)}, "first tree")}
    shas["second"] = write_commit(repo, {MAP: MAP_EDITED}, "architecture map only")
    record_earlier(repo, sha=shas[recorded_on], kind="wide", outcome="green")

    done = run_history(repo, "result", "--kind", "wide", "--at", shas[asked_on])

    assert (done.returncode, done.stdout.splitlines()) == (0, ["none"])


def test_result_matches_a_tree_differing_only_in_an_architecture_map_when_a_test_names_another_document(
    repo, write_commit, record_earlier, run_history, ten_field_line, naming_test
):
    first = write_commit(repo, {**BASE, MAP: MAP_TEXT, **naming_test("README.md")}, "first tree")
    second = write_commit(repo, {MAP: MAP_EDITED}, "architecture map only")
    record_earlier(repo, sha=first, kind="wide", outcome="green")

    done = run_history(repo, "result", "--kind", "wide", "--at", second)

    assert (done.returncode, done.stdout.splitlines()) == (0, [f"green  {ten_field_line(repo, first)}"])


def test_result_on_a_tree_whose_map_a_test_names_still_answers_for_the_tree_itself(
    repo, write_commit, record_earlier, run_history, ten_field_line, naming_test
):
    sha = write_commit(repo, {**BASE, MAP: MAP_TEXT, **naming_test(MAP)}, "tree T")
    record_earlier(repo, sha=sha, kind="wide", outcome="green")

    done = run_history(repo, "result", "--kind", "wide")

    assert (done.returncode, done.stdout.splitlines()) == (0, [f"green  {ten_field_line(repo, sha)}"])


def test_result_does_not_match_a_tree_differing_in_another_document(
    repo, write_commit, record_earlier, run_history
):
    recorded = write_commit(repo, {**BASE, "README.md": "# demo\n"}, "tree T")
    record_earlier(repo, sha=recorded, kind="wide", outcome="green")
    write_commit(repo, {"README.md": "# demo\n\nSums rows.\n"}, "readme only")

    done = run_history(repo, "result", "--kind", "wide")

    assert (done.returncode, done.stdout.splitlines()) == (0, ["none"])


def test_result_for_a_radius_run_answers_red_for_its_tree_and_selection(
    repo, write_commit, record_earlier, run_history, ten_field_line
):
    sha = write_commit(repo, BASE, "tree T")
    record_earlier(repo, sha=sha, kind="radius", outcome="red", selection=SELECTION)

    done = run_history(repo, "result", "--kind", "radius", "--selection", SELECTION)

    assert (done.returncode, done.stdout.splitlines()) == (0, [f"red  {ten_field_line(repo, sha)}"])


def test_result_for_a_radius_run_answers_none_for_another_selection(
    repo, write_commit, record_earlier, run_history
):
    sha = write_commit(repo, BASE, "tree T")
    record_earlier(repo, sha=sha, kind="radius", outcome="red", selection=SELECTION)

    done = run_history(repo, "result", "--kind", "radius", "--selection", OTHER_SELECTION)

    assert (done.returncode, done.stdout.splitlines()) == (0, ["none"])


def test_result_for_another_run_kind_on_the_tree_answers_none(repo, write_commit, record_earlier, run_history):
    sha = write_commit(repo, BASE, "tree T")
    record_earlier(repo, sha=sha, kind="radius", outcome="green", selection=SELECTION)

    done = run_history(repo, "result", "--kind", "wide")

    assert (done.returncode, done.stdout.splitlines()) == (0, ["none"])


def test_result_for_a_tree_with_a_source_change_answers_none(repo, write_commit, record_earlier, run_history):
    recorded = write_commit(repo, BASE, "tree T")
    record_earlier(repo, sha=recorded, kind="wide", outcome="green")
    write_commit(repo, SOURCE_CHANGE, "source change")

    done = run_history(repo, "result", "--kind", "wide")

    assert (done.returncode, done.stdout.splitlines()) == (0, ["none"])


def test_result_with_no_history_answers_none(repo, write_commit, history_of, run_history):
    write_commit(repo, BASE, "tree T")
    assert not history_of(repo).exists(), "the arrangement needs a repository with no suite history yet"

    done = run_history(repo, "result", "--kind", "wide")

    assert (done.returncode, done.stdout.splitlines()) == (0, ["none"])
