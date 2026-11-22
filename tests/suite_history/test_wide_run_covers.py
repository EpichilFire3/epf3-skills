"""Whether a green wide run covers a tree: its own tree, or a later one reached by test and doc changes.

Seam: `suite-history.py covers [--at REV]` (ledger, Bundle round ship-1, Signatures), run inside a
throwaway repository after `record --kind --outcome` arranged the history.

Spec rerun-radius, Behaviour 22: a green wide run covers its own tree and every later tree on the
branch reached from it by changes confined to tests and fixtures inside test files (Behaviour 20: a
source module, configuration, a data file, a conftest or a test helper module makes the wide run due);
a reshape of commits that keeps the tree keeps its results. Epic ruling, Decision #151: the `covers`
lookup treats a change to any documentation file like the architecture map, so a docs-only change keeps
a green wide run covering the tree. The bundle's signature: one recorded on that tree, or on an earlier
commit of the branch REV reaches (or a rewrite of one with the same tree) whose tree differs only in
test files and documentation files (decided by path: a README at any level, anything under docs/, the
architecture map; other Markdown is data); prints `yes  <recorded line>` or `no`. Addendum 2, Behaviour
48: Markdown outside those paths (skill text, agent definitions, profiles) is a data file and makes the
wide run due; test files match TEST_FILE (test_*.py, *_test.py, *.test|spec.[cm][jt]sx?, __tests__/*).
Addendum 2, Behaviour 49: a documentation file whose repo path appears in the text of a test file is a
data file and makes the wide run due; a documentation file no test names selects nothing. Ticket
RR-01 (#151) criteria 3 and 4.
"""

import pytest

BASE = {
    "src/app.py": "def total(rows):\n    return sum(rows)\n",
    "tests/test_app.py": "from app import total\n\n\ndef test_total():\n    assert total([1, 2]) == 3\n",
    "tests/app_test.py": "from app import total\n\n\ndef test_empty():\n    assert total([]) == 0\n",
    "tests/conftest.py": "import pytest\n",
    "tests/helpers.py": "def rows():\n    return [1, 2]\n",
    "web/app.test.ts": "test('adds', () => { expect(1 + 2).toBe(3); });\n",
    "web/__tests__/app.js": "test('adds', () => { expect(1 + 2).toBe(3); });\n",
    "README.md": "# demo\n",
    "docs/ARCHITECTURE.md": "# Architecture\n\nsrc/app.py sums rows.\n",
    "pyproject.toml": '[project]\nname = "demo"\n',
    "data/rows.csv": "a,b\n1,2\n",
}

TEST_BODY = {"tests/test_app.py": "from app import total\n\n\ndef test_total():\n    assert total([1, 2, 3]) == 6\n"}
SOURCE_BODY = {"src/app.py": "def total(rows):\n    return sum(rows) + 0\n"}
README_EDIT = {"README.md": "# demo\n\nSums rows.\n"}

DOC_BASE = {**BASE, "docs/guide.md": "# Guide\n", "packages/web/README.md": "# web\n"}
DOC_EDITS = {
    "README.md": "# demo\n\nSums rows.\n",
    "docs/guide.md": "# Guide\n\nMore.\n",
    "packages/web/README.md": "# web\n\nMore.\n",
    "docs/ARCHITECTURE.md": "# Architecture\n\nsrc/app.py sums rows; tests/ checks it.\n",
}


