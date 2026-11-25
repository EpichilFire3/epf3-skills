"""The 30-day rule replaces "leftovers go only on the user's word" wherever that rule was restated.

Expected values come from spec epf3-root, Technical constraints ("Rule 22 replaces the
machine-awareness design's rule that leftover worktrees are removed only on the user's word, for
the unmerged, clean, idle case; that spec takes its second addendum, and the glossary entry and
session brief description that restate the old rule change with it.") and ticket #178 criterion 14.

Seams: .epf3/spec/machine-awareness.md of the main checkout (gitignored, so read there; ledger, Ruling
5), whose last addendum today is `## Addendum 1 (2026-11-15)`; docs/CONTEXT.md, the
`**Leftover worktree.**` entry under `## Machine`; skills/setup-skills/hooks/session-brief.py, its
module docstring. A sentence naming dirty worktrees may keep the user's word: rule 23 gives their
removal to the user's confirmation (ledger, Ruling 6).
"""

import re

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


def test_machine_awareness_spec_carries_a_second_addendum_for_the_thirty_day_rule(main_checkout):
    text = (main_checkout / ".epf3" / "spec" / "machine-awareness.md").read_text(encoding="utf-8")

    addendum = second_addendum(text)

    assert THIRTY.search(addendum), "machine-awareness.md has no `## Addendum 2` carrying the 30-day rule"


def test_glossary_leftover_entry_no_longer_says_removal_only_on_the_users_word(leftover_entry_sentences):
    old_rule = old_rule_sentences(leftover_entry_sentences)

    assert (bool(leftover_entry_sentences), old_rule) == (True, []), old_rule


def test_session_brief_docstring_no_longer_says_removal_only_on_the_users_word(session_brief_sentences):
    about_leftovers = [s for s in session_brief_sentences if LEFTOVER_TOPIC.search(s)]
    old_rule = old_rule_sentences(about_leftovers)

    assert (bool(session_brief_sentences), old_rule) == (True, []), old_rule
