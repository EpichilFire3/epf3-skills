"""Harness for the suite history: the history script run as a program, and the instructions around it.

Spec test-time-budget, Behaviour 11 to 15 and Failure 25, 26, 27, 30.

Script seam: `python3 skills/run-tests/suite-history.py record|slowest|newtime ...` (ledger, Bundle,
Signatures), run in a subprocess because the hyphen in its name gives it no importable name. It
runs `git` in its working directory: the history is `<git common dir>/epf3-suite-history.tsv` and
the baseline needs ancestry, so every test builds its own throwaway git repository under tmp_path,
with no global or system git config, and runs the script from inside it. Every record passes
`--date`, so no test reads the clock.

Markdown seams: skills/run-tests/SKILL.md, skills/ship/SKILL.md and the two stack profiles, read with
the reader in tests/parallel_full_run/conftest.py, loaded by path. A section runs from its heading to
the next heading of the same or a higher level; a `#` line inside a fenced block is no heading. A
unit is one prose paragraph, one heading, one list item, one table row or one fenced block,
whitespace collapsed.
"""

import importlib.util
import json
import os
import re
import subprocess
import sys
from decimal import Decimal, InvalidOperation
from pathlib import Path

import pytest

_READER_PATH = Path(__file__).resolve().parents[1] / "parallel_full_run" / "conftest.py"
_reader_spec = importlib.util.spec_from_file_location("suite_history_markdown_reader", _READER_PATH)
reader = importlib.util.module_from_spec(_reader_spec)
_reader_spec.loader.exec_module(reader)

read_section = reader.read_section
fence_flags = reader._fence_flags
units = reader.units
step_cell = reader.step_cell
unit_matches = reader.unit_matches
sentence_matches = reader.sentence_matches
run_tests_text = reader.run_tests_text
run_tests_process_text = reader.run_tests_process_text
ship_process_text = reader.ship_process_text

REPO = reader.REPO
HISTORY_SCRIPT = REPO / "skills" / "run-tests" / "suite-history.py"
SHIP_SKILL = reader.SHIP_SKILL
PYTEST_PROFILE = reader.PYTEST_PROFILE
JEST_PROFILE = reader.JEST_PROFILE

COMMANDS = reader.COMMANDS

# The history file's name under the git common dir (ledger, Bundle, Signatures: HISTORY_NAME).
HISTORY_NAME = "epf3-suite-history.tsv"

# The date every record passes with --date.
DATE = "2026-11-21"

SUBPROCESS_TIMEOUT_S = 120


@pytest.fixture
def git_env(tmp_path):
    """An environment where git reads no user, global or system config and inherits no repository."""
    home = tmp_path / "home"
    home.mkdir()
    env = dict(os.environ)
    for name in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_COMMON_DIR", "GIT_CEILING_DIRECTORIES"):
        env.pop(name, None)
    env["HOME"] = str(home)
    env["XDG_CONFIG_HOME"] = str(home / ".config")
    env["GIT_CONFIG_NOSYSTEM"] = "1"
    env["GIT_CONFIG_GLOBAL"] = os.devnull
    env["GIT_AUTHOR_NAME"] = "suite history test"
    env["GIT_AUTHOR_EMAIL"] = "suite-history@example.invalid"
    env["GIT_COMMITTER_NAME"] = "suite history test"
    env["GIT_COMMITTER_EMAIL"] = "suite-history@example.invalid"
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    return env


@pytest.fixture
def git(git_env):
    """Run one git command in `where`; return its stripped stdout. Raises when git fails."""

    def run(where, *args):
        done = subprocess.run(
            ["git", *args],
            cwd=str(where),
            env=git_env,
            text=True,
            capture_output=True,
            timeout=SUBPROCESS_TIMEOUT_S,
        )
        if done.returncode != 0:
            raise RuntimeError(f"git {' '.join(args)} failed: {done.stderr.strip()}")
        return done.stdout.strip()

    return run


