"""The migration replaces the old ignore blocks with Install's one marked region.

Expected values come from spec epf3-root, Behaviour 33 (the old marked epf3 block leaves
`.git/info/exclude` and every other line stays, for example a user's own `/.friction/`; the old
unmarked working files, temp files, python caches and node caches blocks leave `.gitignore` and
Install's marked region replaces them, so no line sits both outside and inside the region; a block
runs from a known header comment to the next blank or comment line, and a line outside every such
run stays even when its text matches an epf3 line; "Given a repo onboarded before this change with
all four unmarked blocks, when the migration runs, then `.gitignore` holds each of those lines once,
inside Install's region, and every other line is unchanged"), the markers of setup.py (Bundle,
Models), and ticket ER-04 criterion 7.

Seam: `python3 skills/sync-skills/migrate.py <repo>` on a temporary repo laid out the old way, whose
tracked pyproject.toml and package.json call for both cache blocks. The old .gitignore (conftest.py)
holds the user's `# repo's own`, `dist/` and `*.tmp` above the four blocks and `secrets.env` below.
"""

import pytest

# Lines of the four unmarked blocks that Install's region carries (the ER-03 template lines).
FORMERLY_UNMARKED = [
    ".worktrees/",
    ".trail/",
    "graft/",
    "!.claude/rules/",
    "nohup.out",
    "*.swp",
    "__pycache__/",
    ".hypothesis/",
    "node_modules/",
    ".eslintcache",
]


def _count(lines, wanted):
    return len([line for line in lines if line.strip() == wanted])


@pytest.fixture
def migrated(old_repo, run_migration, harness):
    old_repo.write(f"{harness.OLD['recon']}/index.md", "# recon index\n")
    done = run_migration(old_repo)
    return old_repo, done


def test_migration_strips_the_old_exclude_block_and_keeps_other_lines(migrated, harness):
    repo, done = migrated

    kept = [line for line in repo.exclude().splitlines() if line.strip()]

    assert kept == [
        "# git ls-files --others --exclude-from=.git/info/exclude",
        "# Lines that start with '#' are comments.",
        "/.friction/",
    ], harness.described(done)


def test_migration_keeps_the_repos_own_gitignore_lines_outside_the_region(migrated, harness):
    repo, done = migrated

    outside = harness.outside_region_lines(repo.read(".gitignore"))

    assert outside == ["# repo's own", "dist/", "*.tmp", "secrets.env"], harness.described(done)


@pytest.mark.parametrize("line", FORMERLY_UNMARKED, ids=FORMERLY_UNMARKED)
def test_migration_puts_each_formerly_unmarked_line_once_inside_the_region(migrated, harness, line):
    repo, done = migrated
    text = repo.read(".gitignore")

    found = (_count(text.splitlines(), line), _count(harness.region_lines(text), line))

    assert found == (1, 1), harness.described(done)


def test_migration_keeps_a_users_line_that_matches_an_epf3_line(migrated, harness):
    repo, done = migrated
    text = repo.read(".gitignore")

    found = (_count(harness.outside_region_lines(text), "*.tmp"), _count(harness.region_lines(text), "*.tmp"))

    assert found == (1, 1), harness.described(done)


def test_migration_writes_one_region(migrated, harness):
    repo, done = migrated
    lines = repo.read(".gitignore").splitlines()

    found = (_count(lines, harness.REGION_START), _count(lines, harness.REGION_END))

    assert found == (1, 1), harness.described(done)
