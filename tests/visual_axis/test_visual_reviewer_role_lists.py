"""Every list of pipeline roles names the visual reviewer.

Expected value comes from spec frontend-visual-suite, technical constraint "The dispatch guard
admits the visual reviewer at the main thread and inside the ticket orchestrator, and every list of
pipeline roles names it.", and ticket #206 What to build ("named in every list of pipeline roles").
The files are the bundle's "Lists of pipeline roles", the files that name `ship-reviewer` today.
Ruling 7 in the ledger: each file names `visual-reviewer`, the role's name (Ruling 1).
"""

import re

import pytest

ROLE = r"\bvisual-reviewer\b"

ROLE_LISTS = [
    "README.md",
    "agents/README.md",
    "agents/ticket-orchestrator.md",
    "docs/ARCHITECTURE.md",
    "docs/CONTEXT.md",
    "skills/setup-skills/hooks/guard-dispatch.py",
    "skills/setup-skills/hooks/session-brief.py",
    "skills/setup-skills/cleanup-policy.md",
]


@pytest.mark.parametrize("relpath", ROLE_LISTS, ids=ROLE_LISTS)
def test_list_of_pipeline_roles_names_the_visual_reviewer(repo_text, relpath):
    assert re.search(ROLE, repo_text(relpath), re.IGNORECASE), f"{relpath} does not name visual-reviewer"
