"""Selection for a changed module: source modules, package initialisers, source roots, test helpers
and the test files that name a module in their text.

Seam: `python3 skills/run-tests/radius.py --base REV --head REV`, run inside a throwaway git
repository (ledger 153, Bundle, Seams). A file counts as run when the printed pytest command names
it, a node id in it, or a directory holding it (ledger Rulings 1 and 2).

Spec rerun-radius, Behaviour 5 (a test helper module selects the test files importing it, directly
or transitively), Behaviour 6 (a source module selects the test files importing it, directly or
transitively, across every source root; a package initialiser reaches every importer of the
package), Behaviour 7 (any module also selects every test file whose text holds its dotted name or
repo path) and Behaviour 1 (each selected test is printed with its rule). The bundle's help: the
selection is `none` only when the changes reach no test, and says why. Ticket RR-03 criterion 3.
Ruling 2a: plain containment of the dotted name selects, one-word names included.
"""

import re

import pytest

SHOP = {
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
}

SHOP_MOD_HEAD = {
    "shop/mod.py": """
        def price():
            return 11
        """,
}

DIRECT_IMPORTER = """
from shop.mod import price


def test_apple():
    assert price() > 0
"""

TRANSITIVE_IMPORTER = """
from shop.service import run


def test_banana():
    assert run() > 0
"""

DOTTED_NAME_READER = """
import subprocess
import sys


def test_cherry():
    done = subprocess.run([sys.executable, "-m", "shop.mod"])
    assert done.returncode == 0
"""

REPO_PATH_READER = """
from pathlib import Path


def test_cherry():
    assert Path("shop/mod.py").read_text(encoding="utf-8").startswith("def")
"""

UNRELATED = """
def test_date():
    assert 1 + 1 == 2
"""

THREE_WAYS = {
    **SHOP,
    "tests/test_alpha.py": DIRECT_IMPORTER,
    "tests/test_beta.py": TRANSITIVE_IMPORTER,
    "tests/test_gamma.py": DOTTED_NAME_READER,
    "tests/test_delta.py": UNRELATED,
}

TEXT_READERS = [
    pytest.param(DOTTED_NAME_READER, id="dotted-name"),
    pytest.param(REPO_PATH_READER, id="repo-path"),
]


def test_source_change_runs_importers_and_the_test_naming_it(base_and_head, run_radius, ran_among):
    base, head = base_and_head(THREE_WAYS, SHOP_MOD_HEAD)

    done = run_radius(base, head)

    assert ran_among(
        done.stdout,
        ["tests/test_alpha.py", "tests/test_beta.py", "tests/test_gamma.py", "tests/test_delta.py"],
    ) == ["tests/test_alpha.py", "tests/test_beta.py", "tests/test_gamma.py"], done.stdout


def test_text_reference_is_named_by_another_rule_than_the_import(base_and_head, run_radius, rules_beside):
    base, head = base_and_head(THREE_WAYS, SHOP_MOD_HEAD)

    done = run_radius(base, head)

    import_rules = rules_beside(done.stdout, "tests/test_alpha.py")
    text_rules = rules_beside(done.stdout, "tests/test_gamma.py")
    assert (import_rules != set(), text_rules != set(), import_rules & text_rules) == (True, True, set()), (
        f"the import rule {import_rules} and the text rule {text_rules} are not two named rules:\n{done.stdout}"
    )


@pytest.mark.parametrize("reader", TEXT_READERS)
def test_module_named_in_test_text_runs_that_test(base_and_head, run_radius, ran_among, reader):
    base, head = base_and_head(
        {**SHOP, "tests/test_gamma.py": reader, "tests/test_delta.py": UNRELATED},
        SHOP_MOD_HEAD,
    )

    done = run_radius(base, head)

    assert ran_among(done.stdout, ["tests/test_gamma.py", "tests/test_delta.py"]) == [
        "tests/test_gamma.py"
    ], done.stdout


