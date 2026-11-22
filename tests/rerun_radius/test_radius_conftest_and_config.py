"""Selection for a changed conftest and a changed root configuration file.

Seam: `python3 skills/run-tests/radius.py --base REV --head REV`, run inside a throwaway git
repository (ledger 153, Bundle, Seams). A file counts as run when the printed pytest command names
it, a node id in it, or a directory holding it (ledger Rulings 1 and 2). "All" is the line
`Selection  all  <reason>` (bundle, the script's help).

Spec rerun-radius, Behaviour 4 (a conftest selects every test in its directory and below),
Behaviour 9 (the dependency manifest, the lockfile, the interpreter version file and the test
runner's configuration select all), Behaviour 10 (a root conftest change means the wide run), and
Behaviour 8's last line (behaviour 9 wins over the data file rule for the files it names, so the
test file here names every configuration file). Ticket RR-03 criterion 4.

Epic ruling (Decisions #153, 1a): a conftest whose directory holds the whole test tree
(tests/conftest.py when every test lives under tests/) is the root conftest and means the wide run.
"""

import re

import pytest

ROOT_TEST = """
def test_apple():
    assert True
"""

CONFIG_NAMING_TEST = """
CONFIG_NAMES = ["pyproject.toml", "uv.lock", ".python-version", "pytest.ini"]


def test_apple():
    assert len(CONFIG_NAMES) == 4
"""

ROOT_CONFIGURATION = [
    pytest.param(
        "pyproject.toml",
        '[project]\nname = "shop"\n',
        '[project]\nname = "shop"\nversion = "0.2"\n',
        id="dependency-manifest",
    ),
    pytest.param("uv.lock", "version = 1\n", "version = 2\n", id="lockfile"),
    pytest.param(".python-version", "3.12\n", "3.13\n", id="interpreter-version"),
    pytest.param("pytest.ini", "[pytest]\n", "[pytest]\naddopts = -q\n", id="runner-configuration"),
]


def test_subdirectory_conftest_change_runs_every_test_below_it(base_and_head, run_radius, ran_among):
    base, head = base_and_head(
        {
            "tests/test_alpha.py": ROOT_TEST,
            "tests/sub/conftest.py": """
                import pytest


                @pytest.fixture
                def seat():
                    return 1
                """,
            "tests/sub/test_beta.py": """
                def test_banana(seat):
                    assert seat > 0
                """,
            "tests/sub/deeper/test_gamma.py": """
                def test_cherry(seat):
                    assert seat > 0
                """,
        },
        {
            "tests/sub/conftest.py": """
                import pytest


                @pytest.fixture
                def seat():
                    return 2
                """,
        },
    )

    done = run_radius(base, head)

    assert ran_among(
        done.stdout,
        ["tests/test_alpha.py", "tests/sub/test_beta.py", "tests/sub/deeper/test_gamma.py"],
    ) == ["tests/sub/test_beta.py", "tests/sub/deeper/test_gamma.py"], done.stdout


def test_root_conftest_change_selects_all(base_and_head, run_radius, selection_line):
    base, head = base_and_head(
        {
            "conftest.py": """
                import pytest


                @pytest.fixture
                def seat():
                    return 1
                """,
            "tests/test_alpha.py": ROOT_TEST,
        },
        {
            "conftest.py": """
                import pytest


                @pytest.fixture
                def seat():
                    return 2
                """,
        },
    )

    done = run_radius(base, head)

    assert re.fullmatch(r"Selection all \S.*", selection_line(done.stdout)), done.stdout


def test_conftest_holding_the_whole_test_tree_change_selects_all(base_and_head, run_radius, selection_line):
    base, head = base_and_head(
        {
            "tests/conftest.py": """
                import pytest


                @pytest.fixture
                def seat():
                    return 1
                """,
            "tests/test_alpha.py": ROOT_TEST,
            "tests/sub/test_beta.py": """
                def test_banana(seat):
                    assert seat > 0
                """,
        },
        {
            "tests/conftest.py": """
                import pytest


                @pytest.fixture
                def seat():
                    return 2
                """,
        },
    )

    done = run_radius(base, head)

    assert re.fullmatch(r"Selection all \S.*", selection_line(done.stdout)), done.stdout


@pytest.mark.parametrize(("path", "before", "after"), ROOT_CONFIGURATION)
def test_root_configuration_change_selects_all(base_and_head, run_radius, selection_line, path, before, after):
    base, head = base_and_head(
        {path: before, "tests/test_alpha.py": CONFIG_NAMING_TEST},
        {path: after},
    )

    done = run_radius(base, head)

    assert re.fullmatch(r"Selection all \S.*", selection_line(done.stdout)), done.stdout
