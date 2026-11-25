"""Every working folder sits under the one working root, `.epf3/`, named without a leading dot.

Spec epf3-root, Behaviour 1 (the working root is `.epf3/` at the top of the main checkout; one
working folder per skill, named without a leading dot, the fourteen names below; a skill added later
puts its folder under the working root and adds no list entry) and Behaviour 35 (nothing reads the
old paths). Ticket ER-04: "The shared definition switches to the working root and the worktree root
as prefixes."

Seam: skills/setup-skills/hooks/paths.py loaded by path (WORKING_ROOT, get_work_dir, is_work_folder),
called on a temporary main checkout.
"""

import subprocess
from pathlib import Path

import pytest

NAMES = [
    "brainstorm",
    "research",
    "experiment",
    "recon",
    "spec",
    "implement",
    "implement-tests",
    "run-tests",
    "wizard",
    "devops",
    "ship",
    "diagnose",
    "dispatch",
    "oneshot",
]


@pytest.fixture
def checkout(migration_env):
    root = migration_env / "checkout"
    subprocess.run(
        ["git", "init", "-q", "-b", "main", str(root)], check=True, capture_output=True, timeout=60
    )
    return root.resolve()


def test_working_root_is_dot_epf3(paths_module):
    assert paths_module.WORKING_ROOT == ".epf3"


@pytest.mark.parametrize("name", NAMES, ids=NAMES)
def test_get_work_dir_is_the_named_folder_under_the_working_root(paths_module, checkout, name):
    found = paths_module.get_work_dir(str(checkout), name)

    assert Path(found) == checkout / ".epf3" / name


WORK_FOLDER_CASES = [
    ("working-root", ".epf3", True),
    ("ship-ledger", ".epf3/ship/12.md", True),
    ("dispatch-journal", ".epf3/dispatch/sess.jsonl", True),
    ("a-skill-added-later", ".epf3/a-later-skill/notes.md", True),
    ("old-implement-ledger", "." + "implement" + "/100.md", False),
    ("old-dispatch-file", "." + "dispatch" + "/claims.json", False),
    ("worktree-root", ".worktrees/fix-100-x/app.py", False),
    ("working-root-name-below-the-top", "src/.epf3/ship/12.md", False),
    ("longer-name-with-the-same-start", ".epf3x/notes.md", False),
    ("source-file", "src/app.py", False),
]


@pytest.mark.parametrize(
    ("rel", "expected"),
    [(rel, expected) for _, rel, expected in WORK_FOLDER_CASES],
    ids=[case_id for case_id, _, _ in WORK_FOLDER_CASES],
)
def test_is_work_folder_is_a_prefix_test_on_the_working_root(paths_module, rel, expected):
    assert paths_module.is_work_folder(rel) is expected
