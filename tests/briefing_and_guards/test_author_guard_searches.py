"""The test-author searches and reads inside what it may read, and nowhere else.

Spec upstream-adoption, Behaviour 6: the test-author guard allows Glob, Grep and Read calls that stay
inside what the test-author may read, and still denies the rest. Ticket UA-01, criterion 7. It may
read the test folders (tests, test, __tests__), its ledger and its own skill's folder.

The seam is skills/implement-tests/hooks/guard-test-author.py, a PreToolUse hook, run with the hook
JSON on stdin from the main checkout.
"""

from pathlib import Path
from types import SimpleNamespace

import pytest

SKILL = Path(__file__).resolve().parents[2] / "skills" / "implement-tests"
AUTHOR_GUARD = SKILL / "hooks" / "guard-test-author.py"

ALLOWED = (0, "allow")
REFUSED = (0, "deny")


@pytest.fixture
def author_world(main_checkout, add_worktree, paths_module):
    """A main checkout and a linked worktree, each with source and test folders, and a ledger."""
    worktree = add_worktree(main_checkout, "feat-217-x", "feat/217-x")
    for folder in ("tests/unit", "web/__tests__", "tests-data"):
        (main_checkout / folder).mkdir(parents=True)
    (main_checkout / "tests" / "unit" / "test_app.py").write_text("VALUE = 1\n", encoding="utf-8")
    (worktree / "tests").mkdir()
    ledger = Path(paths_module.get_work_dir(str(main_checkout), "implement-tests")) / "217.md"
    ledger.parent.mkdir(parents=True)
    ledger.write_text("# implement-tests #217\n\nStatus: running\n", encoding="utf-8")
    return SimpleNamespace(main=main_checkout, worktree=worktree, ledger=ledger)


INSIDE = {
    "read-test-file": ("Read", lambda w: {"file_path": f"{w.main}/tests/unit/test_app.py"}),
    "read-own-skill": ("Read", lambda w: {"file_path": f"{SKILL}/edge-cases.md"}),
    "grep-tests-folder": ("Grep", lambda w: {"pattern": "VALUE", "path": f"{w.main}/tests"}),
    "grep-relative-tests-folder": ("Grep", lambda w: {"pattern": "VALUE", "path": "tests"}),
    "grep-js-tests-folder": ("Grep", lambda w: {"pattern": "VALUE", "path": f"{w.main}/web/__tests__"}),
    "grep-worktree-tests-folder": ("Grep", lambda w: {"pattern": "VALUE", "path": f"{w.worktree}/tests"}),
    "grep-own-ledger": ("Grep", lambda w: {"pattern": "Status", "path": str(w.ledger)}),
    "grep-own-skill": ("Grep", lambda w: {"pattern": "bound", "path": f"{SKILL}/profiles"}),
    "glob-in-tests-folder": ("Glob", lambda w: {"pattern": "**/*.py", "path": f"{w.main}/tests"}),
    "glob-tests-pattern-without-path": ("Glob", lambda w: {"pattern": "tests/**/*.py"}),
    "glob-tests-pattern-from-root": ("Glob", lambda w: {"pattern": "tests/**/*.py", "path": str(w.main)}),
    "glob-absolute-tests-pattern": ("Glob", lambda w: {"pattern": f"{w.main}/tests/**/*.py"}),
}

OUTSIDE = {
    "read-source": ("Read", lambda w: {"file_path": f"{w.main}/src/app.py"}),
    "read-source-through-tests": ("Read", lambda w: {"file_path": f"{w.main}/tests/../src/app.py"}),
    "grep-without-path": ("Grep", lambda w: {"pattern": "VALUE"}),
    "grep-source": ("Grep", lambda w: {"pattern": "VALUE", "path": f"{w.main}/src"}),
    "grep-root-with-tests-glob": (
        "Grep",
        lambda w: {"pattern": "VALUE", "path": str(w.main), "glob": "tests/**"},
    ),
    "grep-folder-named-almost-tests": ("Grep", lambda w: {"pattern": "VALUE", "path": f"{w.main}/tests-data"}),
    "glob-without-path": ("Glob", lambda w: {"pattern": "**/*.py"}),
    "glob-source-pattern": ("Glob", lambda w: {"pattern": "src/**/*.py"}),
    "glob-in-source-folder": ("Glob", lambda w: {"pattern": "*.py", "path": f"{w.main}/src"}),
    "glob-out-of-tests": ("Glob", lambda w: {"pattern": "../src/*.py", "path": f"{w.main}/tests"}),
    "glob-tests-or-source": ("Glob", lambda w: {"pattern": "{tests,src}/**/*.py", "path": str(w.main)}),
}


@pytest.mark.parametrize("case", sorted(INSIDE), ids=sorted(INSIDE))
def test_author_search_inside_what_it_may_read_goes_through(run_guard, verdict, author_world, case):
    tool_name, tool_input = INSIDE[case]

    result = run_guard(AUTHOR_GUARD, author_world.main, tool_name, tool_input(author_world), "test-author")

    assert verdict(result) == ALLOWED, result.stdout


@pytest.mark.parametrize("case", sorted(OUTSIDE), ids=sorted(OUTSIDE))
def test_author_search_outside_what_it_may_read_is_denied(run_guard, verdict, author_world, case):
    tool_name, tool_input = OUTSIDE[case]

    result = run_guard(AUTHOR_GUARD, author_world.main, tool_name, tool_input(author_world), "test-author")

    assert verdict(result) == REFUSED, result.stdout + result.stderr
