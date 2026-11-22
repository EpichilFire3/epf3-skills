"""Tests added to a radius run: the always-run list on a source change, and the failing set.

Seam: `python3 skills/run-tests/radius.py --base REV --head REV [--failing ID...]`, run inside a
throwaway git repository (ledger 153, Bundle, Seams). The `Always-run tests:` line is read from the
checkout's CLAUDE.md, in its `## Agent workflow` block, written here as one list item with one path
(ledger Ruling 6). A file counts as run when the printed pytest command names it, a node id in it,
or a directory holding it (ledger Rulings 1 and 2).

Spec rerun-radius, Behaviour 11 (a radius run over a source change includes the always-run list),
Behaviour 15 (the block shows the always-run tests added), Failure 40 (an always-run test the
selection does not reach still runs; a path that does not exist is written as
`always-run missing <path>` and the run continues) and Failure 45 (with no always-run line nothing
is added and nothing is reported). Ticket RR-03 criterion 7 and its "What to build" (a failing set
when given one).
"""

import re

import pytest

SOURCE = {
    "shop/__init__.py": "",
    "shop/mod.py": """
        def price():
            return 10
        """,
    "tests/test_alpha.py": """
        from shop.mod import price


        def test_apple():
            assert price() > 0
        """,
    "tests/test_epsilon.py": """
        def test_elder():
            assert 1 + 1 == 2
        """,
}

SOURCE_HEAD = {
    "shop/mod.py": """
        def price():
            return 11
        """,
}

CLAUDE_MD_LISTING_EPSILON = """
# Shop

## Agent workflow

- Integration branch: main.
- Always-run tests: tests/test_epsilon.py
"""

CLAUDE_MD_LISTING_GONE = """
# Shop

## Agent workflow

- Integration branch: main.
- Always-run tests: tests/test_gone.py
"""

CLAUDE_MD_WITHOUT_LINE = """
# Shop

## Agent workflow

- Integration branch: main.
"""

WITHOUT_ALWAYS_RUN = [
    pytest.param({"CLAUDE.md": CLAUDE_MD_WITHOUT_LINE}, id="line-absent"),
    pytest.param({}, id="no-claude-md"),
]


def test_source_change_adds_the_always_run_tests(base_and_head, run_radius, ran_among):
    base, head = base_and_head({**SOURCE, "CLAUDE.md": CLAUDE_MD_LISTING_EPSILON}, SOURCE_HEAD)

    done = run_radius(base, head)

    assert ran_among(done.stdout, ["tests/test_alpha.py", "tests/test_epsilon.py"]) == [
        "tests/test_alpha.py",
        "tests/test_epsilon.py",
    ], done.stdout


def test_always_run_path_that_does_not_exist_is_printed_missing(base_and_head, run_radius):
    base, head = base_and_head({**SOURCE, "CLAUDE.md": CLAUDE_MD_LISTING_GONE}, SOURCE_HEAD)

    done = run_radius(base, head)

    assert re.findall(r"always-run missing (\S+)", done.stdout) == ["tests/test_gone.py"], done.stdout


def test_missing_always_run_path_leaves_the_selection_running(base_and_head, run_radius, ran_among):
    base, head = base_and_head({**SOURCE, "CLAUDE.md": CLAUDE_MD_LISTING_GONE}, SOURCE_HEAD)

    done = run_radius(base, head)

    assert ran_among(done.stdout, ["tests/test_alpha.py", "tests/test_epsilon.py"]) == [
        "tests/test_alpha.py"
    ], done.stdout


@pytest.mark.parametrize("instructions", WITHOUT_ALWAYS_RUN)
def test_absent_always_run_line_adds_no_test(base_and_head, run_radius, ran_among, instructions):
    base, head = base_and_head({**SOURCE, **instructions}, SOURCE_HEAD)

    done = run_radius(base, head)

    assert ran_among(done.stdout, ["tests/test_alpha.py", "tests/test_epsilon.py"]) == [
        "tests/test_alpha.py"
    ], done.stdout


@pytest.mark.parametrize("instructions", WITHOUT_ALWAYS_RUN)
def test_absent_always_run_line_prints_nothing(base_and_head, run_radius, instructions):
    base, head = base_and_head({**SOURCE, **instructions}, SOURCE_HEAD)

    done = run_radius(base, head)

    assert [line for line in done.stdout.splitlines() if re.search(r"always-run", line, re.IGNORECASE)] == [], (
        done.stdout
    )


def test_failing_set_is_added_to_the_selection(base_and_head, run_radius, ran_among):
    base, head = base_and_head(SOURCE, SOURCE_HEAD)

    done = run_radius(base, head, "tests/test_epsilon.py::test_elder")

    assert ran_among(done.stdout, ["tests/test_alpha.py", "tests/test_epsilon.py::test_elder"]) == [
        "tests/test_alpha.py",
        "tests/test_epsilon.py::test_elder",
    ], done.stdout
