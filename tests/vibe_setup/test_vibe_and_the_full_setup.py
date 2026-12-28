"""A project with the full setup has no vibe mode, and a vibe project can move up to the full setup.

Spec upstream-adoption, Behaviour 33 and 34; ticket UA-05, criteria 6 and 7. Seams: setup.py run in
the project with and without --vibe, vibe.py session, and the project's own hooks on a tool call.

The full setup's commit gate and the map are written by Onboard, a step Claude takes when setup's
output says `moved up` (skills/setup-skills/SKILL.md, "Vibe mode"); the tests here read that signal
and that instruction, and the guards setup itself wires.
"""

import re
from pathlib import Path

import pytest

SETUP_SKILL = Path(__file__).resolve().parents[2] / "skills" / "setup-skills" / "SKILL.md"

FORCE_PUSH = "git push --force origin main"
FULL_ONLY_SKILLS = ["implement", "minidiff", "run-tests", "ship"]


@pytest.fixture
def ask_for_vibe(machine):
    """Ask for vibe mode in a project, by either command."""
    return {
        "setup_skills_vibe": lambda repo: machine.setup(repo, "--vibe"),
        "vibe": machine.vibe_session,
    }


@pytest.fixture
def github_vibe_repo(machine):
    """A vibe project the full setup can take: its origin is on GitHub. It has a commit made under
    vibe mode."""
    root = machine.make_repo("growing-project", "git@github.com:example-owner/example-repo.git")
    machine.setup(root, "--vibe")
    machine.stage(root, "app.py", "VALUE = 1\n")
    machine.shell(root, "git commit -m wip")
    return root


# Criterion 6: the full setup stays as it is.


@pytest.mark.parametrize("command", ["setup_skills_vibe", "vibe"])
def test_asking_for_vibe_mode_changes_nothing_in_a_full_project(machine, full_repo, described, ask_for_vibe, command):
    before = machine.state(full_repo)

    result = ask_for_vibe[command](full_repo)

    after = machine.state(full_repo)
    assert [part for part in before if after[part] != before[part]] == [], described(result)


@pytest.mark.parametrize("command", ["setup_skills_vibe", "vibe"])
def test_a_full_projects_gates_still_refuse_after_asking_for_vibe_mode(machine, full_repo, ask_for_vibe, command):
    ask_for_vibe[command](full_repo)

    decisions = machine.project_decisions(full_repo, FORCE_PUSH)

    assert "deny" in decisions, decisions


@pytest.mark.parametrize("command", ["setup_skills_vibe", "vibe"])
def test_the_reply_in_a_full_project_says_it_keeps_its_setup_and_names_minidiff(
    full_repo, described, ask_for_vibe, command
):
    result = ask_for_vibe[command](full_repo)

    reply = " ".join(result.stdout.split()).lower()
    # "full setup", with any words of the same sentence between the two ("full epf3 setup").
    wanted = (r"\bfull (?:[^\s.!?]+ )*?setup", r"minidiff")
    assert [pattern for pattern in wanted if not re.search(pattern, reply)] == [], described(result)


def test_vibe_gives_no_advice_in_a_full_project(machine, full_repo, described):
    result = machine.vibe_session(full_repo)

    assert "# Core profile" not in result.stdout, described(result)


# Criterion 7: moving up.


def test_moving_up_installs_the_full_setups_skills(machine, github_vibe_repo, described):
    result = machine.setup(github_vibe_repo)

    skills = github_vibe_repo / ".claude" / "skills"
    installed = [name for name in FULL_ONLY_SKILLS if (skills / name / "SKILL.md").is_file()]
    assert installed == ["implement", "minidiff", "run-tests", "ship"], described(result)


def test_after_moving_up_the_projects_gates_refuse(machine, github_vibe_repo):
    machine.setup(github_vibe_repo)

    decisions = machine.project_decisions(github_vibe_repo, FORCE_PUSH)

    assert "deny" in decisions, decisions


def test_moving_up_takes_the_vibe_hooks_out(machine, github_vibe_repo, described):
    result = machine.setup(github_vibe_repo)

    folders = [github_vibe_repo / ".git" / name for name in ("epf3-hooks", "hooks")]
    files = [path for folder in folders if folder.is_dir() for path in folder.iterdir() if path.is_file()]
    files.append(github_vibe_repo / ".claude" / "settings.local.json")
    left = [path.name for path in files if "vibe.py" in path.read_text(encoding="utf-8")]
    assert (left, machine.hooks_path(github_vibe_repo)) == ([], ""), described(result)


def test_moving_up_puts_the_projects_earlier_hooks_path_back(machine, described):
    root = machine.make_repo("project-with-hooks", "git@github.com:example-owner/example-repo.git")
    machine.git(root, "config", "core.hooksPath", ".githooks")
    machine.setup(root, "--vibe")

    result = machine.setup(root)

    assert ("moved up" in result.stdout, machine.hooks_path(root)) == (True, ".githooks"), described(result)


def test_moving_up_keeps_the_hashes_of_earlier_commits(machine, github_vibe_repo, described):
    before = machine.git(github_vibe_repo, "rev-list", "--all")

    result = machine.setup(github_vibe_repo)

    after = machine.git(github_vibe_repo, "rev-list", "--all")
    assert (len(before.splitlines()), after) == (2, before), described(result)


def test_moving_up_says_so(machine, github_vibe_repo, described):
    result = machine.setup(github_vibe_repo)

    assert "moved up" in result.stdout, described(result)


def test_a_full_setup_that_did_not_come_from_vibe_does_not_say_moved_up(machine, described):
    root = machine.make_repo("fresh-project", "git@github.com:example-owner/example-repo.git")

    result = machine.setup(root)

    assert "moved up" not in result.stdout, described(result)


# Ruling (3), round 2: the full setup needs a GitHub origin, and says so when a vibe project has none.


@pytest.fixture
def vibe_repo_off_github(machine, vibe_repo):
    """Leave a vibe project with an origin that is not on GitHub, or with no origin."""

    def build(origin):
        if origin == "no_origin":
            machine.git(vibe_repo, "remote", "remove", "origin")
        return vibe_repo

    return build


@pytest.mark.parametrize("origin", ["local_origin", "no_origin"])
def test_the_full_setup_says_a_vibe_project_is_missing_a_github_origin(
    machine, vibe_repo_off_github, described, origin
):
    result = machine.setup(vibe_repo_off_github(origin))

    lines = (result.stdout + result.stderr).lower().splitlines()
    telling = [line for line in lines if "github origin" in line and "missing" in line]
    assert len(telling) > 0, described(result)


@pytest.mark.parametrize("origin", ["local_origin", "no_origin"])
def test_a_vibe_project_without_a_github_origin_stays_on_the_vibe_setup(
    machine, vibe_repo_off_github, described, origin
):
    repo = vibe_repo_off_github(origin)
    before = machine.state(repo)

    result = machine.setup(repo)

    after = machine.state(repo)
    changed = [part for part in before if after[part] != before[part]]
    assert (changed, "moved up" in result.stdout) == ([], False), described(result)


def test_setup_skills_runs_onboard_and_writes_the_map_after_a_move_up():
    text = SETUP_SKILL.read_text(encoding="utf-8")
    items = [" ".join(item.split()) for item in re.split(r"\n\s*\n|\n(?=- )", text)]

    telling = [item for item in items if "moved up" in item and "Onboard" in item and re.search(r"\bmap\b", item)]
    assert len(telling) > 0
