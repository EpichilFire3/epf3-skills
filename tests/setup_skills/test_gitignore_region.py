"""Install's marked .gitignore region: written, rewritten in place, removed, and left uncommitted.

Expected values come from spec epf3-root Behaviour 13 (one marked region, rewritten in place on every
run, holding the epf3 working files block with `.worktrees/`, `.trail/`, `graft/` and the `.claude/`
rules, the temp files block, and the python and node caches blocks under Onboard's stack conditions;
lines outside it never change), Behaviour 14 (the edit stays uncommitted, the report names
`.gitignore` as the file to commit, Install's tracked-change check exempts the region), Behaviour 14a
(remove mode takes the region out, keeps every other line, leaves the edit uncommitted), Behaviour 15
(nothing written to `.git/info/exclude`, Onboard writes no `.gitignore`), and ticket ER-03's criteria.

The block lines are the ones the Onboard tests beside this file copied from skills/setup-skills/SKILL.md;
the working-folder lines are left to the template, since ER-04 changes them. "The template" is the rule
lines of the fenced `gitignore` blocks under `### The `.gitignore` region` in that SKILL.md, the one
copy. Region contents are compared as sorted rule lines (no comments, no blank lines): the spec states
no order inside the region.

Seams (ledger Bundle): `python3 setup.py <repo>` and `python3 setup.py --remove <repo>` run end to end
in an environment built from scratch (temporary HOME, CLAUDE_CONFIG_DIR and XDG_CACHE_HOME, a PATH
holding only git and python3); status_lines(repo) and onboard_items(repo) loaded from setup.py by path.
"""

import importlib.util
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
SETUP_PATH = REPO / "skills" / "setup-skills" / "setup.py"
SETUP_SKILL = REPO / "skills" / "setup-skills" / "SKILL.md"
GIT_BIN = shutil.which("git")

_spec = importlib.util.spec_from_file_location("epf3_setup_skills_setup_region", SETUP_PATH)
setup = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(setup)

START = setup.REGION_START.strip()
END = setup.REGION_END.strip()

GIT = (
    GIT_BIN,
    "-c",
    "user.name=epf3 test",
    "-c",
    "user.email=epf3-test@example.invalid",
    "-c",
    "commit.gpgsign=false",
    "-c",
    "init.defaultBranch=main",
)

WORKING_RULES = [".worktrees/", ".trail/", "graft/", ".claude/*", "!.claude/settings.json", "!.claude/rules/"]
TEMP_LINES = ["tmp/", "temp/", "*.tmp", "*.swp", "*.swo", "*~", "nohup.out"]
PYTHON_LINES = [
    "__pycache__/",
    "*.py[cod]",
    ".venv/",
    ".pytest_cache/",
    ".hypothesis/",
    ".ruff_cache/",
    ".mypy_cache/",
    ".coverage",
    "htmlcov/",
    "*.egg-info/",
]
NODE_LINES = ["node_modules/", "coverage/", "*.tsbuildinfo", ".eslintcache"]

FULL_BODY = [
    "# epf3 working files",
    *WORKING_RULES,
    "# temp files",
    *TEMP_LINES,
    "# python caches",
    *PYTHON_LINES,
    "# node caches",
    *NODE_LINES,
]

PREFIX = ["# repo's own", "dist/", ""]
SUFFIX = ["", "secrets.env", "/local-notes.md"]
USER_GITIGNORE = "# repo's own\ndist/\n\nsecrets.env\n"

PYTHON_AND_NODE = {"pyproject.toml": "", "package.json": "{}\n"}

EXCLUDE_TEXT = "# the repo's own exclude\nlocal-scratch/\n"

_HEADING = re.compile(r"^(#{1,6})\s+(.*?)\s*#*\s*$")
_FENCE = re.compile(r"^\s*(`{3,}|~{3,})\s*(\S*)")


@pytest.fixture
def machine(tmp_path, monkeypatch):
    """The environment every setup run sees: nothing of the real machine."""
    home = tmp_path / "home"
    config = home / ".claude"
    config.mkdir(parents=True)
    cache = tmp_path / "cache"
    cache.mkdir()
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    (bin_dir / "git").symlink_to(GIT_BIN)
    (bin_dir / "python3").symlink_to(os.path.realpath(sys.executable))
    env = {
        "HOME": str(home),
        "CLAUDE_CONFIG_DIR": str(config),
        "XDG_CACHE_HOME": str(cache),
        "PATH": str(bin_dir),
        "GIT_CONFIG_GLOBAL": "/dev/null",
        "GIT_CONFIG_NOSYSTEM": "1",
        "PYTHONDONTWRITEBYTECODE": "1",
        "EPF3_FRONTEND": "0",
        "LANG": "C.UTF-8",
    }
    for name in (
        "GIT_DIR",
        "GIT_WORK_TREE",
        "GIT_INDEX_FILE",
        "GIT_COMMON_DIR",
        "CLAUDE_PROJECT_DIR",
        "CLAUDE_CODE_SUBAGENT_MODEL",
        "EPF3_HOOKS",
        "EPF3_FORCE_COPY",
    ):
        monkeypatch.delenv(name, raising=False)
    for name, value in env.items():
        monkeypatch.setenv(name, value)
    return env


