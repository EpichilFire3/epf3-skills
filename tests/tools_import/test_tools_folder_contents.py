"""The tracked contents of the top-level tools folder after the epf3-tools import.

Expected values come from spec merge-epf3-tools, Behaviour 8 and 9: the tools, the README, the
agent guidance without its Agent workflow block, the MIT licence, the architecture notes at the
top of the folder, no imported ignore file or commit gate config, and README install
instructions that name the epf3-skills repository and the new tool location.
"""

import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
TOOLS = REPO / "tools"

TOOL_FOLDERS = ["input-cap", "wsl-notify"]
TOP_LEVEL_DOCS = ["tools/ARCHITECTURE.md", "tools/CLAUDE.md", "tools/LICENSE", "tools/README.md"]
MIT_GRANT = "Permission is hereby granted, free of charge"


def _tracked_under_tools():
    completed = subprocess.run(
        ["git", "ls-files", "tools"], cwd=REPO, capture_output=True, text=True, check=True
    )
    return completed.stdout.splitlines()


def _basename(path):
    return path.rsplit("/", 1)[-1]


def test_tools_folder_holds_both_tools():
    tool_folders = {path.split("/")[1] for path in _tracked_under_tools() if path.count("/") >= 2}

    assert sorted(tool_folders & set(TOOL_FOLDERS)) == TOOL_FOLDERS


def test_tools_folder_holds_readme_agent_guidance_licence_and_architecture_notes():
    tracked = set(_tracked_under_tools())

    assert sorted(tracked & set(TOP_LEVEL_DOCS)) == TOP_LEVEL_DOCS


def test_agent_guidance_has_no_agent_workflow_block():
    guidance = (TOOLS / "CLAUDE.md").read_text(encoding="utf-8")

    assert "agent workflow" not in guidance.lower()


def test_tools_licence_is_the_mit_licence():
    licence = (TOOLS / "LICENSE").read_text(encoding="utf-8")

    assert MIT_GRANT in licence


def test_architecture_notes_sit_only_at_the_top_of_the_tools_folder():
    notes = sorted(
        path for path in _tracked_under_tools() if _basename(path).lower() == "architecture.md"
    )

    assert notes == ["tools/ARCHITECTURE.md"]


def test_tools_folder_holds_no_ignore_file():
    ignore_files = [path for path in _tracked_under_tools() if _basename(path) == ".gitignore"]

    assert ignore_files == []


def test_tools_folder_holds_no_commit_gate_config():
    gate_configs = [
        path for path in _tracked_under_tools() if _basename(path) == ".pre-commit-config.yaml"
    ]

    assert gate_configs == []


def test_readme_names_the_epf3_skills_repository():
    readme = (TOOLS / "README.md").read_text(encoding="utf-8")

    assert "epf3-skills" in readme


def test_readme_does_not_name_the_old_epf3_tools_repository():
    readme = (TOOLS / "README.md").read_text(encoding="utf-8")

    assert "EpichilFire3/epf3-tools" not in readme


@pytest.mark.parametrize(
    "location",
    ["tools/wsl-notify", "tools/input-cap"],
    ids=["wsl_notify", "input_cap"],
)
def test_readme_names_each_tools_new_location(location):
    readme = (TOOLS / "README.md").read_text(encoding="utf-8")

    assert location in readme
