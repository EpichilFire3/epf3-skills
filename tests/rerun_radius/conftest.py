"""Reading the instruction files and the `## Agent workflow` blocks behind the wide run.

Spec rerun-radius, Behaviour 30, 36, 37 and 38. Every seam is Markdown read as instructions by an
agent:

- skills/setup-skills/SKILL.md, section "Onboard": the onboarding template of the `## Agent
  workflow` block sits in a fenced block there.
- skills/sync-skills/SKILL.md, section "6. Onboard drift" (its step number may change).
- skills/implement-tests/profiles/python-pytest.md and typescript-jest.md, section "Commands, run by
  the orchestrator, never by the author", a table with columns Step, Command, If absent.

A section runs from its heading to the next heading of the same or a higher level; a `#` line inside
a fenced block is no heading. A unit is one prose paragraph, one heading, one list item, one table
row or one fenced block, whitespace collapsed. A table row's cells are split on `|` outside inline
code.
"""

import os
import re
import subprocess
import sys
import textwrap
from pathlib import Path
from typing import NamedTuple

import pytest

REPO = Path(__file__).resolve().parents[2]
SETUP_SKILL = REPO / "skills" / "setup-skills" / "SKILL.md"
SYNC_SKILL = REPO / "skills" / "sync-skills" / "SKILL.md"
PROFILES = {
    "python-pytest": REPO / "skills" / "implement-tests" / "profiles" / "python-pytest.md",
    "typescript-jest": REPO / "skills" / "implement-tests" / "profiles" / "typescript-jest.md",
}

COMMANDS = r"^commands, run by the orchestrator, never by the author$"
ONBOARD = r"^onboard$"
NOT_YET = r"^not yet$"
ONBOARD_DRIFT = r"^(\d+\.\s*)?onboard drift$"
AGENT_WORKFLOW_LINE = "## Agent workflow"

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


def _spans(lines, pattern):
    """(start, end) of every heading whose title matches `pattern`, through its section."""
    fenced = _fence_flags(lines)
    headings = [
        (index, match)
        for index, match in ((i, _HEADING.match(line)) for i, line in enumerate(lines))
        if match and not fenced[index]
    ]
    found = []
    for position, (index, match) in enumerate(headings):
        if not re.search(pattern, match.group(2).strip(), re.IGNORECASE):
            continue
        level = len(match.group(1))
        end = len(lines)
        for later, later_match in headings[position + 1 :]:
            if len(later_match.group(1)) <= level:
                end = later
                break
        found.append((index, end))
    return found


def sections_where(text, pattern):
    """The raw text under every heading whose title matches `pattern`."""
    lines = text.splitlines()
    return ["\n".join(lines[start + 1 : end]) for start, end in _spans(lines, pattern)]


def without_subsections(raw, pattern):
    """`raw` with every subsection whose heading matches `pattern`, heading included, cut out."""
    lines = raw.splitlines()
    cut = set()
    for start, end in _spans(lines, pattern):
        cut.update(range(start, end))
    return "\n".join(line for index, line in enumerate(lines) if index not in cut)


def fenced_blocks(raw):
    """The inner lines of every fenced block of `raw`, fence markers left out."""
    lines = raw.splitlines()
    blocks = []
    current = None
    fence = None
    for line in lines:
        marker = _FENCE.match(line)
        if marker and fence is None:
            fence = marker.group(1)[0]
            current = []
            continue
        if marker and marker.group(1)[0] == fence:
            blocks.append(current)
            fence = None
            current = None
            continue
        if current is not None:
            current.append(line)
    return blocks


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


def plain(unit):
    """`unit` with backticks and bold markers removed and whitespace collapsed."""
    return " ".join(unit.replace("`", "").replace("**", "").split())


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


def _command_rows(path):
    raw = "\n".join(sections_where(path.read_text(encoding="utf-8"), COMMANDS))
    return [
        unit
        for unit in units(raw)
        if unit.startswith("|") and cells(unit) and plain(cells(unit)[0]).lower() != "step"
    ]


def _onboard_raw():
    raw = "\n".join(sections_where(SETUP_SKILL.read_text(encoding="utf-8"), ONBOARD))
    return without_subsections(raw, NOT_YET)