@pytest.fixture
def repo(tmp_path, git):
    """A fresh repository on branch main, with no commit yet."""
    path = tmp_path / "repo"
    path.mkdir()
    git(path, "-c", "init.defaultBranch=main", "init", "-q")
    return path


@pytest.fixture
def commit(git):
    """Make an empty commit in `where`; return its full sha."""

    def make(where, message):
        git(where, "commit", "--allow-empty", "-q", "-m", message)
        return git(where, "rev-parse", "HEAD")

    return make


@pytest.fixture
def worktree(tmp_path, git):
    """Add a linked worktree of `repo` on a new branch `name` started at `start`; return its path."""

    def add(repo_path, name, start):
        path = tmp_path / f"worktree-{name}"
        git(repo_path, "worktree", "add", "-q", "-b", name, str(path), start)
        return path

    return add


@pytest.fixture
def history_of():
    """The history file of the plain (non-worktree) repository at `repo_path`."""

    def path(repo_path):
        return repo_path / ".git" / HISTORY_NAME

    return path


@pytest.fixture
def run_record(tmp_path, git_env):
    """Run `suite-history.py record` in `where`; return the finished process (stdout, returncode)."""
    written = []

    def run(where, *, ticket, sha, workers, summary, date=DATE):
        summary_file = tmp_path / f"summary-{len(written)}.txt"
        summary_file.write_text(summary, encoding="utf-8")
        written.append(summary_file)
        return subprocess.run(
            [
                sys.executable,
                str(HISTORY_SCRIPT),
                "record",
                "--ticket",
                ticket,
                "--sha",
                sha,
                "--workers",
                workers,
                "--summary",
                str(summary_file),
                "--date",
                date,
            ],
            cwd=str(where),
            env=git_env,
            text=True,
            capture_output=True,
            timeout=SUBPROCESS_TIMEOUT_S,
        )

    return run


@pytest.fixture
def record_earlier(run_record):
    """Record an earlier full run as arrangement. Raises when the script does not exit 0."""

    def run(where, **kwargs):
        done = run_record(where, **kwargs)
        if done.returncode != 0:
            raise RuntimeError(f"arranging an earlier run failed: exit {done.returncode}: {done.stderr.strip()}")
        return done

    return run


@pytest.fixture
def run_slowest(tmp_path, git_env):
    """Write `report` as a jest `--json --outputFile` report; run `suite-history.py slowest` on it."""

    def run(report):
        report_file = tmp_path / "jest-report.json"
        report_file.write_text(json.dumps(report), encoding="utf-8")
        return subprocess.run(
            [sys.executable, str(HISTORY_SCRIPT), "slowest", "--json", str(report_file)],
            cwd=str(tmp_path),
            env=git_env,
            text=True,
            capture_output=True,
            timeout=SUBPROCESS_TIMEOUT_S,
        )

    return run


@pytest.fixture
def run_newtime(tmp_path, git_env):
    """Write `content` as the report (None leaves the file missing); run `suite-history.py newtime` on it with `files`."""

    def run(flag, content, files):
        report = tmp_path / ("report.json" if flag == "--json" else "durations.txt")
        if content is not None:
            report.write_text(content, encoding="utf-8")
        return subprocess.run(
            [sys.executable, str(HISTORY_SCRIPT), "newtime", flag, str(report), "--files", *files],
            cwd=str(tmp_path),
            env=git_env,
            text=True,
            capture_output=True,
            timeout=SUBPROCESS_TIMEOUT_S,
        )

    return run


def number(text):
    """A field as a Decimal, so `2457`, `2457.0` and `2457.00` compare equal; the text itself when not a number."""
    try:
        return Decimal(text.strip())
    except InvalidOperation:
        return text


