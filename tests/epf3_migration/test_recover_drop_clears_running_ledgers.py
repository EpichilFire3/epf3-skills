"""`/recover drop` clears a run ledger a crash left reading running, so the migration can start.

Expected values come from spec epf3-root, Failure 37 ("`/recover drop` clears a one-shot or epic run
ledger that reads running with no live session behind it, as well as unfinished dispatches"),
journal.py's module docstring (`journal.py drop`: "Status: stopped on a one-shot or epic run ledger
reading running when no other live session works in the repo"; get_old_folders: drop reaches a run
ledger a crash left in an old folder), the run ledger header grammar (line 3 `Status: <status>`),
and ticket ER-04 criterion 6.

Seams: `python3 skills/recover/hooks/journal.py drop` run from a temporary repo laid out the old way,
in which no live session works; skills/recover/SKILL.md read as instructions, through the reader
in tests/parallel_full_run/conftest.py loaded by path.
"""

import importlib.util
from pathlib import Path

import pytest

_READER_PATH = Path(__file__).resolve().parents[1] / "parallel_full_run" / "conftest.py"
_reader_spec = importlib.util.spec_from_file_location("epf3_migration_markdown_reader", _READER_PATH)
reader = importlib.util.module_from_spec(_reader_spec)
_reader_spec.loader.exec_module(reader)

RECOVER_SKILL = reader.REPO / "skills" / "recover" / "SKILL.md"
SESSION = "sess-180-drop"

# id -> (ledger path, its text, its text after drop)
LEDGERS = {
    "oneshot_old": (
        "." + "oneshot" + "/run-alpha.md",
        "# one-shot run-alpha\n\nStatus: running\n\nStarted by the user.\n",
        "# one-shot run-alpha\n\nStatus: stopped\n\nStarted by the user.\n",
    ),
    "oneshot_new": (
        ".epf3/oneshot/run-alpha.md",
        "# one-shot run-alpha\n\nStatus: running\n\nStarted by the user.\n",
        "# one-shot run-alpha\n\nStatus: stopped\n\nStarted by the user.\n",
    ),
    "epic_old": (
        "." + "implement" + "/epic-7.md",
        "# implement epic 7\n\nStatus: running\n\nWave 1.\n",
        "# implement epic 7\n\nStatus: stopped\n\nWave 1.\n",
    ),
    "epic_new": (
        ".epf3/implement/epic-7.md",
        "# implement epic 7\n\nStatus: running\n\nWave 1.\n",
        "# implement epic 7\n\nStatus: stopped\n\nWave 1.\n",
    ),
}
LEDGER_IDS = sorted(LEDGERS)


@pytest.mark.parametrize("key", LEDGER_IDS, ids=LEDGER_IDS)
def test_recover_drop_stops_a_run_ledger_reading_running(old_repo, run_journal_drop, harness, key):
    path, text, expected = LEDGERS[key]
    old_repo.write(path, text)

    done = run_journal_drop(old_repo, SESSION)

    assert old_repo.read(path) == expected, harness.described(done)


def test_recover_skill_says_drop_stops_a_run_ledger_reading_running():
    found = reader.units(RECOVER_SKILL.read_text(encoding="utf-8"))

    assert reader.any_unit_matches(found, r"\bdrop\b", r"\brunning\b", r"one-shot|\bepic\b"), (
        "skills/recover/SKILL.md says nowhere that drop clears a one-shot or epic run ledger reading running"
    )