@pytest.mark.parametrize(
    "changes",
    [
        pytest.param([TEST_BODY], id="test-function-body"),
        pytest.param(
            [{"tests/app_test.py": "from app import total\n\n\ndef test_empty():\n    assert total(()) == 0\n"}],
            id="app-test-py",
        ),
        pytest.param([{"web/app.test.ts": "test('adds', () => { expect(2 + 2).toBe(4); });\n"}], id="ts-test-file"),
        pytest.param(
            [{"web/__tests__/app.js": "test('adds', () => { expect(2 + 2).toBe(4); });\n"}], id="dunder-tests-js"
        ),
        pytest.param(
            [{"tests/test_new.py": "from app import total\n\n\ndef test_one():\n    assert total([1]) == 1\n"}],
            id="new-test-file",
        ),
        pytest.param([README_EDIT], id="readme-edited"),
        pytest.param(
            [{"docs/ARCHITECTURE.md": "# Architecture\n\nsrc/app.py sums rows; tests/ checks it.\n"}],
            id="architecture-map-edited",
        ),
        pytest.param([{"packages/web/README.md": "# web\n"}], id="readme-in-a-subdirectory"),
        pytest.param([{"docs/design.rst": "Design\n======\n"}], id="rst-added"),
        pytest.param([{"docs/guide.adoc": "= Guide\n"}], id="adoc-added"),
        pytest.param([{"docs/page.mdx": "# Page\n"}], id="mdx-added"),
        pytest.param([TEST_BODY, README_EDIT], id="test-then-doc"),
    ],
)
def test_green_wide_run_covers_a_later_tree_reached_by_changes_confined_to_test_and_doc_files(
    changes, repo, write_commit, record_earlier, run_history, ten_field_line
):
    recorded = write_commit(repo, BASE, "tree T")
    record_earlier(repo, sha=recorded, kind="wide", outcome="green")
    for index, files in enumerate(changes):
        write_commit(repo, files, f"later change {index}")

    done = run_history(repo, "covers")

    assert (done.returncode, done.stdout.splitlines()) == (0, [f"yes  {ten_field_line(repo, recorded)}"])


@pytest.mark.parametrize(
    "changes",
    [
        pytest.param([SOURCE_BODY], id="source-module"),
        pytest.param([TEST_BODY, SOURCE_BODY], id="test-body-then-source"),
        pytest.param([SOURCE_BODY, TEST_BODY], id="source-then-test-body"),
        pytest.param([{**TEST_BODY, **SOURCE_BODY}], id="test-and-source-in-one-commit"),
        pytest.param([{"tests/conftest.py": "import pytest\n\n\n@pytest.fixture\ndef rows():\n    return [1]\n"}], id="conftest"),
        pytest.param([{"tests/helpers.py": "def rows():\n    return [1, 2, 3]\n"}], id="test-helper-module"),
        pytest.param([{"pyproject.toml": '[project]\nname = "demo"\nversion = "1"\n'}], id="configuration"),
        pytest.param([{"data/rows.csv": "a,b\n1,3\n"}], id="data-file"),
        pytest.param([{"skills/demo/SKILL.md": "# demo skill\n\nRun the checks.\n"}], id="skill-text-markdown"),
        pytest.param([{"agents/reviewer.md": "# reviewer\n\nRead the diff.\n"}], id="agent-definition-markdown"),
        pytest.param([{"skills/demo/profiles/core.md": "# core\n\nRule 1.\n"}], id="profile-markdown"),
        pytest.param([{"notes/design.rst": "Design\n======\n"}], id="rst-outside-docs"),
        pytest.param([TEST_BODY, {"skills/demo/SKILL.md": "# demo skill\n"}], id="test-body-and-skill-text"),
    ],
)
def test_green_wide_run_does_not_cover_a_later_tree_reached_by_a_change_outside_test_files(
    changes, repo, write_commit, record_earlier, run_history
):
    recorded = write_commit(repo, BASE, "tree T")
    record_earlier(repo, sha=recorded, kind="wide", outcome="green")
    for index, files in enumerate(changes):
        write_commit(repo, files, f"later change {index}")

    done = run_history(repo, "covers")

    assert (done.returncode, done.stdout.splitlines()) == (0, ["no"])


@pytest.mark.parametrize(
    "edited", [pytest.param(path, id=path) for path in DOC_EDITS]
)
def test_green_wide_run_does_not_cover_a_later_tree_reached_by_a_change_to_a_documentation_file_a_test_names(
    edited, repo, write_commit, record_earlier, run_history, naming_test
):
    recorded = write_commit(repo, {**DOC_BASE, **naming_test(edited)}, "tree T")
    record_earlier(repo, sha=recorded, kind="wide", outcome="green")
    write_commit(repo, {edited: DOC_EDITS[edited]}, "documentation change")

    done = run_history(repo, "covers")

    assert (done.returncode, done.stdout.splitlines()) == (0, ["no"])