@pytest.fixture
def history_rows_for():
    """The history lines holding `sha`, split on tabs, as (date, ticket, sha, count, workers, wall).

    The ticket loses a leading `#`; count, workers and wall are compared as numbers. A line with a
    field count other than six comes back as its raw fields, so a failing assertion shows it.
    """

    def rows(history, sha):
        found = []
        for line in history.read_text(encoding="utf-8").splitlines():
            if sha not in line:
                continue
            fields = line.split("\t")
            if len(fields) != 6:
                found.append(tuple(fields))
                continue
            date, ticket, line_sha, count, workers, wall = fields
            found.append(
                (date.strip(), ticket.strip().lstrip("#"), line_sha.strip(), number(count), number(workers), number(wall))
            )
        return found

    return rows


def jest_file_result(name, start_ms, duration_ms):
    """One `testResults` entry of a jest `--json` report: one passing test taking the file's whole time."""
    return {
        "assertionResults": [
            {
                "ancestorTitles": [],
                "duration": duration_ms,
                "failureMessages": [],
                "fullName": f"{Path(name).stem} passes",
                "location": None,
                "status": "passed",
                "title": "passes",
            }
        ],
        "endTime": start_ms + duration_ms,
        "message": "",
        "name": name,
        "startTime": start_ms,
        "status": "passed",
        "summary": "",
    }


def jest_report(files):
    """A whole jest `--json` report for `files`, a list of (absolute name, duration in ms)."""
    start = 1763700000000
    results = [jest_file_result(name, start, duration) for name, duration in files]
    return {
        "numFailedTestSuites": 0,
        "numFailedTests": 0,
        "numPassedTestSuites": len(files),
        "numPassedTests": len(files),
        "numPendingTestSuites": 0,
        "numPendingTests": 0,
        "numRuntimeErrorTestSuites": 0,
        "numTodoTests": 0,
        "numTotalTestSuites": len(files),
        "numTotalTests": len(files),
        "openHandles": [],
        "snapshot": {
            "added": 0,
            "didUpdate": False,
            "failure": False,
            "filesAdded": 0,
            "filesRemoved": 0,
            "filesRemovedList": [],
            "filesUnmatched": 0,
            "filesUpdated": 0,
            "matched": 0,
            "total": 0,
            "unchecked": 0,
            "uncheckedKeysByFile": [],
            "unmatched": 0,
            "updated": 0,
        },
        "startTime": start,
        "success": True,
        "testResults": results,
        "wasInterrupted": False,
    }


@pytest.fixture
def make_jest_report():
    return jest_report


@pytest.fixture
def slowest_lines():
    """`slowest` stdout as a set of (seconds as a Decimal, file base name), one per non-empty line."""

    def parse(stdout):
        found = set()
        for line in stdout.splitlines():
            if not line.strip():
                continue
            seconds, _, file = line.strip().partition(" ")
            found.add((number(seconds), Path(file.strip()).name))
        return found

    return parse


def full_run_rows(path):
    """The rows of a profile's Commands table whose Step cell names a full run."""
    raw = read_section(path.read_text(encoding="utf-8"), COMMANDS)
    return [
        unit
        for unit in units(raw)
        if unit.startswith("|") and re.search(r"\bfull run\b", step_cell(unit), re.IGNORECASE)
    ]


@pytest.fixture
def run_tests_section_units(run_tests_text):
    """The units of one section of run-tests' SKILL.md."""

    def section(title):
        return units(read_section(run_tests_text, title))

    return section


@pytest.fixture
def run_tests_report_block_lines(run_tests_text):
    """The lines inside the fenced blocks of run-tests' Report section, one per report row.

    The reader's fence scanner flags fence markers and the lines between them; the markers
    themselves are left out.
    """
    lines = read_section(run_tests_text, "report").splitlines()
    return [
        line
        for line, fenced in zip(lines, fence_flags(lines))
        if fenced and not line.lstrip().startswith(("```", "~~~"))
    ]


@pytest.fixture
def ship_text():
    return SHIP_SKILL.read_text(encoding="utf-8")


@pytest.fixture
def ship_section_units(ship_text):
    """The units of one section of ship's SKILL.md."""

    def section(title):
        return units(read_section(ship_text, title))

    return section


