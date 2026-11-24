"""A round 2 after a one-fixture repair selects that fixture's tests plus the failing set, nothing else.

Seam: `python3 skills/run-tests/radius.py --base REV --head REV --failing ID...`, run inside a
throwaway git repository: the base is round 1's head, the head is round 2's, the failing set is
round 1's failing tests (ledger 156, Bundle, Signatures). A test counts as run when the printed pytest
command names its node id, its file or a directory holding it.

Spec rerun-radius, Behaviour 3 (a changed fixture selects the tests of that file using it),
Behaviour 12 (every radius run after the first includes the previous round's failing set) and
Behaviour 17 (a later round runs the radius of the previous round's head to the current head plus
the failing set). Ticket RR-06 criterion 1.
"""

ALPHA_ROUND_1 = """
import pytest


@pytest.fixture
def base_price():
    return 10


@pytest.fixture
def label():
    return "plain"


def test_apple(base_price):
    assert base_price > 0


def test_banana(label):
    assert label
"""

ALPHA_ROUND_2 = ALPHA_ROUND_1.replace("return 10", "return 11")

BETA = """
def test_date():
    assert 1 + 1 == 2


def test_elm():
    assert 2 + 2 == 4
"""

CANDIDATES = [
    "tests/test_alpha.py::test_apple",
    "tests/test_alpha.py::test_banana",
    "tests/test_beta.py::test_date",
    "tests/test_beta.py::test_elm",
]


def test_round_two_fixture_repair_selects_the_fixture_tests_plus_the_failing_set(
    base_and_head, run_radius, ran_among
):
    round_1_head, round_2_head = base_and_head(
        {"tests/test_alpha.py": ALPHA_ROUND_1, "tests/test_beta.py": BETA},
        {"tests/test_alpha.py": ALPHA_ROUND_2},
    )

    done = run_radius(round_1_head, round_2_head, "tests/test_beta.py::test_elm")

    assert ran_among(done.stdout, CANDIDATES) == [
        "tests/test_alpha.py::test_apple",
        "tests/test_beta.py::test_elm",
    ], done.stdout
