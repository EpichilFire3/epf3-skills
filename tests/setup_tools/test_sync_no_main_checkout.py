"""When no main checkout can be found, the tool step of /sync-skills says so and changes nothing.

Spec merge-epf3-tools, Failure 44: as on a copy-mode install that carries only skill folders, the
installers exist only in the tools folder. As in test_no_main_checkout.py, the copy-mode case is
skills/setup-tools copied under the home folder outside any repository, and a repository without a
tools folder is the second place. An installed tool with a stale stamp is laid down first, so a sync
that reinstalled anything would change the home folder. The spec gives no wording for "says so", so
only that the command printed something is asserted (ledger, Ruling).

The third place is the real copy-mode layout (ledger, Ship fix wave 1, bundle correction): the copy
sits at <product repo>/.claude/skills/setup-tools inside a product repository, beside the other
copied skills, and the product repository has a top-level tools/ folder of its own. That is no main
checkout. Its tools/ folder holds a README tool table and a fake-notify installer, committed, so a
sync that took the product repository for a main checkout would reinstall fake-notify and change the
home folder.
"""

import shutil
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]

PLACES = ["skills_copy_without_checkout", "repo_without_tools_folder", "copy_in_product_repo"]
PLACE_IDS = ["copy-mode-skill-install", "repo-without-a-tools-folder", "copy-mode-inside-a-product-repo"]

COPIED_SKILL_FILES = [
    ("skills", "ship", "hooks", "guard-git.py"),
    ("skills", "setup-skills", "hooks", "guard-limits.py"),
]

PRODUCT_INSTALLER = """import json
import os
import pathlib

data = pathlib.Path(os.environ["HOME"], ".local", "share", "claude-fake-notify")
data.mkdir(parents=True, exist_ok=True)
(data / "config.json").write_text(json.dumps({"installer": os.path.realpath(__file__)}), encoding="utf-8")
print("fake-notify: installed from the product repo")
"""

PRODUCT_README = (
    "# Tools\n\nThe product's own tools folder.\n\n| Tool | What it does |\n|---|---|\n"
    "| [fake-notify](fake-notify/) | A product tool with the name of an installed epf3 tool |\n"
)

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


@pytest.fixture
def copy_in_product_repo(tmp_path, home, git):
    """A product repository, committed on main, holding a top-level tools/ folder and the copy-mode
    install at .claude/skills/; returns the folder that holds skills/setup-tools/tools.py."""
    product = tmp_path / "product-repo"
    root = product / ".claude"
    shutil.copytree(
        REPO / "skills" / "setup-tools",
        root / "skills" / "setup-tools",
        ignore=shutil.ignore_patterns("__pycache__"),
    )
    for parts in COPIED_SKILL_FILES:
        root.joinpath(*parts).parent.mkdir(parents=True)
        shutil.copy2(REPO.joinpath(*parts), root.joinpath(*parts))
    tools = product / "tools"
    (tools / "fake-notify").mkdir(parents=True)
    (tools / "fake-notify" / "install.py").write_text(PRODUCT_INSTALLER, encoding="utf-8")
    (tools / "README.md").write_text(PRODUCT_README, encoding="utf-8")
    git(product, "init", "-q", "-b", "main")
    git(product, "add", "-A")
    git(product, "commit", "-q", "-m", "product")
    return root.resolve()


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