@pytest.mark.parametrize(
    ("edited", "named"),
    [
        pytest.param("README.md", "docs/guide.md", id="readme-edited-guide-named"),
        pytest.param("docs/guide.md", "README.md", id="guide-edited-readme-named"),
        pytest.param("packages/web/README.md", "docs/guide.md", id="subdirectory-readme-edited-guide-named"),
        pytest.param("docs/ARCHITECTURE.md", "docs/guide.md", id="architecture-map-edited-guide-named"),
    ],
)
def test_green_wide_run_covers_a_later_tree_reached_by_a_change_to_a_documentation_file_no_test_names(
    edited, named, repo, write_commit, record_earlier, run_history, ten_field_line, naming_test
):
    recorded = write_commit(repo, {**DOC_BASE, **naming_test(named)}, "tree T")
    record_earlier(repo, sha=recorded, kind="wide", outcome="green")
    write_commit(repo, {edited: DOC_EDITS[edited]}, "documentation change")

    done = run_history(repo, "covers")

    assert (done.returncode, done.stdout.splitlines()) == (0, [f"yes  {ten_field_line(repo, recorded)}"])


def test_green_wide_run_covers_its_own_tree(repo, write_commit, record_earlier, run_history, ten_field_line):
    recorded = write_commit(repo, BASE, "tree T")
    record_earlier(repo, sha=recorded, kind="wide", outcome="green")

    done = run_history(repo, "covers")

    assert (done.returncode, done.stdout.splitlines()) == (0, [f"yes  {ten_field_line(repo, recorded)}"])


def test_green_wide_run_covers_a_test_only_change_on_top_of_a_rewrite_of_its_commit(
    repo, git, write_commit, record_earlier, run_history, ten_field_line
):
    recorded = write_commit(repo, BASE, "tree T")
    record_earlier(repo, sha=recorded, kind="wide", outcome="green")
    git(repo, "commit", "--amend", "-q", "-m", "tree T, reworded")
    write_commit(repo, TEST_BODY, "test change on the rewrite")

    done = run_history(repo, "covers")

    assert (done.returncode, done.stdout.splitlines()) == (0, [f"yes  {ten_field_line(repo, recorded)}"])


def test_green_wide_run_on_a_sibling_branch_does_not_cover(repo, git, write_commit, record_earlier, run_history):
    base = write_commit(repo, BASE, "base")
    recorded = write_commit(repo, TEST_BODY, "test change on main")
    record_earlier(repo, sha=recorded, kind="wide", outcome="green")
    git(repo, "checkout", "-q", "-b", "sibling", base)
    write_commit(
        repo,
        {"tests/test_app.py": "from app import total\n\n\ndef test_total():\n    assert total([2, 2]) == 4\n"},
        "test change on the sibling",
    )

    done = run_history(repo, "covers")

    assert (done.returncode, done.stdout.splitlines()) == (0, ["no"])


def test_green_wide_run_does_not_cover_an_earlier_tree(repo, write_commit, record_earlier, run_history):
    earlier = write_commit(repo, BASE, "earlier tree")
    recorded = write_commit(repo, TEST_BODY, "test change")
    record_earlier(repo, sha=recorded, kind="wide", outcome="green")

    done = run_history(repo, "covers", "--at", earlier)

    assert (done.returncode, done.stdout.splitlines()) == (0, ["no"])


def test_red_wide_run_does_not_cover_its_tree(repo, write_commit, record_earlier, run_history):
    recorded = write_commit(repo, BASE, "tree T")
    record_earlier(repo, sha=recorded, kind="wide", outcome="red")

    done = run_history(repo, "covers")

    assert (done.returncode, done.stdout.splitlines()) == (0, ["no"])


def test_green_radius_run_does_not_cover_for_the_wide_kind(repo, write_commit, record_earlier, run_history):
    recorded = write_commit(repo, BASE, "tree T")
    record_earlier(repo, sha=recorded, kind="radius", outcome="green", selection="tests/test_app.py")

    done = run_history(repo, "covers")

    assert (done.returncode, done.stdout.splitlines()) == (0, ["no"])


def test_covers_with_no_history_answers_no(repo, write_commit, history_of, run_history):
    write_commit(repo, BASE, "tree T")
    assert not history_of(repo).exists(), "the arrangement needs a repository with no suite history yet"

    done = run_history(repo, "covers")

    assert (done.returncode, done.stdout.splitlines()) == (0, ["no"])
