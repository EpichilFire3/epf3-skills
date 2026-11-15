"""gitignore_missing(repo): the Onboard .gitignore block lines a repo lacks.

Expected lines are the fences of skills/setup-skills/SKILL.md, Onboard step 3, copied verbatim.
"""

import importlib.util
import subprocess
from pathlib import Path

import pytest

SETUP_PATH = Path(__file__).resolve().parents[2] / "skills" / "setup-skills" / "setup.py"
_spec = importlib.util.spec_from_file_location("epf3_setup_skills_setup", SETUP_PATH)
setup = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(setup)


EPF3_LINES = [
    ".brainstorm/",
    ".research/",
    ".experiment/",
    ".recon/",
    ".spec/",
    ".implement/",
    ".implement-tests/",
    ".run-tests/",
    ".wizard/",
    ".devops/",
    ".ship/",
    ".diagnose/",
    ".dispatch/",
    ".oneshot/",
    ".worktrees/",
    ".trail/",
    ".claude/*",
    "!.claude/settings.json",
    "!.claude/rules/",
]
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

EPF3_BLOCK = ["# epf3 working files", *EPF3_LINES]
TEMP_BLOCK = ["# temp files", *TEMP_LINES]
PYTHON_BLOCK = ["# python caches", *PYTHON_LINES]
NODE_BLOCK = ["# node caches", *NODE_LINES]


def _git(repo, *args):
    subprocess.run(["git", *args], cwd=repo, check=True, capture_output=True)


def _write(repo, name, text=""):
    path = repo / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def _track(repo, *names):
    for name in names:
        _write(repo, name)
    if names:
        _git(repo, "add", *names)


def _write_gitignore(repo, lines):
    (repo / ".gitignore").write_text("\n".join(lines) + "\n")


def _rules(lines):
    return sorted(line for line in lines if line.strip() and not line.startswith("#"))


@pytest.fixture
def repo(tmp_path):
    _git(tmp_path, "init", "-q")
    return tmp_path


def test_gitignore_missing_lists_every_base_line_when_gitignore_is_absent(repo):
    result = setup.gitignore_missing(repo)

    assert _rules(result) == sorted(EPF3_LINES + TEMP_LINES)


def test_gitignore_missing_lists_every_base_line_when_gitignore_is_empty(repo):
    (repo / ".gitignore").write_text("")

    result = setup.gitignore_missing(repo)

    assert _rules(result) == sorted(EPF3_LINES + TEMP_LINES)


@pytest.mark.parametrize(
    "tracked",
    [
        ["pyproject.toml"],
        ["requirements.txt"],
        ["main.py"],
        ["pkg/sub/mod.py"],
    ],
    ids=["pyproject_toml", "requirements_txt", "tracked_py_at_root", "tracked_py_in_subdir"],
)
def test_gitignore_missing_lists_python_caches_block_for_a_python_repo(repo, tracked):
    _track(repo, *tracked)
    _write_gitignore(repo, EPF3_BLOCK + TEMP_BLOCK + ["# python caches"])

    result = setup.gitignore_missing(repo)

    assert sorted(result) == sorted(PYTHON_LINES)


@pytest.mark.parametrize(
    "tracked",
    [
        ["package.json"],
        ["tsconfig.json"],
        ["index.ts"],
        ["src/ui/view.tsx"],
    ],
    ids=["package_json", "tsconfig_json", "tracked_ts", "tracked_tsx_in_subdir"],
)
def test_gitignore_missing_lists_node_caches_block_for_a_typescript_or_node_repo(repo, tracked):
    _track(repo, *tracked)
    _write_gitignore(repo, EPF3_BLOCK + TEMP_BLOCK + ["# node caches"])

    result = setup.gitignore_missing(repo)

    assert sorted(result) == sorted(NODE_LINES)


def test_gitignore_missing_lists_both_cache_blocks_for_a_python_and_node_repo(repo):
    _track(repo, "pyproject.toml", "package.json")
    _write_gitignore(repo, EPF3_BLOCK + TEMP_BLOCK + ["# python caches", "# node caches"])

    result = setup.gitignore_missing(repo)

    assert sorted(result) == sorted(PYTHON_LINES + NODE_LINES)


