"""The pre-commit check rejects any file staged under the working root.

Expected values come from spec epf3-root, Behaviour 1 (every working folder sits under `.epf3/`; a
skill added later puts its working folder there and adds no list entry) and ticket ER-04 criterion 2
("the pre-commit check rejects any file staged under `.epf3/` or `.worktrees/`"). The `.worktrees/`
half is tests/worktree_rules/test_agent_litter_hook.py's, an earlier ticket's test.

Seam: the agent-litter hook as prek runs it, `prek run agent-litter --config .pre-commit-config.yaml`,
in a temporary git repository with the file staged, for both configs: the template Onboard adapts
(skills/ship/hooks/pre-commit-config.yaml) and this repository's own (.pre-commit-config.yaml). A
rejection is prek's failing exit status, 1, as the earlier test reads it.
"""

import shutil
import subprocess

import pytest

CONFIGS = {
    "template": ("skills", "ship", "hooks", "pre-commit-config.yaml"),
    "repo": (".pre-commit-config.yaml",),
}

LITTER = {
    "dispatch": ".epf3/dispatch/claims.json",
    "implement": ".epf3/implement/100.md",
    "later_skill": ".epf3/a-later-skill/notes.txt",
}

REJECTED = 1

CASES = [(config, kind) for config in sorted(CONFIGS) for kind in sorted(LITTER)]
CASE_IDS = [f"{config}-{kind}" for config, kind in CASES]

GIT = ("git", "-c", "user.name=epf3 test", "-c", "user.email=epf3-test@example.invalid", "-c", "commit.gpgsign=false")


def _git(root, *args):
    subprocess.run([*GIT, "-C", str(root), *args], check=True, capture_output=True, timeout=60)


@pytest.fixture
def staged_repo(migration_env, harness):
    """A git repository with one commit, the config copied in, and the given file staged."""

    def make(config, staged):
        root = migration_env / "litter-repo"
        root.mkdir()
        _git(root, "init", "-q", "-b", "main")
        (root / "README.md").write_text("# repo under test\n", encoding="utf-8")
        _git(root, "add", "README.md")
        _git(root, "commit", "-q", "-m", "base")
        shutil.copy2(harness.REPO.joinpath(*CONFIGS[config]), root / ".pre-commit-config.yaml")
        target = root / staged
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text("staged under test\n", encoding="utf-8")
        _git(root, "add", "-f", ".pre-commit-config.yaml", staged)
        return root

    return make


@pytest.mark.parametrize(("config", "kind"), CASES, ids=CASE_IDS)
def test_agent_litter_rejects_a_file_staged_under_the_working_root(staged_repo, config, kind):
    root = staged_repo(config, LITTER[kind])

    result = subprocess.run(
        ["prek", "run", "agent-litter", "--config", ".pre-commit-config.yaml"],
        cwd=str(root),
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        check=False,
        timeout=300,
    )

    assert result.returncode == REJECTED, result.stdout + result.stderr
