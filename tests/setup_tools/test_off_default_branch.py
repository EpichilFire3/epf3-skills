"""When the main checkout is not on the default branch, /setup-tools <tool> installs or reinstalls
nothing, writes no tool stamp, and says so.

Spec merge-epf3-tools, Failure 41, for a first install as well as a reinstall: a stamp written from a
work branch would not describe the default branch. The spec gives no wording for "says so", so
only that the command printed something is asserted (ledger, Ruling). "Nothing installed, no stamp
written" is observed as the home folder left exactly as it was.

The default branch is guard-git's rule (ledger, Ship fix wave 1, bundle correction; skills/ship/
hooks/guard-git.py default_branch): the branch origin/HEAD names when the repository has one, else
both main and master count. A detached HEAD is not on the default branch (ledger, Ruling).
"""

import pytest

OFF_DEFAULT = [("checkout", "-q", "-b", "work"), ("checkout", "-q", "--detach")]
OFF_DEFAULT_IDS = ["work-branch", "detached-head"]

PREINSTALLED = [[], ["fake-notify"]]
PREINSTALLED_IDS = ["first-install", "reinstall"]

ORIGIN_HEAD_TRUNK = [
    ("remote", "add", "origin", "/nonexistent/epf3-skills.git"),
    ("update-ref", "refs/remotes/origin/trunk", "HEAD"),
    ("symbolic-ref", "refs/remotes/origin/HEAD", "refs/remotes/origin/trunk"),
]

# (branch the repository is created on, git commands run after, whether the install runs)
# With no origin/HEAD, main and master both count; with one, only the branch it names counts.
DEFAULT_BRANCH_CASES = [
    ("main", [], True),
    ("master", [], True),
    ("main", [("checkout", "-q", "-b", "master")], True),
    ("master", [("checkout", "-q", "-b", "main")], True),
    ("main", [*ORIGIN_HEAD_TRUNK, ("checkout", "-q", "-b", "trunk")], True),
    ("main", ORIGIN_HEAD_TRUNK, False),
    ("master", ORIGIN_HEAD_TRUNK, False),
]
DEFAULT_BRANCH_IDS = [
    "on-main-with-no-origin",
    "on-master-with-no-origin",
    "on-master-in-a-repo-that-also-has-main-with-no-origin",
    "on-main-in-a-repo-that-also-has-master-with-no-origin",
    "on-trunk-named-by-origin-head",
    "on-main-while-origin-head-names-trunk",
    "on-master-while-origin-head-names-trunk",
]


@pytest.mark.parametrize("preinstalled", PREINSTALLED, ids=PREINSTALLED_IDS)
@pytest.mark.parametrize("move", OFF_DEFAULT, ids=OFF_DEFAULT_IDS)
def test_off_default_branch_installs_nothing(
    move, preinstalled, checkout, git, installed_tool, run_setup_tools, home_contents
):
    git(checkout, *move)
    for tool in preinstalled:
        installed_tool(tool)
    before = home_contents()

    run_setup_tools(checkout, "fake-notify")

    assert home_contents() == before


@pytest.mark.parametrize("preinstalled", PREINSTALLED, ids=PREINSTALLED_IDS)
@pytest.mark.parametrize("move", OFF_DEFAULT, ids=OFF_DEFAULT_IDS)
def test_off_default_branch_says_so(move, preinstalled, checkout, git, installed_tool, run_setup_tools, output):
    git(checkout, *move)
    for tool in preinstalled:
        installed_tool(tool)

    result = run_setup_tools(checkout, "fake-notify")

    assert output(result).strip() != ""


@pytest.mark.parametrize(("branch", "commands", "installs"), DEFAULT_BRANCH_CASES, ids=DEFAULT_BRANCH_IDS)
def test_default_branch_rule_decides_whether_the_install_runs(
    branch, commands, installs, make_checkout, git, run_setup_tools, data_dir
):
    checkout = make_checkout(branch=branch)
    for command in commands:
        git(checkout, *command)

    run_setup_tools(checkout, "fake-notify")

    assert (data_dir("fake-notify") / "config.json").exists() is installs
