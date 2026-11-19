"""When no main checkout can be found, /setup-tools says so and changes nothing.

Spec merge-epf3-tools, Failure 44: as on a copy-mode install that carries only skill folders, the
installers exist only in the tools folder. Surface (ledger, Bundle): main_checkout() is None when
the repository the program belongs to has no tools folder; running the copy from a folder that is
not in a repository is the copy-mode case. The spec gives no wording for "says so", so only that
the command printed something is asserted (ledger, Ruling).
"""

import shutil
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]

PLACES = ["copy_mode_install", "checkout_without_tools"]
PLACE_IDS = ["copy-mode-skill-install", "repo-without-a-tools-folder"]

ARGS = [(), ("fake-notify",)]
ARG_IDS = ["no-argument", "a-tool-name"]


@pytest.fixture
def copy_mode_install(home):
    """skills/setup-tools copied into the home folder's skills, outside any repository."""
    root = home / ".claude"
    shutil.copytree(
        REPO / "skills" / "setup-tools",
        root / "skills" / "setup-tools",
        ignore=shutil.ignore_patterns("__pycache__"),
    )
    return root


@pytest.fixture
def checkout_without_tools(make_checkout):
    return make_checkout(tools="none")


@pytest.mark.parametrize("args", ARGS, ids=ARG_IDS)
@pytest.mark.parametrize("place", PLACES, ids=PLACE_IDS)
def test_no_main_checkout_changes_nothing(place, args, request, run_setup_tools, home_contents):
    root = request.getfixturevalue(place)
    before = home_contents()

    run_setup_tools(root, *args)

    assert home_contents() == before


@pytest.mark.parametrize("args", ARGS, ids=ARG_IDS)
@pytest.mark.parametrize("place", PLACES, ids=PLACE_IDS)
def test_no_main_checkout_says_so(place, args, request, run_setup_tools, output):
    root = request.getfixturevalue(place)

    result = run_setup_tools(root, *args)

    assert output(result).strip() != ""
