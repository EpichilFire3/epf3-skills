"""The migration commits its tracked changes itself: at most three commits under one ticket.

Expected values come from spec epf3-root, Behaviour 35a ("In each repo, the migration's tracked
changes land under at most one ticket and in at most three commits. It makes those commits itself,
on the integration branch of the repo it runs in, and files the one ticket in that repo only when it
has something to commit; with nothing tracked changed it files no ticket and makes no commit"; its
tracked changes "must not sit uncommitted beside the moved files"), Behaviour 32 (the tracked
changes are the CLAUDE.md block, the pre-commit agent-litter entry and `.gitignore`), the technical
constraint "Rules out: a commit per moved folder or per edited file, and a ticket per repo step",
and ticket ER-04 criterion 10.

Seam: `python3 skills/sync-skills/migrate.py <repo>` on a temporary repo laid out the old way, main
its integration branch, read back with git log; the fake gh numbers the ticket the code files 901,
its first new number. "Nothing tracked changed" is a second run on a repo whose one old folder is
held back by a name clash: the first run committed the tracked changes, the folder is still there.
"""

import re

import pytest

FILED_NUMBER = 901


@pytest.fixture
def migrated(old_repo, run_migration, harness):
    old_repo.write(f"{harness.OLD['recon']}/index.md", "# recon index\n")
    old_repo.write(f"{harness.OLD['ship']}/12.md", "# ship #12\n\nStatus: merged\n")
    base = old_repo.head()
    done = run_migration(old_repo)
    return old_repo, base, done


def test_migration_commits_its_tracked_changes_in_at_most_three_commits(migrated, harness):
    repo, base, done = migrated

    assert len(repo.commits_since(base, "main")) in (1, 2, 3), harness.described(done)


def test_migration_files_one_ticket(migrated, tracker, harness):
    _, _, done = migrated

    assert len(tracker.filed()) == 1, harness.described(done)


def test_every_migration_commit_names_the_ticket_it_filed(migrated, harness):
    repo, base, done = migrated
    messages = [repo.message(commit) for commit in repo.commits_since(base, "main")]

    unnamed = [message for message in messages if not re.search(rf"#{FILED_NUMBER}\b", message)]

    assert (len(messages) > 0, unnamed) == (True, []), harness.described(done)


def test_migration_leaves_no_tracked_change_uncommitted(migrated, harness):
    repo, _, done = migrated

    assert repo.git("status", "--porcelain", "--untracked-files=no") == "", harness.described(done)


@pytest.fixture
def held_back(old_repo, run_migration, harness):
    """A repo whose only old folder clashes, migrated once: nothing tracked is left to change."""
    old_repo.write(f"{harness.OLD['implement']}/12.md", "old twelve\n")
    old_repo.write(".epf3/implement/12.md", "new twelve\n")
    first = run_migration(old_repo)
    return old_repo, first


def test_migration_with_nothing_tracked_changed_files_no_ticket(held_back, run_migration, tracker, harness):
    repo, first = held_back
    filed_before = tracker.filed()

    done = run_migration(repo)

    assert tracker.filed() == filed_before, harness.described(first) + "\n" + harness.described(done)


def test_migration_with_nothing_tracked_changed_makes_no_commit(held_back, run_migration, harness):
    repo, first = held_back
    head = repo.head()

    done = run_migration(repo)

    assert repo.head() == head, harness.described(first) + "\n" + harness.described(done)
