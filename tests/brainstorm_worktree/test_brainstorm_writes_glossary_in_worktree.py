"""brainstorm writes its glossary and ADR edits into a worktree made for the epic, never into the main
checkout.

Ticket #192, What to build item 1 and acceptance criteria 1 and 2: on the run's first write to
`docs/CONTEXT.md` or `docs/adr/`, brainstorm makes its worktree from the main checkout with
`git worktree add -b docs/<slug> .worktrees/docs-<slug> origin/<integration>`; every glossary and ADR
write goes there, uncommitted; the main checkout's tracked files are never edited; a run that already
has a `Worktree:` line reuses that worktree; while it exists, glossary reads use the worktree's copy.

Seam: skills/brainstorm/SKILL.md, sections "Glossary and ADRs", "Hard gate" and "The loop".
"""

WORKTREE_ADD = r"git worktree add -b docs/<slug> \S*\.worktrees/docs-<slug> origin/<integration>"
WORKTREE_LINE = r"\bWorktree:"
GLOSSARY_FILE = r"docs/CONTEXT\.md"


def test_glossary_section_makes_the_docs_slug_worktree_with_the_quoted_command(glossary_units, matching):
    assert matching(glossary_units, WORKTREE_ADD) != []


def test_worktree_is_made_on_the_first_glossary_or_adr_write(glossary_units, matching):
    assert matching(glossary_units, r"\bfirst\b", r"\bworktree\b") != []


def test_glossary_writes_go_into_the_worktree_copy_of_context_md(glossary_units, matching):
    assert matching(glossary_units, GLOSSARY_FILE, r"\bworktree\b") != []


def test_adr_writes_go_under_the_worktree_docs_adr(glossary_units, matching):
    assert matching(glossary_units, r"\bADRs?\b", r"docs/adr", r"\bworktree\b") != []


def test_main_checkout_tracked_files_are_never_edited(glossary_units, matching):
    assert matching(glossary_units, r"\bmain checkout\b", r"\b(never|not)\b") != []


def test_worktree_writes_are_left_uncommitted(glossary_units, matching):
    assert matching(glossary_units, r"\buncommitted\b", r"\bworktree\b") != []


def test_run_with_a_worktree_line_reuses_that_worktree(glossary_units, matching):
    assert matching(glossary_units, WORKTREE_LINE, r"\breus(e|es|ed|ing)\b") != []


def test_glossary_reads_use_the_worktree_copy_while_it_exists(brainstorm_read_units, matching):
    assert matching(brainstorm_read_units, r"\bread", r"\bworktree\b", r"glossary|CONTEXT\.md|challenge") != []
