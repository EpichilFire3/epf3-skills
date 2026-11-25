"""The migration moves each old top-level working folder's files under the working root.

Expected values come from spec epf3-root, Behaviour 1 ("Everything inside an old working folder
moves with it unchanged in shape: subfolders (evidence, stubs, fixtures, scratch), lock files, state
files and per-ticket sidecar files keep their names relative to the folder"), Behaviour 3
(`.trail/` and `graft/` stay; `.friction/` is not touched), Behaviour 31 (file by file into the
matching working folder; `.worktrees/` does not move), the module docstring's exit status 0 for a
migration, and ticket ER-04 criterion 1.

Seam: `python3 skills/sync-skills/migrate.py <repo>` on a temporary repo laid out the old way
(conftest.py). Every old folder name is built as "." + name.
"""

import os

import pytest

# name -> {path relative to the folder: text}. The files hold no working path, so nothing in them
# is rewritten.
FILES = {
    "implement": {
        "100.md": "# implement #100\n\nStatus: done\n",
        "100.workers": "4\n",
        "evidence/run-1.txt": "evidence\n",
        "stubs100/paths.pyi": "WORKING_ROOT: str\n",
        "scratch/deep/nested.txt": "nested\n",
        "implement.lock": "",
        "notes with space é.md": "a name with a space and an accent\n",
    },
    "ship": {
        "12.md": "# ship #12\n\nStatus: merged\n",
        "12/review-package.txt": "package\n",
    },
    "oneshot": {
        "run-alpha.md": "# one-shot run-alpha\n\nStatus: done\n",
        "run-alpha.state.json": "{}\n",
    },
    "recon": {"index.md": "# recon index\n"},
    "dispatch": {"claims.json": "{}\n"},
}

EXPECTED_FILES = {
    "implement": [
        "100.md",
        "100.workers",
        "evidence/run-1.txt",
        "implement.lock",
        "latest.md",
        "notes with space é.md",
        "scratch/deep/nested.txt",
        "stubs100/paths.pyi",
    ],
    "ship": ["12.md", "12/review-package.txt"],
    "oneshot": ["run-alpha.md", "run-alpha.state.json"],
    "recon": ["index.md"],
    "dispatch": ["claims.json"],
}

# The folders beside the working folders: the worktree root and trail-code's, and the user's.
SIDE_FOLDERS = {
    "worktrees": (".worktrees", "scratch-abc1234/notes.txt"),
    "trail": (".trail", "index.json"),
    "graft": ("graft", "graph.json"),
    "friction": (".friction", "log.txt"),
}


def _text_or_none(path):
    """The file's text; None when it is not a regular file there."""
    return path.read_text(encoding="utf-8") if path.is_file() and not path.is_symlink() else None


def _link_target_or_none(path):
    """The link's target; None when `path` is not a link."""
    return os.readlink(path) if path.is_symlink() else None


@pytest.fixture
def migrated(old_repo, run_migration, harness):
    """The old repo with the folders above and a link `latest.md` -> `100.md` in the implement
    folder, migrated once; (repo, finished run, side folders' trees before the run)."""
    for name, files in FILES.items():
        for rel, text in files.items():
            old_repo.write(f"{harness.OLD[name]}/{rel}", text)
    os.symlink("100.md", str(old_repo.root / harness.OLD["implement"] / "latest.md"))
    for folder, rel in SIDE_FOLDERS.values():
        old_repo.write(f"{folder}/{rel}", "beside the working folders\n")
    before = {key: harness.tree(old_repo.root / folder) for key, (folder, _) in SIDE_FOLDERS.items()}
    done = run_migration(old_repo)
    return old_repo, done, before


def test_migration_of_an_old_layout_exits_zero(migrated, harness):
    _, done, _ = migrated

    assert done.returncode == 0, harness.described(done)


@pytest.mark.parametrize("name", sorted(EXPECTED_FILES), ids=sorted(EXPECTED_FILES))
def test_migration_puts_each_old_folders_files_under_its_working_folder(migrated, harness, name):
    repo, done, _ = migrated

    assert harness.files_under(repo.root / ".epf3" / name) == EXPECTED_FILES[name], harness.described(done)


def test_migration_keeps_each_moved_files_bytes(migrated, harness):
    repo, done, _ = migrated
    expected = {f"{name}/{rel}": text for name, files in FILES.items() for rel, text in files.items()}

    found = {key: _text_or_none(repo.root / ".epf3" / key) for key in expected}

    assert found == expected, harness.described(done)


def test_migration_leaves_no_old_working_folder(migrated, harness):
    repo, done, _ = migrated

    left = [harness.OLD[name] for name in FILES if os.path.lexists(repo.root / harness.OLD[name])]

    assert left == [], harness.described(done)


def test_migration_moves_a_link_as_a_link(migrated, harness):
    repo, done, _ = migrated
    link = repo.root / ".epf3" / "implement" / "latest.md"

    assert _link_target_or_none(link) == "100.md", harness.described(done)


@pytest.mark.parametrize("key", sorted(SIDE_FOLDERS), ids=sorted(SIDE_FOLDERS))
def test_migration_leaves_folders_beside_the_working_folders_untouched(migrated, harness, key):
    repo, done, before = migrated
    folder, _ = SIDE_FOLDERS[key]

    assert harness.tree(repo.root / folder) == before[key], harness.described(done)
