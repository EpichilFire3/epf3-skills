"""A second migration of a migrated repo changes nothing and says so.

Expected values come from spec epf3-root, Behaviour 30 ("The migration is idempotent: a second run on
a migrated repo changes nothing and says so"), Behaviour 35a (with nothing tracked changed it files
no ticket and makes no commit), the module docstring's exit status 0 for "already migrated", and
ticket ER-04 criterion 4.

Seam: `python3 skills/sync-skills/migrate.py <repo>` run twice on the same temporary repo laid out
the old way; the first run is the arrangement. "Changes nothing" is read over the work tree, the
exclude file, every ref, the worktree list and the index. "Says so" is matched by `already`,
`nothing` or `no change` (ledger, Rulings).
"""

import re

import pytest

SAYS_NOTHING_CHANGED = r"\balready\b|\bnothing\b|\bno changes?\b"


@pytest.fixture
def migrated_once(old_repo, run_migration, harness):
    old_repo.write(f"{harness.OLD['implement']}/100.md", "# implement #100\n\nStatus: done\n")
    old_repo.write(f"{harness.OLD['ship']}/12.md", "# ship #12\n\nStatus: merged\n")
    old_repo.write(f"{harness.OLD['recon']}/index.md", "# recon index\n")
    first = run_migration(old_repo)
    return old_repo, first


def test_second_migration_exits_zero(migrated_once, run_migration, harness):
    repo, first = migrated_once

    done = run_migration(repo)

    assert done.returncode == 0, harness.described(first) + "\n" + harness.described(done)


def test_second_migration_changes_nothing(migrated_once, run_migration, harness):
    repo, first = migrated_once
    before = repo.state()

    done = run_migration(repo)

    assert repo.state() == before, harness.described(first) + "\n" + harness.described(done)


def test_second_migration_says_it_changed_nothing(migrated_once, run_migration, harness):
    repo, _ = migrated_once

    done = run_migration(repo)

    assert re.search(SAYS_NOTHING_CHANGED, harness.output(done), re.IGNORECASE), harness.described(done)


def test_second_migration_files_no_ticket(migrated_once, run_migration, tracker, harness):
    repo, _ = migrated_once
    filed_before = tracker.filed()

    done = run_migration(repo)

    assert tracker.filed() == filed_before, harness.described(done)