def _git(env, *args):
    return subprocess.run(
        [*GIT, *args], env=env, check=True, capture_output=True, text=True, timeout=60
    ).stdout


@pytest.fixture
def repo(tmp_path, machine):
    """A clean GitHub-origin repo with one tracked README.md, no stack signal, and one commit."""
    root = tmp_path / "repo"
    _git(machine, "init", "-q", "-b", "main", str(root))
    _git(machine, "-C", str(root), "remote", "add", "origin", "git@github.com:example-owner/example-repo.git")
    (root / "README.md").write_text("example\n")
    _git(machine, "-C", str(root), "add", "README.md")
    _git(machine, "-C", str(root), "commit", "-q", "-m", "start")
    return root.resolve()


def _commit(env, repo, files):
    """Write `files` (name to text) and commit them; nothing when `files` is empty."""
    for name, text in files.items():
        path = repo / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    if files:
        _git(env, "-C", str(repo), "add", *files)
        _git(env, "-C", str(repo), "commit", "-q", "-m", "arrange")


def _setup(env, repo, *args):
    return subprocess.run(
        [sys.executable, str(SETUP_PATH), *args, str(repo)],
        cwd=str(repo),
        env=env,
        capture_output=True,
        text=True,
        check=False,
        timeout=600,
    )


def _install(env, repo):
    return _setup(env, repo)


def _remove(env, repo):
    return _setup(env, repo, "--remove")


def _output(completed):
    return f"exit {completed.returncode}\nstdout:\n{completed.stdout}\nstderr:\n{completed.stderr}"


def _text(lines):
    return "\n".join(lines) + "\n"


def _with_region(body):
    """A .gitignore with the repo's own lines on both sides of a region holding `body`."""
    return _text([*PREFIX, START, *body, END, *SUFFIX])


def _body_without(line):
    return [entry for entry in FULL_BODY if entry != line]


def _gitignore(repo):
    path = repo / ".gitignore"
    return path.read_text(encoding="utf-8") if path.exists() else ""


def _marker_indexes(lines, marker):
    return [index for index, line in enumerate(lines) if line.strip() == marker]


def _region_lines(text):
    lines = text.splitlines()
    starts = _marker_indexes(lines, START)
    ends = _marker_indexes(lines, END)
    if not starts or not ends:
        return []
    return lines[starts[0] + 1 : ends[0]]


def _outside_parts(text):
    """The lines before the region's start marker and after its end marker."""
    lines = text.splitlines()
    starts = _marker_indexes(lines, START)
    ends = _marker_indexes(lines, END)
    if not starts or not ends:
        return lines, []
    return lines[: starts[0]], lines[ends[0] + 1 :]


def _outside_nonblank(text):
    before, after = _outside_parts(text)
    return [line for line in before + after if line.strip()]


def _marker_counts(text):
    lines = text.splitlines()
    return len(_marker_indexes(lines, START)), len(_marker_indexes(lines, END))


def _rules(lines):
    return sorted(line.strip() for line in lines if line.strip() and not line.strip().startswith("#"))


def _region_rules(repo):
    return _rules(_region_lines(_gitignore(repo)))


def _trimmed(lines):
    """`lines` without trailing blank lines."""
    end = len(lines)
    while end and not lines[end - 1].strip():
        end -= 1
    return lines[:end]


def _template_rules():
    """The rule lines of the `gitignore` fences under `### The `.gitignore` region` in SKILL.md."""
    lines = SETUP_SKILL.read_text(encoding="utf-8").splitlines()
    found = []
    level = None
    fence = None
    kind = ""
    for line in lines:
        marker = _FENCE.match(line)
        if fence is not None:
            if marker and marker.group(1)[0] == fence and not marker.group(2):
                fence = None
            elif level is not None and kind == "gitignore":
                found.append(line)
            continue
        if marker:
            fence, kind = marker.group(1)[0], marker.group(2)
            continue
        heading = _HEADING.match(line)
        if not heading:
            continue
        if level is not None and len(heading.group(1)) <= level:
            break
        if re.fullmatch(r"The `\.gitignore` region", heading.group(2).strip()):
            level = len(heading.group(1))
    return _rules(found)


