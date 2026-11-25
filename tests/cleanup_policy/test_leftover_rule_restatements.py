"""The 30-day rule replaces "leftovers go only on the user's word" wherever that rule was restated.

Expected values come from spec epf3-root, Technical constraints ("Rule 22 replaces the
machine-awareness design's rule that leftover worktrees are removed only on the user's word, for
the unmerged, clean, idle case; that spec takes its second addendum, and the glossary entry and
session brief description that restate the old rule change with it.") and ticket #178 criterion 14.

Seams: machine-awareness.md in the spec working folder of the main checkout (gitignored, so read there;
ledger, Ruling 5), whose last addendum today is `## Addendum 1 (2026-11-15)`. The folder comes from the
shared definition, paths.get_work_dir(main, "spec"). That checkout moves its working folders only when
sync runs there (spec epf3-root, Behaviour 30), so until then the stand-in is the file in the old folder
the migration lists for it: the element of migrate.find_old_folders(main) that migrate.OLD_TO_NEW maps
to that working folder. docs/CONTEXT.md, the
`**Leftover worktree.**` entry under `## Machine`; skills/setup-skills/hooks/session-brief.py, its
module docstring. A sentence naming dirty worktrees may keep the user's word: rule 23 gives their
removal to the user's confirmation (ledger, Ruling 6).
"""

import importlib.util
import re
from pathlib import Path

CHECKOUT = Path(__file__).resolve().parents[2]
PATHS_PATH = CHECKOUT / "skills" / "setup-skills" / "hooks" / "paths.py"
MIGRATE_PATH = CHECKOUT / "skills" / "sync-skills" / "migrate.py"
SPEC_FILE = "machine-awareness.md"

ADDENDUM_2 = re.compile(r"^##\s+Addendum 2\b")
HEADING_2 = re.compile(r"^##\s")
THIRTY = re.compile(r"\b30\b|\bthirty\b", re.IGNORECASE)
ONLY = re.compile(r"\bonly\b", re.IGNORECASE)
USERS_WORD = re.compile(r"\buser'?s\b|\bthe user\b", re.IGNORECASE)
DIRTY = re.compile(r"\bdirty\b", re.IGNORECASE)
# The docstring also states the hook's lane ("it can only tell the user which command to type"),
# which is not the leftover rule; only sentences about leftovers, worktrees or removal restate it.
LEFTOVER_TOPIC = re.compile(r"\bleftovers?\b|\bworktrees?\b|\bremov\w*|\bdelet\w*|\bclean\w*", re.IGNORECASE)


def second_addendum(text):
    """The lines of the `## Addendum 2` section, up to the next `## ` heading."""
    lines = text.splitlines()
    start = next((i for i, line in enumerate(lines) if ADDENDUM_2.match(line)), None)
    if start is None:
        return ""
    end = next((i for i in range(start + 1, len(lines)) if HEADING_2.match(lines[i])), len(lines))
    return "\n".join(lines[start:end])


def old_rule_sentences(found):
    return [s for s in found if ONLY.search(s) and USERS_WORD.search(s) and not DIRTY.search(s)]


def _load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def machine_awareness_spec(main):
    """The spec in the main checkout's spec working folder; until that checkout has migrated, the
    same file in the old folder the migration's table maps to that working folder."""
    paths = _load(PATHS_PATH, "cleanup_policy_paths")
    working = Path(paths.get_work_dir(str(main), "spec")).resolve()
    if (working / SPEC_FILE).is_file():
        return working / SPEC_FILE
    migrate = _load(MIGRATE_PATH, "cleanup_policy_migrate")
    stand_ins = [
        main / old / SPEC_FILE
        for old in migrate.find_old_folders(str(main))
        if (main / migrate.OLD_TO_NEW[old]).resolve() == working and (main / old / SPEC_FILE).is_file()
    ]
    assert stand_ins, f"no {SPEC_FILE} in {working}, nor in an old folder the migration maps to it"
    return stand_ins[0]


def test_machine_awareness_spec_carries_a_second_addendum_for_the_thirty_day_rule(main_checkout):
    text = machine_awareness_spec(main_checkout).read_text(encoding="utf-8")

    addendum = second_addendum(text)

    assert THIRTY.search(addendum), "machine-awareness.md has no `## Addendum 2` carrying the 30-day rule"


def test_glossary_leftover_entry_no_longer_says_removal_only_on_the_users_word(leftover_entry_sentences):
    old_rule = old_rule_sentences(leftover_entry_sentences)

    assert (bool(leftover_entry_sentences), old_rule) == (True, []), old_rule


def test_session_brief_docstring_no_longer_says_removal_only_on_the_users_word(session_brief_sentences):
    about_leftovers = [s for s in session_brief_sentences if LEFTOVER_TOPIC.search(s)]
    old_rule = old_rule_sentences(about_leftovers)

    assert (bool(session_brief_sentences), old_rule) == (True, []), old_rule
