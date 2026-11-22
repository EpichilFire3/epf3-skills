"""Selection for a changed data file and a changed documentation file.

Seam: `python3 skills/run-tests/radius.py --base REV --head REV`, run inside a throwaway git
repository (ledger 153, Bundle, Seams). A file counts as run when the printed pytest command names
it, a node id in it, or a directory holding it (ledger Rulings 1 and 2). "All" is the line
`Selection  all  <reason>`; "none" is `Selection  none  <why>` (bundle help; ledger Ruling 4).

Spec rerun-radius, Behaviour 8 (a data file selects the test files whose text holds its repo path or
basename, plus the test files importing a source module whose text holds it; no match selects all)
and Behaviour 8a (a documentation file selects no tests; a docs-only change runs no tests). Ticket
RR-03 criteria 5 and 6.

Addendum 2, Behaviour 48: a documentation file is decided by path (a README at any level, any file
under `docs/`, the architecture map); Markdown outside those paths is a data file and selects the
tests whose text names it, and a Python module is a module whatever its stem. Behaviour 49: a
documentation file whose repo path a test file's text holds is a data file and selects that test;
one no test names selects nothing. The wide run Behaviour 48 and 49 make due has no printed shape in
the spec, so it is not asserted (ledger, Round 2 Rulings).

Ruling 4: "README" means a prose README file (README, README.md, .rst, .txt); a module named
readme.py is a source module.
"""

import re

import pytest

DATA_BEFORE = "sku,price\nA1,10\n"
DATA_AFTER = "sku,price\nA1,11\n"

UNRELATED = """
def test_banana():
    assert 1 + 1 == 2
"""

PATH_READER = """
from pathlib import Path


def test_apple():
    assert Path("{path}").read_text(encoding="utf-8").startswith("sku")
"""

DATA_PATHS = [
    pytest.param("data/prices.csv", id="plain"),
    pytest.param("data/price list.csv", id="space"),
    pytest.param("data/prix données.csv", id="unicode"),
]

DOCS_NAMING_TEST = """
DOCS = ["README.md", "docs/ARCHITECTURE.md", "docs/design-notes.rst"]


def test_apple():
    assert len(DOCS) == 3
"""

DOC_PATHS = [
    pytest.param("README.md", id="readme"),
    pytest.param("docs/ARCHITECTURE.md", id="architecture-map"),
    pytest.param("docs/design-notes.rst", id="design-notes"),
]


@pytest.mark.parametrize("path", DATA_PATHS)
def test_data_file_change_runs_the_test_naming_its_path(base_and_head, run_radius, ran_among, path):
    base, head = base_and_head(
        {
            path: DATA_BEFORE,
            "tests/test_alpha.py": PATH_READER.format(path=path),
            "tests/test_beta.py": UNRELATED,
        },
        {path: DATA_AFTER},
    )

    done = run_radius(base, head)

    assert ran_among(done.stdout, ["tests/test_alpha.py", "tests/test_beta.py"]) == [
        "tests/test_alpha.py"
    ], done.stdout


def test_data_file_change_runs_the_test_naming_its_basename(base_and_head, run_radius, ran_among):
    base, head = base_and_head(
        {
            "data/prices.csv": DATA_BEFORE,
            "tests/test_alpha.py": """
                from pathlib import Path

                ROOT = Path(__file__).resolve().parents[1]


                def test_apple():
                    assert (ROOT / "data" / "prices.csv").exists()
                """,
            "tests/test_beta.py": UNRELATED,
        },
        {"data/prices.csv": DATA_AFTER},
    )

    done = run_radius(base, head)

    assert ran_among(done.stdout, ["tests/test_alpha.py", "tests/test_beta.py"]) == [
        "tests/test_alpha.py"
    ], done.stdout


def test_data_file_change_runs_importers_of_a_module_naming_it(base_and_head, run_radius, ran_among):
    base, head = base_and_head(
        {
            "data/prices.csv": DATA_BEFORE,
            "shop/__init__.py": "",
            "shop/loader.py": """
                from pathlib import Path


                def load():
                    return Path("data/prices.csv").read_text(encoding="utf-8")
                """,
            "tests/test_alpha.py": """
                from shop.loader import load


                def test_apple():
                    assert load().startswith("sku")
                """,
            "tests/test_beta.py": UNRELATED,
        },
        {"data/prices.csv": DATA_AFTER},
    )

    done = run_radius(base, head)

    assert ran_among(done.stdout, ["tests/test_alpha.py", "tests/test_beta.py"]) == [
        "tests/test_alpha.py"
    ], done.stdout