def _tracked_changes(env, repo):
    """The paths of tracked files with uncommitted changes, staged or not."""
    status = _git(env, "-C", str(repo), "status", "--porcelain", "--untracked-files=no")
    return [line[3:] for line in status.splitlines()]


# AC1: a region lacking a template line is rewritten to the template, and nothing outside it changes.


@pytest.mark.parametrize(
    "missing",
    ["graft/", ".hypothesis/", "node_modules/", "*.swp", "!.claude/rules/"],
    ids=["graft", "hypothesis", "node_modules", "swp", "claude_rules_negation"],
)
def test_install_restores_the_template_line_the_region_lacks(machine, repo, missing):
    _commit(machine, repo, {**PYTHON_AND_NODE, ".gitignore": _with_region(_body_without(missing))})

    completed = _install(machine, repo)

    assert missing in _region_rules(repo), _output(completed)


def test_install_rewrites_a_region_lacking_a_line_to_match_the_template(machine, repo):
    _commit(machine, repo, {**PYTHON_AND_NODE, ".gitignore": _with_region(_body_without("graft/"))})

    completed = _install(machine, repo)

    assert _region_rules(repo) == _template_rules(), _output(completed)


def test_install_leaves_the_lines_before_and_after_the_region_unchanged(machine, repo):
    _commit(machine, repo, {**PYTHON_AND_NODE, ".gitignore": _with_region(_body_without("graft/"))})

    completed = _install(machine, repo)

    assert _outside_parts(_gitignore(repo)) == (
        ["# repo's own", "dist/", ""],
        ["", "secrets.env", "/local-notes.md"],
    ), _output(completed)


def test_install_drops_a_line_the_template_does_not_have_from_the_region(machine, repo):
    _commit(machine, repo, {**PYTHON_AND_NODE, ".gitignore": _with_region([*FULL_BODY, ".old-folder/"])})

    completed = _install(machine, repo)

    assert ".old-folder/" not in _region_rules(repo), _output(completed)


def test_install_keeps_one_region_in_a_gitignore_that_has_one(machine, repo):
    _commit(machine, repo, {**PYTHON_AND_NODE, ".gitignore": _with_region(_body_without("graft/"))})

    completed = _install(machine, repo)

    assert _marker_counts(_gitignore(repo)) == (1, 1), _output(completed)


def test_second_install_leaves_gitignore_byte_identical(machine, repo):
    _commit(machine, repo, {".gitignore": USER_GITIGNORE})
    _install(machine, repo)
    first = (repo / ".gitignore").read_bytes()

    completed = _install(machine, repo)

    assert (repo / ".gitignore").read_bytes() == first, _output(completed)


# AC2: with no region, Install adds one holding graft/, and leaves .git/info/exclude alone.

NO_REGION_STATES = [{}, {".gitignore": ""}, {".gitignore": "dist/\nsecrets.env\n"}]
NO_REGION_IDS = ["gitignore_absent", "gitignore_empty", "user_lines"]


@pytest.mark.parametrize("files", NO_REGION_STATES, ids=NO_REGION_IDS)
def test_install_adds_a_region_holding_graft(machine, repo, files):
    _commit(machine, repo, files)

    completed = _install(machine, repo)

    assert "graft/" in _region_rules(repo), _output(completed)


@pytest.mark.parametrize("files", NO_REGION_STATES, ids=NO_REGION_IDS)
def test_install_adds_the_region_once(machine, repo, files):
    _commit(machine, repo, files)

    completed = _install(machine, repo)

    assert _marker_counts(_gitignore(repo)) == (1, 1), _output(completed)


@pytest.mark.parametrize(
    "original",
    ["dist/\nsecrets.env\n", "dist/\nsecrets.env"],
    ids=["trailing_newline", "no_trailing_newline"],
)
def test_install_adding_the_region_keeps_the_repos_own_lines(machine, repo, original):
    _commit(machine, repo, {".gitignore": original})

    completed = _install(machine, repo)

    assert _outside_nonblank(_gitignore(repo)) == ["dist/", "secrets.env"], _output(completed)


def test_install_leaves_git_info_exclude_unchanged(machine, repo):
    exclude = repo / ".git" / "info" / "exclude"
    exclude.parent.mkdir(parents=True, exist_ok=True)
    exclude.write_text(EXCLUDE_TEXT, encoding="utf-8")

    completed = _install(machine, repo)

    assert exclude.read_text(encoding="utf-8") == "# the repo's own exclude\nlocal-scratch/\n", _output(
        completed
    )


def test_region_carries_the_working_files_rules_and_the_temp_files_block(machine, repo):
    completed = _install(machine, repo)

    expected = sorted(WORKING_RULES + TEMP_LINES)
    assert sorted(set(expected) & set(_region_rules(repo))) == expected, _output(completed)


