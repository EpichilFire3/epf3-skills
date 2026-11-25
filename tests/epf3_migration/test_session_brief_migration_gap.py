"""Until a repo is migrated, the session brief shows a GAPS line naming `/sync-skills`.

Expected values come from spec epf3-root, Behaviour 35 ("Until a repo is migrated, the session brief
in that repo shows a GAPS line: old working folders present, run `/sync-skills`"), Data flow step 9
("With no old folders left, the session brief drops the GAPS line"), and ticket ER-04 criterion 11.

Seams: session-brief.gaps(root) in skills/setup-skills/hooks/session-brief.py, loaded by path, on a
temporary repo; the migration, `python3 skills/sync-skills/migrate.py <repo>`, as the arrangement of
the after case. gaps has no documented return shape, so the tests read str() of its result for
`/sync-skills` (ledger, Rulings).
"""

SYNC = "/sync-skills"


def _old_folders(repo, harness):
    repo.write(f"{harness.OLD['implement']}/100.md", "# implement #100\n\nStatus: done\n")
    repo.write(f"{harness.OLD['ship']}/12.md", "# ship #12\n\nStatus: merged\n")
    repo.write(f"{harness.OLD['recon']}/index.md", "# recon index\n")


def test_session_brief_names_sync_skills_in_a_repo_not_migrated(old_repo, session_brief, harness):
    _old_folders(old_repo, harness)

    gaps = session_brief.gaps(str(old_repo.root))

    assert SYNC in str(gaps)


def test_session_brief_names_sync_skills_with_one_old_folder(bare_repo, session_brief, harness):
    bare_repo.write(f"{harness.OLD['devops']}/notes.md", "devops notes\n")

    gaps = session_brief.gaps(str(bare_repo.root))

    assert SYNC in str(gaps)


def test_session_brief_drops_the_gap_after_migration(old_repo, run_migration, session_brief, harness):
    _old_folders(old_repo, harness)
    done = run_migration(old_repo)

    gaps = session_brief.gaps(str(old_repo.root))

    assert SYNC not in str(gaps), harness.described(done) + "\ngaps: " + str(gaps)


def test_session_brief_shows_no_migration_gap_without_old_folders(bare_repo, session_brief):
    bare_repo.write(".epf3/implement/100.md", "# implement #100\n\nStatus: done\n")

    gaps = session_brief.gaps(str(bare_repo.root))

    assert SYNC not in str(gaps), str(gaps)
