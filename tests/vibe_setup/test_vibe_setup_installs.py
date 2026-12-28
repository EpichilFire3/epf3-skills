"""/setup-skills vibe installs the smaller set of skills and the rules as advice, and nothing that enforces.

Spec upstream-adoption, Behaviour 30 and 31, and Failure 65's "Setting up vibe mode reports a missing
scanner"; ticket UA-05, criteria 1, 2 and 5. The 10,000 characters are the spec's technical
constraint on each startup text. The first line of each rules file is its marker (ledger, Bundle,
round 1, answer 6).

whats-left is built by another ticket: it is expected as soon as the checkout under test holds it
(ledger, Limits for this ticket).
"""

import re
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]

SEVEN_SKILLS = ["brainstorm", "browser", "experiment", "research", "unslop", "wait-what", "wizard"]
WHATS_LEFT = [path.parent.name for path in (REPO / "skills").glob("whats-left/SKILL.md")]

CODE_RULES = "# Core profile"
UI_RULES = "# Goal profile: frontend visual"


def _names(folder):
    return sorted(path.name for path in folder.iterdir())


def _scanner_reports(result):
    return [line for line in result.stdout.splitlines() if "secret scanner" in line and "missing" in line]


# Criterion 1: the skills, the agents they dispatch, and the rules in a new session.


def test_vibe_setup_installs_its_skills_and_no_other(machine, vibe_repo):
    installed = _names(vibe_repo / ".claude" / "skills")

    assert installed == sorted(SEVEN_SKILLS + WHATS_LEFT)


def test_every_skill_of_the_vibe_setup_can_be_read_in_the_project(machine, vibe_repo):
    skills = vibe_repo / ".claude" / "skills"

    readable = [name for name in SEVEN_SKILLS if (skills / name / "SKILL.md").is_file()]
    assert readable == ["brainstorm", "browser", "experiment", "research", "unslop", "wait-what", "wizard"]


def test_vibe_setup_installs_the_agents_its_skills_dispatch_and_no_other(machine, vibe_repo):
    installed = _names(vibe_repo / ".claude" / "agents")

    assert installed == ["Explore.md", "experimenter.md"]


def test_the_slot_wrapper_the_experimenter_runs_is_a_command_after_a_vibe_setup(machine, vibe_repo, described):
    # --status takes no slot, so this never waits for another suite.
    result = machine.shell(vibe_repo, 'PATH="$HOME/.local/bin:$PATH" epf3-slot --status', "claude")

    assert re.search(r"budget|per[- ]worker|worker_mem", result.stdout, re.IGNORECASE), described(result)


@pytest.mark.parametrize("source", ["startup", "resume", "clear", "compact"])
def test_a_session_of_a_vibe_project_gets_the_code_and_ui_rules(machine, vibe_repo, source):
    texts = machine.startup_texts(vibe_repo, source)

    carried = [marker for marker in (CODE_RULES, UI_RULES) if any(marker in text for text in texts)]
    assert carried == ["# Core profile", "# Goal profile: frontend visual"], [text[:80] for text in texts]


def test_each_startup_text_of_a_vibe_project_is_at_most_10000_characters(machine, vibe_repo):
    lengths = [len(text) for text in machine.startup_texts(vibe_repo, "startup")]

    assert (len(lengths) > 0, [length for length in lengths if length > 10_000]) == (True, [])


# Criterion 2: no hook that demands, refuses or reminds.


def test_vibe_setup_wires_no_hook_but_the_session_start_advice(machine, vibe_repo):
    settings = machine.settings(vibe_repo)

    assert sorted(settings["hooks"]) == ["SessionStart"]


def test_a_session_of_a_vibe_project_is_given_nothing_but_the_rules(machine, vibe_repo):
    texts = machine.startup_texts(vibe_repo, "startup")

    others = [text for text in texts if CODE_RULES not in text and UI_RULES not in text]
    assert (len(texts), others) == (2, [])


# Criterion 5: the setup says when there is no scanner.


@pytest.mark.parametrize("scanner", ["missing", "broken_exit_1"])
def test_vibe_setup_reports_a_scanner_that_does_not_run(machine, plain_repo, described, scanner):
    machine.lose_scanner(scanner)

    result = machine.setup(plain_repo, "--vibe")

    assert len(_scanner_reports(result)) == 1, described(result)


def test_vibe_setup_reports_no_missing_scanner_when_it_runs(machine, plain_repo, described):
    result = machine.setup(plain_repo, "--vibe")

    assert (result.returncode, _scanner_reports(result)) == (0, []), described(result)