def test_one_word_module_named_bare_in_test_text_runs_that_test(base_and_head, run_radius, ran_among):
    base, head = base_and_head(
        {
            "pricing.py": """
                def total():
                    return 10
                """,
            "tests/test_gamma.py": """
                def test_cherry():
                    # pricing is exercised through the shop's command line
                    assert 1 + 1 == 2
                """,
            "tests/test_delta.py": UNRELATED,
        },
        {
            "pricing.py": """
                def total():
                    return 11
                """,
        },
    )

    done = run_radius(base, head)

    assert ran_among(done.stdout, ["tests/test_gamma.py", "tests/test_delta.py"]) == [
        "tests/test_gamma.py"
    ], done.stdout


def test_package_initialiser_change_runs_importers_of_the_package(base_and_head, run_radius, ran_among):
    base, head = base_and_head(
        {
            "shop/__init__.py": 'NAME = "shop"\n',
            "shop/mod.py": SHOP["shop/mod.py"],
            "billing/__init__.py": "",
            "billing/invoice.py": """
                from shop.mod import price


                def bill():
                    return price() * 2
                """,
            "tests/test_gamma.py": """
                from billing.invoice import bill


                def test_cherry():
                    assert bill() > 0
                """,
            "tests/test_delta.py": UNRELATED,
        },
        {"shop/__init__.py": 'NAME = "store"\n'},
    )

    done = run_radius(base, head)

    assert ran_among(done.stdout, ["tests/test_gamma.py", "tests/test_delta.py"]) == [
        "tests/test_gamma.py"
    ], done.stdout


def test_source_change_reaches_tests_through_another_source_root(base_and_head, run_radius, ran_among):
    base, head = base_and_head(
        {
            "src/ledgerlib/__init__.py": "",
            "src/ledgerlib/core.py": """
                def total(values):
                    return sum(values)
                """,
            "shop/__init__.py": "",
            "shop/mod.py": """
                from ledgerlib.core import total


                def price():
                    return total([4, 6])
                """,
            "tests/test_alpha.py": DIRECT_IMPORTER,
            "tests/test_delta.py": UNRELATED,
        },
        {
            "src/ledgerlib/core.py": """
                def total(values):
                    return sum(values) + 0
                """,
        },
    )

    done = run_radius(base, head)

    assert ran_among(done.stdout, ["tests/test_alpha.py", "tests/test_delta.py"]) == [
        "tests/test_alpha.py"
    ], done.stdout


def test_helper_module_change_runs_its_direct_and_transitive_importers(base_and_head, run_radius, ran_among):
    base, head = base_and_head(
        {
            "tests/helpers.py": """
                def make_order():
                    return {"qty": 1}
                """,
            "tests/support.py": """
                from helpers import make_order


                def two_orders():
                    return [make_order(), make_order()]
                """,
            "tests/test_alpha.py": """
                from helpers import make_order


                def test_apple():
                    assert make_order()["qty"] > 0
                """,
            "tests/test_beta.py": """
                from support import two_orders


                def test_banana():
                    assert len(two_orders()) == 2
                """,
            "tests/test_delta.py": UNRELATED,
        },
        {
            "tests/helpers.py": """
                def make_order():
                    return {"qty": 2}
                """,
        },
    )

    done = run_radius(base, head)

    assert ran_among(
        done.stdout, ["tests/test_alpha.py", "tests/test_beta.py", "tests/test_delta.py"]
    ) == ["tests/test_alpha.py", "tests/test_beta.py"], done.stdout


def test_source_change_reaching_no_test_selects_none(base_and_head, run_radius, selection_line):
    base, head = base_and_head(
        {
            **SHOP,
            "shop/unused.py": """
                def spare():
                    return 0
                """,
            "tests/test_alpha.py": DIRECT_IMPORTER,
        },
        {
            "shop/unused.py": """
                def spare():
                    return 1
                """,
        },
    )

    done = run_radius(base, head)

    assert re.fullmatch(r"Selection none \S.*", selection_line(done.stdout)), done.stdout