def _entries(lines):
    """The entries of a fenced block's lines: a line indented deeper than the entry it follows, and
    not starting a list item, continues that entry; a blank line ends an entry. Stripped."""
    found = []
    base = None
    for line in lines:
        if not line.strip():
            base = None
            continue
        indent = len(line) - len(line.lstrip())
        if found and base is not None and indent > base and not _LIST_ITEM.match(line):
            found[-1] = found[-1] + " " + line.strip()
            continue
        found.append(line.strip())
        base = indent
    return found


@pytest.fixture
def onboard_template_entries():
    """The entries of the fenced block or blocks in setup-skills' Onboard section (its Not yet
    subsection cut out) that carry a `## Agent workflow` line, in order."""
    return [
        entry
        for block in fenced_blocks(_onboard_raw())
        if any(line.strip() == AGENT_WORKFLOW_LINE for line in block)
        for entry in _entries(block)
    ]


@pytest.fixture
def onboard_prose_units():
    """Plain units of setup-skills' Onboard section outside its fenced blocks."""
    return [plain(unit) for unit in units(_onboard_raw()) if not _FENCE.match(unit)]


@pytest.fixture
def onboard_drift_units():
    """Plain units of sync-skills' Onboard drift section."""
    text = SYNC_SKILL.read_text(encoding="utf-8")
    return [plain(unit) for raw in sections_where(text, ONBOARD_DRIFT) for unit in units(raw)]


@pytest.fixture(params=sorted(PROFILES), ids=sorted(PROFILES))
def profile_rows(request):
    """The Commands table rows of one stack profile, header rows left out, each split into its
    plain cells."""
    return [[plain(cell) for cell in cells(row)] for row in _command_rows(PROFILES[request.param])]


# The radius selector, run as a program in throwaway git repositories.
#
# Spec rerun-radius, Behaviour 1 to 11, 15, Failure 39, 40, 45. Script seam:
# `python3 skills/run-tests/radius.py --base REV --head REV [--failing ID...]`, run from inside the
# repository it selects for. Every test builds its own repository under tmp_path, with no global or
# system git config, commits a base and a head, and reads stdout. The checkout is left at the head.
#
# A test counts as run when the line(s) of stdout naming `pytest` (the command) carry its node id,
# its file, or a directory holding it. Node ids are relative to the repo root.

RADIUS_SCRIPT = REPO / "skills" / "run-tests" / "radius.py"
RADIUS_TIMEOUT_S = 120

_BEFORE = r"(?<![\w./:-])"
_AFTER = r"(?![\w./\[-])(?!::)"


class Radius(NamedTuple):
    returncode: int
    raw: bytes
    stdout: str
    stderr: str


@pytest.fixture
def radius_env(tmp_path):
    """An environment where git reads no user, global or system config, inherits no repository, and
    looks for none above tmp_path. PYTHONHASHSEED is dropped so each run gets its own hash seed."""
    home = tmp_path / "home"
    home.mkdir()
    env = dict(os.environ)
    for name in (
        "GIT_DIR",
        "GIT_WORK_TREE",
        "GIT_INDEX_FILE",
        "GIT_COMMON_DIR",
        "GIT_CEILING_DIRECTORIES",
        "PYTHONHASHSEED",
    ):
        env.pop(name, None)
    env["HOME"] = str(home)
    env["XDG_CONFIG_HOME"] = str(home / ".config")
    env["GIT_CONFIG_NOSYSTEM"] = "1"
    env["GIT_CONFIG_GLOBAL"] = os.devnull
    env["GIT_CEILING_DIRECTORIES"] = str(tmp_path)
    env["GIT_AUTHOR_NAME"] = "radius test"
    env["GIT_AUTHOR_EMAIL"] = "radius@example.invalid"
    env["GIT_COMMITTER_NAME"] = "radius test"
    env["GIT_COMMITTER_EMAIL"] = "radius@example.invalid"
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    return env


@pytest.fixture
def scratch_git(radius_env):
    """Run one git command in `where`; return its stripped stdout. Raises when git fails."""

    def run(where, *args):
        done = subprocess.run(
            ["git", *args],
            cwd=str(where),
            env=radius_env,
            text=True,
            capture_output=True,
            timeout=RADIUS_TIMEOUT_S,
        )
        if done.returncode != 0:
            raise RuntimeError(f"git {' '.join(args)} failed: {done.stderr.strip()}")
        return done.stdout.strip()

    return run


