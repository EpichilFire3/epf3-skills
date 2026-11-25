"""The pre-commit check that rejects staged agent litter: hook id agent-litter.

Spec epf3-root, Behaviour 5: the check matches any path under the working folders and under the
worktree root `.worktrees/` (Behaviour 2); given a file staged under the dispatch working folder,
it rejects the commit (today it misses that folder). Ticket ER-01, criterion 1. Since the move
(ER-04) the working folders sit under the working root, `.epf3/` (paths.WORKING_ROOT), and the
dispatch folder is `.epf3/dispatch/`.

The seam is the hook as prek runs it, `prek run agent-litter --config <config>`, in a temporary
git repository with files staged, for both configs: the template installed into repos
(skills/ship/hooks/pre-commit-config.yaml) and this repository's own (.pre-commit-config.yaml).
A rejection is prek's failing exit status, 1; a pass is 0.
"""

import shutil
import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]

CONFIGS = {
    "template": REPO / "skills" / "ship" / "hooks" / "pre-commit-config.yaml",
    "repo": REPO / ".pre-commit-config.yaml",
}

# Working-folder files, one per folder kind, as a function of the working root (paths.WORKING_ROOT):
# the dispatch and implement folders sit under it; the worktree root is its own top-level folder.
LITTER = {
    "dispatch": lambda working_root: f"{working_root}/dispatch/claims.json",
    "worktrees": lambda working_root: ".worktrees/fix-100-x/app.py",
    "implement": lambda working_root: f"{working_root}/implement/100.md",
}

REJECTED = 1
PASSED = 0

CASES = [(config, folder) for config in sorted(CONFIGS) for folder in LITTER]
CASE_IDS = [f"{config}-{folder}" for config, folder in CASES]


@pytest.fixture
def staged_repo(tmp_path, git_clean_env, git):
    """A git repository with one commit, the config copied in as .pre-commit-config.yaml, and the
    given file plus the config staged."""

    def make(config, staged):
        root = tmp_path / "repo"
        root.mkdir()
        git(root, "init", "-q", "-b", "main")
        (root / "README.md").write_text("# repo under test\n", encoding="utf-8")
        git(root, "add", "README.md")
        git(root, "commit", "-q", "-m", "base")
        shutil.copy2(CONFIGS[config], root / ".pre-commit-config.yaml")
        target = root / staged
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text("staged under test\n", encoding="utf-8")
        git(root, "add", "-f", ".pre-commit-config.yaml", staged)
        return root

    return make


def _run_agent_litter(root):
    return subprocess.run(
        ["prek", "run", "agent-litter", "--config", ".pre-commit-config.yaml"],
        cwd=str(root),
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        check=False,
        timeout=300,
    )


@pytest.mark.parametrize(("config", "folder"), CASES, ids=CASE_IDS)
def test_agent_litter_rejects_a_file_staged_under_a_working_folder(staged_repo, paths_module, config, folder):
    root = staged_repo(config, LITTER[folder](paths_module.WORKING_ROOT))

    result = _run_agent_litter(root)

    assert result.returncode == REJECTED, result.stdout + result.stderr


@pytest.mark.parametrize("config", sorted(CONFIGS), ids=sorted(CONFIGS))
def test_agent_litter_passes_a_staged_source_file(staged_repo, config):
    root = staged_repo(config, "src/app.py")

    result = _run_agent_litter(root)

    assert result.returncode == PASSED, result.stdout + result.stderr
