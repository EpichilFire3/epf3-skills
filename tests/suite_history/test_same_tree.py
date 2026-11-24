"""Whether a tree id is the tree of a revision, by the rule the result lookup applies.

Seam: `suite-history.py same-tree TREE [--at REV]` (ledger, Bundle, round 2, Signatures refreshed),
run inside a throwaway repository. Its help text: "Whether TREE is the tree of REV (default HEAD) by
the rule `result` applies: equal, or differing only in the architecture map document unless a test
file names the map. Prints `yes` or `no`; a name that is not a tree id (a commit, a branch, `HEAD`)
or does not resolve is `no`."

Spec rerun-radius, Behaviour 22: a tree that differs from a recorded one only in the architecture map
document counts as the same tree. Addendum 2, Behaviour 49: that allowance applies only when no test
file names the map. The architecture map is docs/ARCHITECTURE.md.

The help text states no exit code for this subcommand, so the tests assert the printed answer only.
"""

import pytest

BASE = {
    "src/app.py": "def total(rows):\n    return sum(rows)\n",
    "tests/test_app.py": "from app import total\n\n\ndef test_total():\n    assert total([1, 2]) == 3\n",
}
SOURCE_CHANGE = {"src/app.py": "def total(rows):\n    return sum(rows) + 0\n"}

MAP = "docs/ARCHITECTURE.md"
MAP_TEXT = "# Architecture\n\nsrc/app.py sums rows.\n"
MAP_EDITED = "# Architecture\n\nsrc/app.py sums rows; tests/ checks it.\n"

# A well-formed object id that names no object in a fresh repository.
NO_SUCH_ID = "0" * 40


def tree_of(git, where, rev):
    return git(where, "rev-parse", f"{rev}^{{tree}}")


@pytest.mark.parametrize(
    "name",
    [
        pytest.param("commit", id="a-commit-sha"),
        pytest.param("main", id="a-branch"),
        pytest.param("HEAD", id="HEAD"),
    ],
)
def test_same_tree_answers_no_for_a_name_that_is_not_a_tree_id(name, repo, write_commit, run_history):
    sha = write_commit(repo, BASE, "tree T")
    asked = sha if name == "commit" else name

    done = run_history(repo, "same-tree", asked)

    assert done.stdout.splitlines() == ["no"]


@pytest.mark.parametrize(
    "name",
    [
        pytest.param(NO_SUCH_ID, id="a-well-formed-id-naming-no-object"),
        pytest.param("no-such-tree", id="a-name-naming-nothing"),
    ],
)
def test_same_tree_answers_no_for_a_name_that_does_not_resolve(name, repo, write_commit, run_history):
    write_commit(repo, BASE, "tree T")

    done = run_history(repo, "same-tree", name)

    assert done.stdout.splitlines() == ["no"]


def test_same_tree_answers_no_when_the_at_revision_does_not_resolve(repo, git, write_commit, run_history):
    sha = write_commit(repo, BASE, "tree T")

    done = run_history(repo, "same-tree", tree_of(git, repo, sha), "--at", "no-such-revision")

    assert done.stdout.splitlines() == ["no"]


def test_same_tree_answers_yes_for_the_tree_of_head(repo, git, write_commit, run_history):
    sha = write_commit(repo, BASE, "tree T")

    done = run_history(repo, "same-tree", tree_of(git, repo, sha))

    assert done.stdout.splitlines() == ["yes"]


def test_same_tree_answers_no_for_an_earlier_tree_with_a_source_change(repo, git, write_commit, run_history):
    earlier = write_commit(repo, BASE, "tree T")
    write_commit(repo, SOURCE_CHANGE, "source change")

    done = run_history(repo, "same-tree", tree_of(git, repo, earlier))

    assert done.stdout.splitlines() == ["no"]


def test_same_tree_answers_yes_for_the_tree_of_the_at_revision(repo, git, write_commit, run_history):
    earlier = write_commit(repo, BASE, "tree T")
    write_commit(repo, SOURCE_CHANGE, "source change")

    done = run_history(repo, "same-tree", tree_of(git, repo, earlier), "--at", earlier)

    assert done.stdout.splitlines() == ["yes"]


@pytest.mark.parametrize(
    ("tree_from", "asked_at"),
    [
        pytest.param("first", "second", id="tree-before-a-map-edit-asked-after"),
        pytest.param("second", "first", id="tree-after-a-map-edit-asked-before"),
    ],
)
def test_same_tree_answers_yes_for_a_tree_differing_only_in_the_architecture_map(
    tree_from, asked_at, repo, git, write_commit, run_history
):
    shas = {"first": write_commit(repo, {**BASE, MAP: MAP_TEXT}, "first tree")}
    shas["second"] = write_commit(repo, {MAP: MAP_EDITED}, "architecture map only")

    done = run_history(repo, "same-tree", tree_of(git, repo, shas[tree_from]), "--at", shas[asked_at])

    assert done.stdout.splitlines() == ["yes"]


def test_same_tree_answers_no_for_a_tree_differing_only_in_an_architecture_map_a_test_names(
    repo, git, write_commit, run_history, naming_test
):
    first = write_commit(repo, {**BASE, MAP: MAP_TEXT, **naming_test(MAP)}, "first tree")
    second = write_commit(repo, {MAP: MAP_EDITED}, "architecture map only")

    done = run_history(repo, "same-tree", tree_of(git, repo, first), "--at", second)

    assert done.stdout.splitlines() == ["no"]


def test_same_tree_answers_no_for_a_tree_differing_in_another_document(repo, git, write_commit, run_history):
    first = write_commit(repo, {**BASE, "README.md": "# demo\n"}, "tree T")
    write_commit(repo, {"README.md": "# demo\n\nSums rows.\n"}, "readme only")

    done = run_history(repo, "same-tree", tree_of(git, repo, first))

    assert done.stdout.splitlines() == ["no"]
