"""A changed data file or source module that only the repo-root conftest reaches.

Seam: `python3 skills/run-tests/radius.py --base REV --head REV`, run inside a throwaway git
repository (ledger 153, Bundle, Seams). "All" is the line `Selection  all  <reason>` (bundle help).

Spec rerun-radius, Behaviour 8 ("No match selects all.") and Behaviour 10 ("The root conftest's
directory is the whole test tree, so a root conftest change also means the wide run."). The bundle
help, round 1: a root conftest means all, whether it changed or only a data file or module reaches
it. No test file names the data file or imports the module; only the repo-root conftest.py does.

Epic ruling (Decisions #153, 1a): a conftest whose directory holds the whole test tree
(tests/conftest.py when every test lives under tests/) is the root conftest and means the wide run;
the bundle help, round 2, extends "whether it changed or only a data file or module reaches it" to it.
"""

import re

UNRELATED = """
def test_banana():
    assert 1 + 1 == 2
"""


def test_data_file_only_the_root_conftest_names_selects_all(base_and_head, run_radius, selection_line):
    base, head = base_and_head(
        {
            "data/seed.csv": "sku,price\nA1,10\n",
            "conftest.py": """
                from pathlib import Path

                import pytest


                @pytest.fixture
                def seed_rows():
                    return Path("data/seed.csv").read_text(encoding="utf-8").splitlines()
                """,
            "tests/test_beta.py": UNRELATED,
        },
        {"data/seed.csv": "sku,price\nA1,11\n"},
    )

    done = run_radius(base, head)

    assert re.fullmatch(r"Selection all \S.*", selection_line(done.stdout)), done.stdout


def test_data_file_only_the_test_tree_conftest_names_selects_all(base_and_head, run_radius, selection_line):
    base, head = base_and_head(
        {
            "data/seed.csv": "sku,price\nA1,10\n",
            "tests/conftest.py": """
                from pathlib import Path

                import pytest


                @pytest.fixture
                def seed_rows():
                    return Path("data/seed.csv").read_text(encoding="utf-8").splitlines()
                """,
            "tests/test_beta.py": UNRELATED,
            "tests/sub/test_gamma.py": """
                def test_cherry(seed_rows):
                    assert len(seed_rows) == 2
                """,
        },
        {"data/seed.csv": "sku,price\nA1,11\n"},
    )

    done = run_radius(base, head)

    assert re.fullmatch(r"Selection all \S.*", selection_line(done.stdout)), done.stdout


def test_module_only_the_root_conftest_imports_selects_all(base_and_head, run_radius, selection_line):
    base, head = base_and_head(
        {
            "shop/__init__.py": "",
            "shop/seeds.py": "SEED = 10\n",
            "conftest.py": """
                import pytest

                from shop.seeds import SEED


                @pytest.fixture
                def seed():
                    return SEED
                """,
            "tests/test_beta.py": UNRELATED,
        },
        {"shop/seeds.py": "SEED = 11\n"},
    )

    done = run_radius(base, head)

    assert re.fullmatch(r"Selection all \S.*", selection_line(done.stdout)), done.stdout
