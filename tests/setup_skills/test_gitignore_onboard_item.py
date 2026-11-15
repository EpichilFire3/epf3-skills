"""The .gitignore onboard item: onboard_items(repo) and the `onboard` lines of setup.py --check.

Block lines are the fences of skills/setup-skills/SKILL.md, Onboard step 3, copied verbatim.
"""

import importlib.util
import subprocess
import sys
from pathlib import Path

import pytest

SETUP_PATH = Path(__file__).resolve().parents[2] / "skills" / "setup-skills" / "setup.py"
_spec = importlib.util.spec_from_file_location("epf3_setup_skills_setup_onboard", SETUP_PATH)
setup = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(setup)


EPF3_BLOCK = [
    "# epf3 working files",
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
TEMP_BLOCK = ["# temp files", "tmp/", "temp/", "*.tmp", "*.swp", "*.swo", "*~", "nohup.out"]
PYTHON_BLOCK = [
    "# python caches",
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
PYTHON_BLOCK_LACKING_TWO = [
    "# python caches",
    "__pycache__/",
    "*.py[cod]",
    ".pytest_cache/",
    ".ruff_cache/",
    ".mypy_cache/",
    ".coverage",
    "htmlcov/",
    "*.egg-info/",
]


def _git(repo, *args):
    subprocess.run(["git", *args], cwd=repo, check=True, capture_output=True)


def _write_gitignore(repo, lines):
    (repo / ".gitignore").write_text("\n".join(lines) + "\n")


def _check_onboard_lines(repo):
    completed = subprocess.run(
        [sys.executable, str(SETUP_PATH), "--check", str(repo)],
        capture_output=True,
        text=True,
        check=False,
    )
    return [line.strip() for line in completed.stdout.splitlines() if line.strip().startswith("onboard")]


@pytest.fixture
def python_repo(tmp_path):
    _git(tmp_path, "init", "-q")
    _git(tmp_path, "remote", "add", "origin", "git@github.com:example-owner/example-repo.git")
    (tmp_path / "app.py").write_text("")
    _git(tmp_path, "add", "app.py")
    return tmp_path


@pytest.mark.parametrize("missing", [".hypothesis/", ".venv/"], ids=["hypothesis", "venv"])
def test_onboard_items_lists_a_missing_gitignore_line(python_repo, missing):
    _write_gitignore(python_repo, EPF3_BLOCK + TEMP_BLOCK + PYTHON_BLOCK_LACKING_TWO)

    items = setup.onboard_items(python_repo)

    assert any(".gitignore" in item and missing in item for item in items)


def test_onboard_items_has_no_gitignore_item_when_every_applicable_block_is_covered(python_repo):
    _write_gitignore(python_repo, EPF3_BLOCK + TEMP_BLOCK + PYTHON_BLOCK)

    items = setup.onboard_items(python_repo)

    assert [item for item in items if ".gitignore" in item] == []


@pytest.mark.parametrize("missing", [".hypothesis/", ".venv/"], ids=["hypothesis", "venv"])
def test_check_prints_a_missing_gitignore_line_as_an_onboard_line(python_repo, missing):
    _write_gitignore(python_repo, EPF3_BLOCK + TEMP_BLOCK + PYTHON_BLOCK_LACKING_TWO)

    onboard_lines = _check_onboard_lines(python_repo)

    assert any(".gitignore" in line and missing in line for line in onboard_lines)


def test_check_prints_no_gitignore_onboard_line_when_every_applicable_block_is_covered(python_repo):
    _write_gitignore(python_repo, EPF3_BLOCK + TEMP_BLOCK + PYTHON_BLOCK)

    onboard_lines = _check_onboard_lines(python_repo)

    assert [line for line in onboard_lines if ".gitignore" in line] == []