def test_data_file_named_nowhere_selects_all(base_and_head, run_radius, selection_line):
    base, head = base_and_head(
        {"data/orphan.csv": DATA_BEFORE, "tests/test_beta.py": UNRELATED},
        {"data/orphan.csv": DATA_AFTER},
    )

    done = run_radius(base, head)

    assert re.fullmatch(r"Selection all \S.*", selection_line(done.stdout)), done.stdout


@pytest.mark.parametrize("path", DOC_PATHS)
def test_documentation_change_selects_none(base_and_head, run_radius, selection_line, path):
    base, head = base_and_head(
        {path: "# Shop\n", "tests/test_beta.py": UNRELATED},
        {path: "# Shop\n\nMore prose about the shop.\n"},
    )

    done = run_radius(base, head)

    assert re.fullmatch(r"Selection none \S.*", selection_line(done.stdout)), done.stdout


def test_readme_txt_change_no_test_names_selects_none(base_and_head, run_radius, selection_line):
    base, head = base_and_head(
        {"README.txt": "Shop\n", "tests/test_beta.py": UNRELATED},
        {"README.txt": "Shop\n\nMore prose about the shop.\n"},
    )

    done = run_radius(base, head)

    assert re.fullmatch(r"Selection none \S.*", selection_line(done.stdout)), done.stdout


@pytest.mark.parametrize("path", DOC_PATHS)
def test_documentation_file_a_test_names_runs_that_test(base_and_head, run_radius, ran_among, path):
    base, head = base_and_head(
        {path: "# Shop\n", "tests/test_alpha.py": DOCS_NAMING_TEST, "tests/test_beta.py": UNRELATED},
        {path: "# Shop\n\nMore prose about the shop.\n"},
    )

    done = run_radius(base, head)

    assert ran_among(done.stdout, ["tests/test_alpha.py", "tests/test_beta.py"]) == [
        "tests/test_alpha.py"
    ], done.stdout


MARKDOWN_OUTSIDE_DOCS = [
    pytest.param("skills/shop/SKILL.md", id="skill-text"),
    pytest.param("agents/shop-reviewer.md", id="agent-definition"),
]


@pytest.mark.parametrize("path", MARKDOWN_OUTSIDE_DOCS)
def test_markdown_outside_documentation_paths_runs_the_test_naming_it(
    base_and_head, run_radius, ran_among, path
):
    base, head = base_and_head(
        {
            path: "# Shop\n",
            "tests/test_alpha.py": PATH_READER.format(path=path),
            "tests/test_beta.py": UNRELATED,
        },
        {path: "# Shop\n\nOne more rule for the shop.\n"},
    )

    done = run_radius(base, head)

    assert ran_among(done.stdout, ["tests/test_alpha.py", "tests/test_beta.py"]) == [
        "tests/test_alpha.py"
    ], done.stdout


@pytest.mark.parametrize(
    "stem",
    [pytest.param("authors", id="authors"), pytest.param("license", id="license"), pytest.param("readme", id="readme")],
)
def test_module_named_like_a_doc_stem_runs_its_importers(base_and_head, run_radius, ran_among, stem):
    base, head = base_and_head(
        {
            "shop/__init__.py": "",
            f"shop/{stem}.py": "NAMES = ['A1']\n",
            "tests/test_alpha.py": f"""
                from shop.{stem} import NAMES


                def test_apple():
                    assert NAMES == ['A1']
                """,
            "tests/test_beta.py": UNRELATED,
        },
        {f"shop/{stem}.py": "NAMES = ['A1', 'B2']\n"},
    )

    done = run_radius(base, head)

    assert ran_among(done.stdout, ["tests/test_alpha.py", "tests/test_beta.py"]) == [
        "tests/test_alpha.py"
    ], done.stdout
