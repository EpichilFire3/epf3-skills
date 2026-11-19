"""The list of repositories that take work directly on main, after epf3-tools is retired.

Expected values come from spec merge-epf3-tools, Behaviour 29, and ticket MET-06 criterion 1:
epf3-tools appears in neither the guard's code nor the four documents that repeat the list. The
list's remaining member, epf3-skills, is named by the surface bundle.
"""

import importlib.util
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
GUARD_PATH = REPO / "skills" / "ship" / "hooks" / "guard-git.py"
_spec = importlib.util.spec_from_file_location("epf3_ship_guard_git", GUARD_PATH)
guard = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(guard)

RETIRED = "epf3-tools"
REMAINING = "epf3-skills"

LIST_DOCUMENTS = [
    "skills/ship/hooks.md",
    "skills/setup-skills/SKILL.md",
    "skills/manage-tickets/github.md",
    "README.md",
]
LIST_DOCUMENT_IDS = [
    "ship_hooks_md",
    "setup_skills_skill_md",
    "manage_tickets_github_md",
    "readme_md",
]


def _text(relative):
    return (REPO / relative).read_text(encoding="utf-8").lower()


def test_main_only_repos_does_not_name_epf3_tools():
    naming_retired = sorted(name for name in guard.MAIN_ONLY_REPOS if RETIRED in name.lower())

    assert naming_retired == []


def test_main_only_repos_still_names_epf3_skills():
    names = {name.lower() for name in guard.MAIN_ONLY_REPOS}

    assert REMAINING in names


@pytest.mark.parametrize(
    "relative",
    ["skills/ship/hooks/guard-git.py", *LIST_DOCUMENTS],
    ids=["guard_git_py", *LIST_DOCUMENT_IDS],
)
def test_guard_and_list_documents_do_not_mention_epf3_tools(relative):
    text = _text(relative)

    assert RETIRED not in text


@pytest.mark.parametrize("relative", LIST_DOCUMENTS, ids=LIST_DOCUMENT_IDS)
def test_list_documents_still_name_epf3_skills(relative):
    text = _text(relative)

    assert REMAINING in text