@pytest.mark.parametrize(
    ("tracked", "expected"),
    [
        ({}, []),
        ({"pyproject.toml": ""}, sorted(PYTHON_LINES)),
        ({"package.json": "{}\n"}, sorted(NODE_LINES)),
        ({"main.py": "", "index.ts": ""}, sorted(PYTHON_LINES + NODE_LINES)),
    ],
    ids=["no_stack", "pyproject_toml", "package_json", "tracked_py_and_ts"],
)
def test_region_cache_blocks_follow_the_repos_stack(machine, repo, tracked, expected):
    _commit(machine, repo, tracked)

    completed = _install(machine, repo)

    assert sorted(set(PYTHON_LINES + NODE_LINES) & set(_region_rules(repo))) == expected, _output(completed)


# AC3: the edit is uncommitted, the report names .gitignore, and the tracked-change check exempts it.


def test_install_leaves_head_where_it_was(machine, repo):
    _commit(machine, repo, {".gitignore": USER_GITIGNORE})
    head = _git(machine, "-C", str(repo), "rev-parse", "HEAD")

    completed = _install(machine, repo)

    assert _git(machine, "-C", str(repo), "rev-parse", "HEAD") == head, _output(completed)


def test_install_changes_no_tracked_file_but_gitignore(machine, repo):
    _commit(machine, repo, {".gitignore": USER_GITIGNORE})

    completed = _install(machine, repo)

    assert _tracked_changes(machine, repo) == [".gitignore"], _output(completed)


def test_install_report_names_gitignore_as_the_file_to_commit(machine, repo):
    _commit(machine, repo, {".gitignore": USER_GITIGNORE})

    completed = _install(machine, repo)

    naming = [
        line
        for line in completed.stdout.splitlines()
        if ".gitignore" in line and re.search(r"\bcommit", line, re.IGNORECASE)
    ]
    assert naming != [], _output(completed)


def test_tracked_change_check_is_silent_on_a_region_edit(machine, repo):
    _commit(machine, repo, {".gitignore": _with_region(FULL_BODY)})
    (repo / ".gitignore").write_text(_with_region(_body_without("graft/")), encoding="utf-8")

    lines = setup.status_lines(repo)

    assert list(lines) == []


def test_tracked_change_check_reports_another_tracked_file_beside_a_region_edit(machine, repo):
    _commit(machine, repo, {".gitignore": _with_region(FULL_BODY)})
    (repo / ".gitignore").write_text(_with_region(_body_without("graft/")), encoding="utf-8")
    (repo / "README.md").write_text("changed\n", encoding="utf-8")

    lines = setup.status_lines(repo)

    assert ["README.md" in line for line in lines] == [True]


# AC4: remove mode takes the region out, keeps every other line, and leaves the edit uncommitted.


def test_remove_takes_the_region_out_of_gitignore(machine, repo):
    _commit(machine, repo, {".gitignore": USER_GITIGNORE})
    _install(machine, repo)

    completed = _remove(machine, repo)

    assert _marker_counts(_gitignore(repo)) == (0, 0), _output(completed)


def test_remove_keeps_every_other_line(machine, repo):
    _commit(machine, repo, {".gitignore": USER_GITIGNORE})
    _install(machine, repo)

    completed = _remove(machine, repo)

    assert _trimmed(_gitignore(repo).splitlines()) == ["# repo's own", "dist/", "", "secrets.env"], _output(
        completed
    )


def test_remove_keeps_the_lines_on_both_sides_of_a_region(machine, repo):
    _commit(machine, repo, {".gitignore": _with_region(FULL_BODY)})
    _install(machine, repo)

    completed = _remove(machine, repo)

    assert [line for line in _gitignore(repo).splitlines() if line.strip()] == [
        "# repo's own",
        "dist/",
        "secrets.env",
        "/local-notes.md",
    ], _output(completed)


def test_remove_leaves_its_edit_uncommitted(machine, repo):
    _commit(machine, repo, {".gitignore": USER_GITIGNORE})
    _install(machine, repo)
    _git(machine, "-C", str(repo), "add", ".gitignore")
    _git(machine, "-C", str(repo), "commit", "-q", "-m", "commit the region")

    completed = _remove(machine, repo)

    assert _tracked_changes(machine, repo) == [".gitignore"], _output(completed)


# AC5: Onboard writes no .gitignore lines, so its items name no .gitignore.


@pytest.mark.parametrize(
    "files",
    [{"app.py": ""}, {"app.py": "", ".gitignore": "dist/\n"}],
    ids=["gitignore_absent", "user_lines_only"],
)
def test_onboard_items_name_no_gitignore_item(machine, repo, files):
    _commit(machine, repo, files)

    items = setup.onboard_items(repo)

    assert [item for item in items if ".gitignore" in item] == []