@pytest.fixture
def python_full_run_rows():
    """Named without the `pytest_` prefix: pytest reads a conftest function so named as a hook."""
    return full_run_rows(PYTEST_PROFILE)


@pytest.fixture
def jest_full_run_rows():
    return full_run_rows(JEST_PROFILE)


@pytest.fixture
def python_commands_units():
    """The units of python-pytest.md's Commands section: its table rows and the prose around them."""
    return units(read_section(PYTEST_PROFILE.read_text(encoding="utf-8"), COMMANDS))


@pytest.fixture
def jest_commands_units():
    """The units of typescript-jest.md's Commands section: its table rows and the prose around them."""
    return units(read_section(JEST_PROFILE.read_text(encoding="utf-8"), COMMANDS))


@pytest.fixture
def jest_profile_units():
    return units(JEST_PROFILE.read_text(encoding="utf-8"))


# Runs recorded with a tree, run kind and outcome, and the `result` and `covers` lookups over them
# (spec rerun-radius, Behaviour 22). Shared by test_tree_result_line.py, test_result_by_tree.py,
# test_wide_run_covers.py and test_old_history_lines.py.

# A readable pytest summary for every kind-carrying record: 12 tests in 2,457 s.
KIND_RUN_SUMMARY = "12 passed in 2457.00s (0:40:57)\n"


@pytest.fixture
def write_commit(git):
    """Write `files` (path relative to `where` -> text) in `where`, stage everything, commit; return the full sha."""

    def make(where, files, message):
        for name, text in files.items():
            path = Path(where) / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8")
        git(where, "add", "-A")
        git(where, "commit", "-q", "-m", message)
        return git(where, "rev-parse", "HEAD")

    return make


@pytest.fixture
def run_history(git_env):
    """Run `suite-history.py <args>` in `where`; return the finished process (stdout, returncode)."""

    def run(where, *args):
        return subprocess.run(
            [sys.executable, str(HISTORY_SCRIPT), *args],
            cwd=str(where),
            env=git_env,
            text=True,
            capture_output=True,
            timeout=SUBPROCESS_TIMEOUT_S,
        )

    return run


@pytest.fixture
def record_kind_run(tmp_path, run_history):
    """Run `suite-history.py record` with `--kind` and `--outcome` (and `--selection` when given) in `where`."""
    written = []

    def run(where, *, sha, kind, outcome, selection=None, ticket="151", workers="1", summary=KIND_RUN_SUMMARY, date=DATE):
        summary_file = tmp_path / f"kind-summary-{len(written)}.txt"
        summary_file.write_text(summary, encoding="utf-8")
        written.append(summary_file)
        args = [
            "record",
            "--ticket",
            ticket,
            "--sha",
            sha,
            "--workers",
            workers,
            "--summary",
            str(summary_file),
            "--date",
            date,
            "--kind",
            kind,
            "--outcome",
            outcome,
        ]
        if selection is not None:
            args += ["--selection", selection]
        return run_history(where, *args)

    return run


@pytest.fixture
def record_kind_earlier(record_kind_run):
    """Record a kind-carrying run as arrangement. Raises when the script does not exit 0."""

    def run(where, **kwargs):
        done = record_kind_run(where, **kwargs)
        if done.returncode != 0:
            raise RuntimeError(f"arranging a recorded run failed: exit {done.returncode}: {done.stderr.strip()}")
        return done

    return run


@pytest.fixture
def ten_field_line():
    """The one ten-field line holding `sha` in the history of the plain repository at `repo_path`."""

    def line(repo_path, sha):
        found = [
            text
            for text in (repo_path / ".git" / HISTORY_NAME).read_text(encoding="utf-8").splitlines()
            if sha in text and len(text.split("\t")) == 10
        ]
        if len(found) != 1:
            raise RuntimeError(f"expected one ten-field history line for {sha}, found {found!r}")
        return found[0]

    return line
