"""sync-skills runs the migration in the repo it runs in, and only there.

Expected values come from spec epf3-root, Behaviour 30 ("sync runs the migration in the repo sync
runs in, and only that repo, even though other sync steps act on every installed repo"), the
migration's command line `python3 skills/sync-skills/migrate.py [repo] [--check | --confirm]`
(Bundle, Signatures), and the ticket's Out of scope ("Migrating every installed repo in one sync
run; each repo migrates when sync runs there").

Seam: skills/sync-skills/SKILL.md, section `## 4a. Migrate this repo`, read as instructions through
the reader in tests/parallel_full_run/conftest.py, loaded by path. A unit is one prose paragraph,
one heading, one list item, one table row or one fenced block, whitespace collapsed.
"""

import importlib.util
from pathlib import Path

_READER_PATH = Path(__file__).resolve().parents[1] / "parallel_full_run" / "conftest.py"
_reader_spec = importlib.util.spec_from_file_location("epf3_migration_sync_reader", _READER_PATH)
reader = importlib.util.module_from_spec(_reader_spec)
_reader_spec.loader.exec_module(reader)

SYNC_SKILL = reader.REPO / "skills" / "sync-skills" / "SKILL.md"
MIGRATE_STEP = "4a. Migrate this repo"

THIS_REPO_ONLY = r"\b(only|no other)\b"
REPO_WORD = r"\b(repo|repository)\b"
SYNC_REPO_NAMED = r"\b(this session|sync runs|sync is running|this repo|current repo)\b"


def _step_units():
    return reader.units(reader.read_section(SYNC_SKILL.read_text(encoding="utf-8"), MIGRATE_STEP))


def test_sync_migrate_step_runs_migrate_py():
    assert reader.any_unit_matches(_step_units(), r"migrate\.py"), (
        "sync-skills' `## 4a. Migrate this repo` does not run migrate.py"
    )


def test_sync_migrate_step_is_for_the_repo_sync_runs_in_only():
    assert reader.any_unit_matches(_step_units(), THIS_REPO_ONLY, REPO_WORD, SYNC_REPO_NAMED), (
        "sync-skills' `## 4a. Migrate this repo` does not say the migration runs only in the repo sync runs in"
    )