@pytest.fixture
def scratch_repo(tmp_path, scratch_git):
    """A fresh repository on branch main, with no commit yet."""
    path = tmp_path / "repo"
    path.mkdir()
    scratch_git(path, "-c", "init.defaultBranch=main", "init", "-q")
    return path


def write_files(root, files):
    """Write `files`, {repo path: text}, under `root`; text is dedented and loses its leading newline."""
    for relative, text in files.items():
        target = root / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(textwrap.dedent(text).lstrip("\n"), encoding="utf-8")


@pytest.fixture
def base_and_head(scratch_repo, scratch_git):
    """Commit `base_files`, then write `head_files` over them and commit again; return (base, head)."""

    def commit(files, message):
        write_files(scratch_repo, files)
        scratch_git(scratch_repo, "add", "-A")
        scratch_git(scratch_repo, "commit", "-q", "--allow-empty", "-m", message)
        return scratch_git(scratch_repo, "rev-parse", "HEAD")

    def make(base_files, head_files):
        return commit(base_files, "base"), commit(head_files, "head")

    return make


@pytest.fixture
def run_radius(scratch_repo, radius_env):
    """Run radius.py with `--base base --head head`, plus `--failing *failing` when given, in the
    scratch repository or in `where`; return its exit code, raw stdout, decoded stdout and stderr."""

    def run(base, head, *failing, where=None):
        command = [sys.executable, str(RADIUS_SCRIPT), "--base", base, "--head", head]
        if failing:
            command += ["--failing", *failing]
        done = subprocess.run(
            command,
            cwd=str(where or scratch_repo),
            env=radius_env,
            capture_output=True,
            timeout=RADIUS_TIMEOUT_S,
        )
        return Radius(
            done.returncode,
            done.stdout,
            done.stdout.decode("utf-8", "replace"),
            done.stderr.decode("utf-8", "replace"),
        )

    return run


def command_text(stdout):
    """The line or lines of stdout naming pytest: the command the stage runs."""
    return "\n".join(line for line in stdout.splitlines() if re.search(r"\bpytest\b", line))


def _ancestors(path):
    parts = path.split("/")
    return ["/".join(parts[:index]) for index in range(1, len(parts))]


def _target(target):
    """The pattern of `target` itself: a node id exactly, or a file with or without a node id."""
    file, separator, _ = target.partition("::")
    if separator:
        return re.escape(target)
    return re.escape(file) + r"(?:::\S+)?"


def _runs(command, target):
    """Whether `command` runs `target`: the target itself, its bare file, or a directory holding it."""
    file = target.partition("::")[0]
    alternatives = [_target(target), re.escape(file)]
    alternatives += [re.escape(directory) + "/?" for directory in _ancestors(file)]
    pattern = _BEFORE + "(?:" + "|".join(alternatives) + ")" + _AFTER
    return re.search(pattern, command) is not None


@pytest.fixture
def ran_among():
    """The candidates, in their given order, that the printed pytest command runs."""

    def among(stdout, candidates):
        command = command_text(stdout)
        return [candidate for candidate in candidates if _runs(command, candidate)]

    return among


@pytest.fixture
def selection_line():
    """The first stdout line starting with `Selection`, whitespace collapsed; empty when there is none."""

    def line(stdout):
        for raw in stdout.splitlines():
            if re.match(r"\s*Selection\b", raw):
                return " ".join(raw.split())
        return ""

    return line


@pytest.fixture
def rules_beside():
    """The set of texts printed beside `target` on stdout lines other than the command: each such
    line with the target's tokens cut out, whitespace collapsed, empty texts left out."""

    def rules(stdout, target):
        pattern = _BEFORE + _target(target) + _AFTER
        found = set()
        for line in stdout.splitlines():
            if re.search(r"\bpytest\b", line) or not re.search(pattern, line):
                continue
            rest = " ".join(re.sub(pattern, " ", line).split())
            if rest:
                found.add(rest)
        return found

    return rules


@pytest.fixture
def first_line_naming():
    """The first stdout line holding `path` as a whole token; empty when there is none."""

    def line(stdout, path):
        pattern = _BEFORE + re.escape(path) + _AFTER
        for raw in stdout.splitlines():
            if re.search(pattern, raw):
                return raw
        return ""

    return line
