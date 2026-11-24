"""A selector that cannot answer narrowly selects all and names the reason.

Seam: `python3 skills/run-tests/radius.py --base REV --head REV`, run inside a throwaway git
repository, or in a directory that is none (ledger 153, Bundle, Seams). "All" is the line
`Selection  all  <reason>` (bundle, the script's help: a git failure, a file that does not parse or
any other error prints all with the reason, never an empty selection).

Spec rerun-radius, Failure 39 (a selector that fails, errors, or cannot parse a changed file selects
all, and the radius block names the reason; a failed selector is never read as an empty
selection). Ticket RR-03 criterion 8.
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
}

UNPARSABLE = [
    pytest.param(
        {
            "tests/test_alpha.py": """
                from shop.mod import price


                def test_apple(:
                    assert price() > 0
                """,
        },
        id="test-file",
    ),
    pytest.param(
        {
            "shop/mod.py": """
                def price(:
                    return 10
                """,
        },
        id="source-module",
    ),
]

UNKNOWN_REVISIONS = [
    pytest.param("no-such-revision", "HEAD", id="unknown-base"),
    pytest.param("HEAD~1", "no-such-revision", id="unknown-head"),
]


@pytest.mark.parametrize("head_files", UNPARSABLE)
def test_unparsable_changed_file_selects_all(base_and_head, run_radius, selection_line, head_files):
    base, head = base_and_head(SOURCE, head_files)

    done = run_radius(base, head)

    assert re.fullmatch(r"Selection all \S.*", selection_line(done.stdout)), done.stdout


@pytest.mark.parametrize(("base", "head"), UNKNOWN_REVISIONS)
def test_failing_git_command_selects_all(base_and_head, run_radius, selection_line, base, head):
    base_and_head(SOURCE, {"shop/mod.py": "def price():\n    return 11\n"})

    done = run_radius(base, head)

    assert re.fullmatch(r"Selection all \S.*", selection_line(done.stdout)), done.stdout


def test_selector_outside_a_repository_selects_all(tmp_path, run_radius, selection_line):
    plain = tmp_path / "plain"
    plain.mkdir()

    done = run_radius("HEAD~1", "HEAD", where=plain)

    assert re.fullmatch(r"Selection all \S.*", selection_line(done.stdout)), done.stdout
