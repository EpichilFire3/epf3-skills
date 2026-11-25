"""A name in both an old folder and its new working folder stops that folder and nothing else.

Expected values come from spec epf3-root, Failure 36 ("A file name that exists in both an old folder
and its new working folder stops the move for that folder. The migration lists every clash, moves
nothing more from that folder, overwrites nothing, and carries on with the other folders. The GAPS
line stays until the clash is resolved and the migration runs again"), Behaviour 31 (file by file),
Behaviour 35 (the session brief's GAPS line names `/sync-skills`), and ticket ER-04 criterion 5. The
module docstring says a folder with a name clash is left whole; find_clashes' docstring says a file
clashes with anything of its name, a folder only with a non-folder.

Seams: `python3 skills/sync-skills/migrate.py <repo>` on a temporary repo laid out the old way, and
session-brief.gaps(root) loaded by path. The clash is listed when its file name appears in the
report (ledger, Rulings).
"""

import re

import pytest

IMPLEMENT = "." + "implement"


def _texts(top, harness):
    return {rel: (top / rel).read_text(encoding="utf-8") for rel in harness.files_under(top)}


@pytest.fixture
def clashed(old_repo, run_migration, harness):
    """Old implement folder holding 12.md and 13.md, the new one already holding its own 12.md, and
    an old ship folder with no clash; migrated once."""
    old_repo.write(f"{IMPLEMENT}/12.md", "old twelve\n")
    old_repo.write(f"{IMPLEMENT}/13.md", "old thirteen\n")
    old_repo.write(".epf3/implement/12.md", "new twelve\n")
    old_repo.write(f"{harness.OLD['ship']}/5.md", "# ship #5\n\nStatus: merged\n")
    done = run_migration(old_repo)
    return old_repo, done


def test_clash_leaves_the_new_folders_file_unchanged(clashed, harness):
    repo, done = clashed

    assert repo.read(".epf3/implement/12.md") == "new twelve\n", harness.described(done)


def test_clash_leaves_the_old_folder_whole(clashed, harness):
    repo, done = clashed

    assert _texts(repo.root / IMPLEMENT, harness) == {"12.md": "old twelve\n", "13.md": "old thirteen\n"}, (
        harness.described(done)
    )


def test_clash_moves_nothing_more_from_that_folder(clashed, harness):
    repo, done = clashed

    assert harness.files_under(repo.root / ".epf3" / "implement") == ["12.md"], harness.described(done)


def test_clash_lists_the_clashing_name(clashed, harness):
    _, done = clashed

    assert re.search(harness.word("12.md"), harness.output(done)), harness.described(done)


def test_clash_moves_the_other_folders(clashed, harness):
    repo, done = clashed

    assert harness.files_under(repo.root / ".epf3" / "ship") == ["5.md"], harness.described(done)


def test_clash_keeps_the_sync_skills_gap(clashed, session_brief, harness):
    repo, done = clashed

    gaps = session_brief.gaps(str(repo.root))

    assert "/sync-skills" in str(gaps), harness.described(done)


def test_folder_whose_subfolder_name_is_a_file_in_the_new_folder_stays_whole(old_repo, run_migration, harness):
    old_repo.write(f"{IMPLEMENT}/100.md", "# implement #100\n\nStatus: done\n")
    old_repo.write(f"{IMPLEMENT}/evidence/a.txt", "a\n")
    old_repo.write(".epf3/implement/evidence", "a file named evidence\n")

    done = run_migration(old_repo)

    assert harness.files_under(old_repo.root / IMPLEMENT) == ["100.md", "evidence/a.txt"], harness.described(done)


def test_subfolder_both_folders_hold_is_merged_not_a_clash(old_repo, run_migration, harness):
    old_repo.write(f"{IMPLEMENT}/evidence/a.txt", "a\n")
    old_repo.write(".epf3/implement/evidence/b.txt", "b\n")

    done = run_migration(old_repo)

    assert harness.files_under(old_repo.root / ".epf3" / "implement") == ["evidence/a.txt", "evidence/b.txt"], (
        harness.described(done)
    )
