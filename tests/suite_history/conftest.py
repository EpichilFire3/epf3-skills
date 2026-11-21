"""Harness for the suite history: the history script run as a program, and the instructions around it.

Spec test-time-budget, Behaviour 11 to 15 and Failure 25, 26, 27, 30.

Script seam: `python3 skills/run-tests/suite-history.py record|slowest ...` (ledger, Bundle,
Signatures), run in a subprocess because the hyphen in its name gives it no importable name. It
runs `git` in its working directory: the history is `<git common dir>/epf3-suite-history.tsv` and
the baseline needs ancestry, so every test builds its own throwaway git repository under tmp_path,
with no global or system git config, and runs the script from inside it. Every record passes
`--date`, so no test reads the clock.

Markdown seams: skills/run-tests/SKILL.md, skills/ship/SKILL.md and the two stack profiles, read as
the parallel_full_run folder reads them. A section runs from its heading to the next heading of the
same or a higher level; a `#` line inside a fenced block is no heading. A unit is one prose
paragraph, one heading, one list item, one table row or one fenced block, whitespace collapsed.
"""

import json
import os
import re
import subprocess
import sys
from decimal import Decimal, InvalidOperation
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
HISTORY_SCRIPT = REPO / "skills" / "run-tests" / "suite-history.py"
RUN_TESTS_SKILL = REPO / "skills" / "run-tests" / "SKILL.md"
SHIP_SKILL = REPO / "skills" / "ship" / "SKILL.md"
PYTEST_PROFILE = REPO / "skills" / "implement-tests" / "profiles" / "python-pytest.md"
JEST_PROFILE = REPO / "skills" / "implement-tests" / "profiles" / "typescript-jest.md"

COMMANDS = "Commands, run by the orchestrator, never by the author"

# The history file's name under the git common dir (ledger, Bundle, Signatures: HISTORY_NAME).
HISTORY_NAME = "epf3-suite-history.tsv"

# The date every record passes with --date.
DATE = "2026-11-21"

SUBPROCESS_TIMEOUT_S = 120


# ---------------------------------------------------------------- git harness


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


# ---------------------------------------------------------------- the script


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

    def run(report, *extra):
        report_file = tmp_path / "jest-report.json"
        report_file.write_text(json.dumps(report), encoding="utf-8")
        return subprocess.run(
            [sys.executable, str(HISTORY_SCRIPT), "slowest", "--json", str(report_file), *extra],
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


# ---------------------------------------------------------------- jest report shape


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


# ---------------------------------------------------------------- Markdown reading

_HEADING = re.compile(r"^(#{1,6})\s+(.*?)\s*#*\s*$")
_FENCE = re.compile(r"^\s*(`{3,}|~{3,})")
_LIST_ITEM = re.compile(r"^\s*(\d+\.|[-*])\s+")
_TABLE_SEPARATOR = re.compile(r"^\|[\s:|-]+\|$")


def _fence_flags(lines):
    """For each line, True when it is a fence marker or inside a fenced block."""
    flags = []
    fence = None
    for line in lines:
        marker = _FENCE.match(line)
        if marker:
            if fence is None:
                fence = marker.group(1)[0]
            elif marker.group(1)[0] == fence:
                fence = None
            flags.append(True)
            continue
        flags.append(fence is not None)
    return flags


def read_section(text, title):
    """The raw text under the heading `title`, up to the next heading of the same or higher level."""
    lines = text.splitlines()
    fenced = _fence_flags(lines)
    headings = [
        (index, match)
        for index, match in ((i, _HEADING.match(line)) for i, line in enumerate(lines))
        if match and not fenced[index]
    ]
    start = None
    level = 0
    for index, match in headings:
        if match.group(2).strip().lower() == title.lower():
            start = index + 1
            level = len(match.group(1))
            break
    if start is None:
        return ""
    end = len(lines)
    for index, match in headings:
        if index >= start and len(match.group(1)) <= level:
            end = index
            break
    return "\n".join(lines[start:end])


def units(raw):
    """Prose paragraphs, list items, table rows and fenced blocks of `raw`, whitespace collapsed."""
    lines = raw.splitlines()
    fenced = _fence_flags(lines)
    found = []
    current = []

    def close():
        joined = " ".join(" ".join(current).split())
        if joined:
            found.append(joined)
        current.clear()

    in_fence = False
    for line, is_fenced in zip(lines, fenced):
        if is_fenced:
            if not in_fence:
                close()
                in_fence = True
            current.append(line)
            continue
        if in_fence:
            close()
            in_fence = False
        stripped = line.strip()
        if not stripped:
            close()
        elif _HEADING.match(line):
            close()
            current.append(line)
            close()
        elif stripped.startswith("|"):
            close()
            if not _TABLE_SEPARATOR.match(stripped):
                found.append(" ".join(stripped.split()))
        elif _LIST_ITEM.match(line):
            close()
            current.append(line)
        else:
            current.append(line)
    close()
    return found


def sentences(text):
    """Sentences of collapsed text, split after a full stop or semicolon."""
    return [part for part in re.split(r"(?<=[.;])\s+", " ".join(text.split())) if part]


def cells(row):
    """The cells of one table row, split on `|` outside inline code and not escaped."""
    parts = []
    current = []
    in_code = False
    for index, char in enumerate(row):
        if char == "`":
            in_code = not in_code
        if char == "|" and not in_code and (index == 0 or row[index - 1] != "\\"):
            parts.append("".join(current).strip())
            current = []
            continue
        current.append(char)
    parts.append("".join(current).strip())
    if parts and parts[0] == "":
        parts = parts[1:]
    if parts and parts[-1] == "":
        parts = parts[:-1]
    return parts


def step_cell(row):
    """The first cell of a table row, bold markers removed."""
    found = cells(row)
    return found[0].replace("*", "").strip() if found else ""


def full_run_rows(path):
    """The rows of a profile's Commands table whose Step cell names a full run."""
    raw = read_section(path.read_text(encoding="utf-8"), COMMANDS)
    return [
        unit
        for unit in units(raw)
        if unit.startswith("|") and re.search(r"\bfull run\b", step_cell(unit), re.IGNORECASE)
    ]


def any_matches(found, *patterns, flags=re.IGNORECASE):
    """True when one of `found` matches every pattern, case-insensitive by default."""
    return any(all(re.search(p, item, flags) for p in patterns) for item in found)


@pytest.fixture
def unit_matches():
    return any_matches


@pytest.fixture
def sentence_matches():
    """True when one sentence of the given text matches every pattern."""

    def matches(text, *patterns, flags=re.IGNORECASE):
        return any_matches(sentences(text), *patterns, flags=flags)

    return matches


@pytest.fixture
def run_tests_text():
    return RUN_TESTS_SKILL.read_text(encoding="utf-8")


@pytest.fixture
def run_tests_section_units(run_tests_text):
    """The units of one section of run-tests' SKILL.md."""

    def section(title):
        return units(read_section(run_tests_text, title))

    return section


@pytest.fixture
def run_tests_process_text(run_tests_text):
    return " ".join(read_section(run_tests_text, "process").split())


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
def ship_process_text(ship_text):
    return " ".join(read_section(ship_text, "process").split())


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
