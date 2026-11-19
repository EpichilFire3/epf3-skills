"""When no main checkout can be found, the tool step of /sync-skills says so and changes nothing.

Spec merge-epf3-tools, Failure 44: as on a copy-mode install that carries only skill folders, the
installers exist only in the tools folder. As in test_no_main_checkout.py, the copy-mode case is
skills/setup-tools copied under the home folder outside any repository, and a repository without a
tools folder is the second place. An installed tool with a stale stamp is laid down first, so a sync
that reinstalled anything would change the home folder. The spec gives no wording for "says so", so
only that the command printed something is asserted (ledger, Ruling).
"""

import shutil
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]

PLACES = ["skills_copy_without_checkout", "repo_without_tools_folder"]
PLACE_IDS = ["copy-mode-skill-install", "repo-without-a-tools-folder"]

ARGS = [("sync",), ("sync", "check")]
ARG_IDS = ["sync", "sync-check"]


@pytest.fixture
def skills_copy_without_checkout(home):
    """skills/setup-tools copied into the home folder's skills, outside any repository."""
    root = home / ".claude"
    shutil.copytree(
        REPO / "skills" / "setup-tools",
        root / "skills" / "setup-tools",
        ignore=shutil.ignore_patterns("__pycache__"),
    )
    return root


@pytest.fixture
def repo_without_tools_folder(make_checkout):
    return make_checkout(tools="none")


@pytest.mark.parametrize("args", ARGS, ids=ARG_IDS)
@pytest.mark.parametrize("place", PLACES, ids=PLACE_IDS)
def test_sync_without_a_main_checkout_changes_nothing(
    place, args, request, installed_tool, run_setup_tools, home_contents
):
    root = request.getfixturevalue(place)
    installed_tool("fake-notify")
    before = home_contents()

    run_setup_tools(root, *args)

    assert home_contents() == before


@pytest.mark.parametrize("args", ARGS, ids=ARG_IDS)
@pytest.mark.parametrize("place", PLACES, ids=PLACE_IDS)
def test_sync_without_a_main_checkout_says_so(place, args, request, installed_tool, run_setup_tools, output):
    root = request.getfixturevalue(place)
    installed_tool("fake-notify")

    result = run_setup_tools(root, *args)

    assert output(result).strip() != ""