def test_gitignore_missing_ignores_an_untracked_py_file(repo):
    _write(repo, "scratch.py")
    _write_gitignore(repo, EPF3_BLOCK + TEMP_BLOCK)

    result = setup.gitignore_missing(repo)

    assert sorted(result) == []


@pytest.mark.parametrize(
    "absent",
    [
        ".brainstorm/",
        ".implement-tests/",
        ".claude/*",
        "!.claude/rules/",
        "*~",
        "nohup.out",
        "*.py[cod]",
        ".venv/",
        "node_modules/",
        ".eslintcache",
    ],
    ids=[
        "epf3_first_line",
        "epf3_dir",
        "epf3_glob",
        "epf3_negation",
        "temp_tilde",
        "temp_nohup",
        "python_char_class",
        "python_venv",
        "node_first_line",
        "node_last_line",
    ],
)
def test_gitignore_missing_lists_only_the_one_absent_line(repo, absent):
    _track(repo, "pyproject.toml", "package.json")
    every_line = EPF3_BLOCK + TEMP_BLOCK + PYTHON_BLOCK + NODE_BLOCK
    _write_gitignore(repo, [line for line in every_line if line != absent])

    result = setup.gitignore_missing(repo)

    assert sorted(result) == [absent]


def test_python_caches_block_includes_hypothesis(repo):
    _track(repo, "app.py")
    pre_102_python_block = [line for line in PYTHON_BLOCK if line != ".hypothesis/"]
    _write_gitignore(repo, EPF3_BLOCK + TEMP_BLOCK + pre_102_python_block)

    result = setup.gitignore_missing(repo)

    assert sorted(result) == [".hypothesis/"]


@pytest.mark.parametrize(
    ("tracked", "gitignore_lines"),
    [
        ([], EPF3_BLOCK + TEMP_BLOCK),
        (["pyproject.toml"], EPF3_BLOCK + TEMP_BLOCK + PYTHON_BLOCK),
        (["package.json"], EPF3_BLOCK + TEMP_BLOCK + NODE_BLOCK),
        (["main.py", "index.ts"], EPF3_BLOCK + TEMP_BLOCK + PYTHON_BLOCK + NODE_BLOCK),
    ],
    ids=["base_only", "python", "node", "python_and_node"],
)
def test_gitignore_missing_lists_nothing_when_every_applicable_block_is_covered(
    repo, tracked, gitignore_lines
):
    _track(repo, *tracked)
    _write_gitignore(repo, gitignore_lines)

    result = setup.gitignore_missing(repo)

    assert sorted(result) == []


def test_gitignore_missing_lists_nothing_when_lines_appear_in_another_order(repo):
    _track(repo, "pyproject.toml", "package.json")
    _write_gitignore(repo, list(reversed(EPF3_BLOCK + TEMP_BLOCK + PYTHON_BLOCK + NODE_BLOCK)))

    result = setup.gitignore_missing(repo)

    assert sorted(result) == []


def test_gitignore_missing_does_not_report_the_repos_own_lines(repo):
    _track(repo, "pyproject.toml")
    own_lines = ["# repo's own", "dist/", "secrets.env", "/local-notes.md"]
    _write_gitignore(repo, own_lines + EPF3_BLOCK + TEMP_BLOCK + PYTHON_BLOCK)

    result = setup.gitignore_missing(repo)

    assert sorted(result) == []


def test_gitignore_missing_does_not_count_a_commented_out_line_as_present(repo):
    _track(repo, "app.py")
    python_block = [
        "# python caches",
        "__pycache__/",
        "*.py[cod]",
        ".venv/",
        ".pytest_cache/",
        "# .hypothesis/",
        ".ruff_cache/",
        ".mypy_cache/",
        ".coverage",
        "htmlcov/",
        "*.egg-info/",
    ]
    _write_gitignore(repo, EPF3_BLOCK + TEMP_BLOCK + python_block)

    result = setup.gitignore_missing(repo)

    assert sorted(result) == [".hypothesis/"]
