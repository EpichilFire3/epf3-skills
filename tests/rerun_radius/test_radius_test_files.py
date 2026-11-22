"""Selection inside a changed test file: test bodies, fixtures, autouse fixtures and module-level lines.

Seam: `python3 skills/run-tests/radius.py --base REV --head REV`, run inside a throwaway git
repository (ledger 153, Bundle, Seams). A test counts as run when the printed pytest command names
its node id, its file or a directory holding it (ledger Rulings 1 and 2).

Spec rerun-radius, Behaviour 1 (every selected test is printed with the rule that selected it),
Behaviour 2 (a change confined to test function bodies selects those tests, all their
parametrisations included) and Behaviour 3 (a changed fixture selects the tests of that file using
it, directly or through other fixtures of that file; an autouse fixture or a helper, constant,
import or other module-level line selects the whole file; read from the syntax tree, no collection
runs). Ticket RR-03 criteria 1 and 2.
"""

import pytest

OTHER_FILE = """
def test_date():
    assert 1 + 1 == 2
"""

BODY_BASE = """
import pytest


@pytest.mark.parametrize("amount", [1, 2])
def test_apple(amount):
    assert amount > 0


def test_banana():
    assert True
"""

BODY_HEAD = """
import pytest


@pytest.mark.parametrize("amount", [1, 2])
def test_apple(amount):
    assert amount < 3


def test_banana():
    assert True
"""

FIXTURE_BASE = """
import pytest


@pytest.fixture
def base_price():
    return 10


@pytest.fixture
def doubled(base_price):
    return base_price * 2


@pytest.fixture
def label():
    return "plain"


def test_apple(base_price):
    assert base_price > 0


def test_cherry(doubled):
    assert doubled > 0


@pytest.mark.usefixtures("base_price")
def test_damson():
    assert True


def test_banana(label):
    assert label
"""

FIXTURE_HEAD = FIXTURE_BASE.replace("return 10", "return 11")

MODULE_TEMPLATE = """
import os
{extra_import}
import pytest

RATE = {rate}


def make_label():
    return "{label}"


@pytest.fixture(autouse=True)
def quiet_env():
    os.environ["QUIET"] = "{quiet}"


@pytest.fixture
def label():
    return make_label()


def test_apple():
    assert RATE > 0


def test_banana(label):
    assert label
"""

MODULE_BASE = {"extra_import": "", "rate": "2", "label": "plain", "quiet": "1"}

MODULE_CHANGES = [
    pytest.param({"quiet": "0"}, id="autouse-fixture"),
    pytest.param({"rate": "3"}, id="constant"),
    pytest.param({"extra_import": "import json"}, id="import"),
    pytest.param({"label": "fancy"}, id="helper"),
]

MARKING_CONFTEST = """
from pathlib import Path

Path(__file__).with_name("COLLECTED").write_text("imported", encoding="utf-8")
"""


def test_changed_test_body_runs_that_test_alone(base_and_head, run_radius, ran_among):
    base, head = base_and_head(
        {"tests/test_alpha.py": BODY_BASE, "tests/test_beta.py": OTHER_FILE},
        {"tests/test_alpha.py": BODY_HEAD},
    )

    done = run_radius(base, head)

    assert ran_among(
        done.stdout,
        [
            "tests/test_alpha.py::test_apple",
            "tests/test_alpha.py::test_banana",
            "tests/test_beta.py::test_date",
        ],
    ) == ["tests/test_alpha.py::test_apple"], done.stdout


def test_changed_test_body_prints_a_rule_beside_the_test(base_and_head, run_radius, rules_beside):
    base, head = base_and_head(
        {"tests/test_alpha.py": BODY_BASE, "tests/test_beta.py": OTHER_FILE},
        {"tests/test_alpha.py": BODY_HEAD},
    )

    done = run_radius(base, head)

    assert rules_beside(done.stdout, "tests/test_alpha.py::test_apple") != set(), (
        f"no line outside the command prints a rule beside tests/test_alpha.py::test_apple:\n{done.stdout}"
    )


def test_changed_fixture_runs_only_the_tests_that_use_it(base_and_head, run_radius, ran_among):
    base, head = base_and_head(
        {"tests/test_alpha.py": FIXTURE_BASE, "tests/test_beta.py": OTHER_FILE},
        {"tests/test_alpha.py": FIXTURE_HEAD},
    )

    done = run_radius(base, head)

    assert ran_among(
        done.stdout,
        [
            "tests/test_alpha.py::test_apple",
            "tests/test_alpha.py::test_banana",
            "tests/test_alpha.py::test_cherry",
            "tests/test_alpha.py::test_damson",
            "tests/test_beta.py::test_date",
        ],
    ) == [
        "tests/test_alpha.py::test_apple",
        "tests/test_alpha.py::test_cherry",
        "tests/test_alpha.py::test_damson",
    ], done.stdout


@pytest.mark.parametrize("change", MODULE_CHANGES)
def test_module_level_change_runs_the_whole_file(base_and_head, run_radius, ran_among, change):
    base, head = base_and_head(
        {"tests/test_alpha.py": MODULE_TEMPLATE.format(**MODULE_BASE), "tests/test_beta.py": OTHER_FILE},
        {"tests/test_alpha.py": MODULE_TEMPLATE.format(**{**MODULE_BASE, **change})},
    )

    done = run_radius(base, head)

    assert ran_among(
        done.stdout,
        [
            "tests/test_alpha.py::test_apple",
            "tests/test_alpha.py::test_banana",
            "tests/test_beta.py::test_date",
        ],
    ) == ["tests/test_alpha.py::test_apple", "tests/test_alpha.py::test_banana"], done.stdout


def test_selection_imports_no_test_module(base_and_head, run_radius, scratch_repo):
    base, head = base_and_head(
        {
            "tests/conftest.py": MARKING_CONFTEST,
            "tests/test_alpha.py": BODY_BASE,
            "tests/test_beta.py": OTHER_FILE,
        },
        {"tests/test_alpha.py": BODY_HEAD},
    )

    run_radius(base, head)

    assert not (scratch_repo / "tests" / "COLLECTED").exists(), (
        "tests/conftest.py was imported: the selector collected or imported the test tree"
    )
