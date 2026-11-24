"""A one-word module name selects every test file whose text contains it, by plain containment.

Seam: `python3 skills/run-tests/radius.py --base REV --head REV`, run inside a throwaway git
repository (ledger 154, Bundle, Seams). A file counts as run when the printed pytest command names
it, a node id in it, or a directory holding it (ledger 153, Rulings 1 and 2).

Spec rerun-radius, Behaviour 7 (a change to any module also selects every test file whose text
contains the module's dotted name). Epic Decision #153, folded into ticket RR-04 as criterion 4:
"plain containment: a test file whose text contains the module's dotted name selects, one-word
names included", with no word-boundary check and no rule that skips a name after a dot, so a test
that writes `-m pkg.<name>` is selected when the module whose dotted name is `<name>` changes. The
bare one-word case is proven by test_radius_modules.py.
"""

import pytest

PRICING_BASE = """
def total():
    return 10
"""

PRICING_HEAD = """
def total():
    return 11
"""

UNRELATED = """
def test_date():
    assert 1 + 1 == 2
"""

CONTAINING = [
    pytest.param(
        """
        import subprocess
        import sys


        def test_cherry():
            done = subprocess.run([sys.executable, "-m", "pkg.pricing"])
            assert done.returncode == 0
        """,
        id="after-a-dot",
    ),
    pytest.param(
        """
        def test_cherry():
            repricing_rules = 2
            assert repricing_rules == 2
        """,
        id="inside-a-word",
    ),
]


@pytest.mark.parametrize("reader", CONTAINING)
def test_one_word_module_name_contained_in_test_text_runs_that_test(base_and_head, run_radius, ran_among, reader):
    base, head = base_and_head(
        {
            "pricing.py": PRICING_BASE,
            "tests/test_gamma.py": reader,
            "tests/test_delta.py": UNRELATED,
        },
        {"pricing.py": PRICING_HEAD},
    )

    done = run_radius(base, head)

    assert ran_among(done.stdout, ["tests/test_gamma.py", "tests/test_delta.py"]) == [
        "tests/test_gamma.py"
    ], done.stdout
