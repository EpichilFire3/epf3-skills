"""The startup briefing arrives whole, as two texts: the rules, and the unfinished runs.

Spec upstream-adoption, Behaviour 1: the rules in one text, runs in flight and unfinished dispatches
in the other, each at most 10,000 characters. Behaviour 2: the runs text lists only unfinished runs,
newest first, and ends with the number left out when not all of them fit. Ticket UA-01, criteria 1
and 2.

The seam is session-brief.py run as the SessionStart hook, with no argument for the rules and --runs
for the runs, and the settings setup.py writes. A run is a ledger in a working folder of the main
checkout; its age is the file's modification time. The rules text is recognised by two of its block
headings, SLASH COMMANDS IN A MESSAGE and MAIN THREAD.
"""

import json
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

JOURNAL = Path(__file__).resolve().parents[2] / "skills" / "recover" / "hooks" / "journal.py"

LIMIT = 10000
RUN_NAME = re.compile(r"run-\d{3}-[a-z-]*[a-z]")
SLUG_TAIL = "a-slug-long-enough-that-three-hundred-of-them-never-fit"

# 300 names of over 60 characters pass 10,000 characters whatever else a line holds. 43 and 300 share
# no factor, so each number comes up once and newest first is not the order of the names.
MANY_NEWEST_FIRST = [f"run-{(43 * age) % 300:03d}-{SLUG_TAIL}" for age in range(300)]
FEW_NEWEST_FIRST = ["run-002-beta", "run-003-gamma", "run-001-alpha"]

CUT_OFF_SESSION = "sess-217"


@pytest.fixture
def write_ledger(github_repo, paths_module):
    """Write a ledger with `status` in the working folder `skill`, last changed `minutes` ago."""

    def write(skill, name, status, minutes=1):
        path = Path(paths_module.get_work_dir(str(github_repo), skill)) / f"{name}.md"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(f"# {skill} {name}\n\nStatus: {status}\n", encoding="utf-8")
        # Counted back from the stamp the write itself left, so the ledger stays inside the days the
        # briefing looks back over, whenever the test runs.
        changed = path.stat().st_mtime - minutes * 60
        os.utime(path, (changed, changed))

    return write


@pytest.fixture
def many_runs(write_ledger):
    for age, name in enumerate(MANY_NEWEST_FIRST):
        write_ledger("oneshot", name, "running", minutes=age + 1)


@pytest.fixture
def cut_off_dispatch(github_repo, event_model):
    """A session whose Claude process ended while the agent it had dispatched was still running."""
    process = subprocess.Popen([sys.executable, "-c", "import sys; sys.stdin.read()"], stdin=subprocess.PIPE)
    events = event_model.main_thread_dispatch(
        CUT_OFF_SESSION, github_repo, ("acutoff217", "general-purpose"), "Summarise the open tickets."
    )
    for event in events:
        subprocess.run(
            [sys.executable, str(JOURNAL)],
            input=json.dumps(event),
            cwd=str(github_repo),
            env={**os.environ, "CLAUDE_PROJECT_DIR": str(github_repo), "CLAUDE_PID": str(process.pid)},
            capture_output=True,
            text=True,
            check=False,
            timeout=60,
        )
    process.stdin.close()
    process.wait(timeout=60)


def _runs_listed(text):
    """Every run the text names, once, in the order it names them."""
    return list(dict.fromkeys(RUN_NAME.findall(text)))


def _last_line(text):
    return text.strip().splitlines()[-1]


@pytest.mark.parametrize("source", ["startup", "resume", "clear", "compact"])
def test_setup_wires_the_rules_and_the_runs_as_two_hooks(write_settings, hooks_fired, source):
    settings = write_settings({})

    commands = [entry["command"] for entry in hooks_fired(settings, "SessionStart", source)]
    arguments = sorted(
        command.split("session-brief.py")[1].strip('" ') for command in commands if "session-brief.py" in command
    )
    assert arguments == ["", "--runs"]


def test_runs_text_with_more_runs_than_fit_is_at_most_10000_characters(briefing, many_runs):
    text = briefing("--runs")

    assert (_runs_listed(text) != [], len(text) <= LIMIT) == (True, True), len(text)


def test_rules_text_is_whole_within_10000_characters(briefing, many_runs):
    text = briefing()

    assert (
        "SLASH COMMANDS IN A MESSAGE" in text,
        "MAIN THREAD" in text,
        len(text) <= LIMIT,
    ) == (True, True, True), f"{len(text)} characters: {text[:400]}"


def test_rules_text_lists_no_run(briefing, many_runs):
    text = briefing()

    assert ("MAIN THREAD" in text, _runs_listed(text)) == (True, [])


def test_runs_text_carries_no_rules(briefing, write_ledger):
    write_ledger("oneshot", "run-001-alpha", "running")

    text = briefing("--runs")

    assert (_runs_listed(text), "SLASH COMMANDS IN A MESSAGE" in text) == (["run-001-alpha"], False)


def test_runs_text_names_a_session_with_an_unfinished_dispatch(briefing, cut_off_dispatch):
    text = briefing("--runs")

    assert CUT_OFF_SESSION in text


def test_rules_text_names_no_unfinished_dispatch(briefing, cut_off_dispatch):
    text = briefing()

    assert ("MAIN THREAD" in text, CUT_OFF_SESSION in text) == (True, False)


@pytest.mark.parametrize(
    ("skill", "name", "status"),
    [
        ("oneshot", "finished-night", "done"),
        ("oneshot", "finished-night", "done with concerns"),
        ("diagnose", "finished-bug", "fixed"),
        ("implement", "epic-7", "done"),
    ],
    ids=["one_shot_done", "one_shot_done_with_concerns", "diagnosis_fixed", "epic_done"],
)
def test_runs_text_leaves_out_a_finished_run(briefing, write_ledger, skill, name, status):
    write_ledger(skill, name, status)
    write_ledger("oneshot", "run-001-alpha", "running")

    text = briefing("--runs")

    assert ("run-001-alpha" in text, name in text) == (True, False), text


@pytest.mark.parametrize(
    ("skill", "name", "status"),
    [
        ("oneshot", "night-build", "running"),
        ("implement", "epic-7", "running"),
        ("implement", "4321", "in progress"),
    ],
    ids=["one_shot", "epic", "ticket"],
)
def test_runs_text_lists_an_unfinished_run(briefing, write_ledger, skill, name, status):
    write_ledger(skill, name, status)

    text = briefing("--runs")

    assert name in text


def test_runs_that_all_fit_are_listed_newest_first(briefing, write_ledger):
    write_ledger("oneshot", "run-001-alpha", "running", minutes=90)
    write_ledger("oneshot", "run-002-beta", "running", minutes=5)
    write_ledger("oneshot", "run-003-gamma", "running", minutes=45)

    text = briefing("--runs")

    assert _runs_listed(text) == FEW_NEWEST_FIRST


def test_runs_that_do_not_all_fit_keep_the_newest_in_order(briefing, many_runs):
    listed = _runs_listed(briefing("--runs"))

    assert (0 < len(listed) < 300, listed) == (True, MANY_NEWEST_FIRST[: len(listed)])


def test_runs_text_ends_with_the_number_left_out(briefing, many_runs):
    text = briefing("--runs")

    left_out = 300 - len(_runs_listed(text))
    assert (left_out > 0, str(left_out) in re.findall(r"\d+", _last_line(text))) == (True, True), _last_line(text)
