"""The implementer's green wide run still covers the tree after test files are added and a fixture
inside one is repaired, so round 2 runs no wide run.

Seam: `suite-history.py covers` (ledger 156, Bundle, Signatures), run inside a throwaway repository
after `record --kind wide --outcome green` arranged the implementer's run.

Spec rerun-radius, Behaviour 20 (a change confined to tests and fixtures inside test files is covered
by its radius run; the wide run is not due), data flow "A pipeline ticket" steps 1 to 3 (the
implementer records a wide run; implement-tests adds test files only, so the wide run is not due; a
round 2 runs the wide run again only when a fix made it due). Ticket RR-06 criterion 1.
"""

IMPLEMENTER_TREE = {
    "src/app.py": "def total(rows):\n    return sum(rows)\n",
    "tests/test_app.py": "from app import total\n\n\ndef test_total():\n    assert total([1, 2]) == 3\n",
}

AUTHOR_TESTS = {
    "tests/test_totals.py": (
        "import pytest\n\nfrom app import total\n\n\n"
        "@pytest.fixture\ndef rows():\n    return [1, 2]\n\n\n"
        "def test_sum(rows):\n    assert total(rows) == 3\n"
    ),
}

FIXTURE_REPAIR = {
    "tests/test_totals.py": (
        "import pytest\n\nfrom app import total\n\n\n"
        "@pytest.fixture\ndef rows():\n    return [1, 2, 0]\n\n\n"
        "def test_sum(rows):\n    assert total(rows) == 3\n"
    ),
}


def test_green_wide_run_covers_the_tree_after_tests_are_added_and_one_fixture_is_repaired(
    repo, write_commit, record_earlier, run_history, ten_field_line
):
    recorded = write_commit(repo, IMPLEMENTER_TREE, "implementer")
    record_earlier(repo, sha=recorded, kind="wide", outcome="green")
    write_commit(repo, AUTHOR_TESTS, "implement-tests")
    write_commit(repo, FIXTURE_REPAIR, "round 1 repair of one fixture")

    done = run_history(repo, "covers")

    assert (done.returncode, done.stdout.splitlines()) == (0, [f"yes  {ten_field_line(repo, recorded)}"])
