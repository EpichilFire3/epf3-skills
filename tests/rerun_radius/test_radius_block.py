"""The radius block: base and head, each changed file with the number of tests it selected, and the
same block for the same diff every time.

Seam: `python3 skills/run-tests/radius.py --base REV --head REV`, run inside a throwaway git
repository (ledger 153, Bundle, Seams). The changed-file line is the first output line naming the
file, and each selected test file holds one test, so a file count and a test count agree (ledger
Ruling 8).

Spec rerun-radius, Behaviour 15 (the radius block shows base and head, and each changed file with
the rule it hit and the number of tests it selected) and Behaviour 1 (the same diff always gives
the same selection). Ticket RR-03 criterion 9. The determinism test invokes the seam twice because
the criterion is about two runs; the environment leaves PYTHONHASHSEED unset, so each run gets its
own hash seed.
"""

import re

import pytest

SOURCE = {
    "shop/__init__.py": "",
    "shop/mod.py": """
        def price():
            return 10
        """,
    "shop/service.py": """
        from shop.mod import price


        def run():
            return price()
        """,
    "tests/test_alpha.py": """
        from shop.mod import price


        def test_apple():
            assert price() > 0
        """,
    "tests/test_beta.py": """
        from shop.service import run


        def test_banana():
            assert run() > 0
        """,
    "tests/test_gamma.py": """
        import subprocess
        import sys


        def test_cherry():
            done = subprocess.run([sys.executable, "-m", "shop.mod"])
            assert done.returncode == 0
        """,
    "tests/test_delta.py": """
        def test_date():
            assert 1 + 1 == 2
        """,
    "README.md": "# Shop\n",
}

TWO_FILES_HEAD = {
    "shop/mod.py": """
        def price():
            return 11
        """,
    "README.md": "# Shop\n\nMore prose about the shop.\n",
}

COUNTS = [
    pytest.param("shop/mod.py", "3", id="source-module-3"),
    pytest.param("README.md", "0", id="documentation-0"),
]


def test_block_shows_the_base_and_the_head(base_and_head, run_radius):
    base, head = base_and_head(SOURCE, TWO_FILES_HEAD)

    done = run_radius(base, head)

    assert (base[:7] in done.stdout, head[:7] in done.stdout) == (True, True), done.stdout


@pytest.mark.parametrize(("path", "count"), COUNTS)
def test_block_counts_the_tests_each_changed_file_selected(
    base_and_head, run_radius, first_line_naming, path, count
):
    base, head = base_and_head(SOURCE, TWO_FILES_HEAD)

    done = run_radius(base, head)

    line = first_line_naming(done.stdout, path)
    assert re.search(r"(?<![\w.])" + count + r"(?![\w.])", line.replace(path, " ")), (
        f"the line for {path} does not show {count} selected tests: {line!r}\n{done.stdout}"
    )


def test_same_diff_run_twice_prints_identical_output(base_and_head, run_radius):
    base, head = base_and_head(SOURCE, TWO_FILES_HEAD)
    first = run_radius(base, head)

    second = run_radius(base, head)

    assert (first.raw != b"", second.raw == first.raw) == (True, True), (
        f"first run:\n{first.stdout}\nsecond run:\n{second.stdout}"
    )
