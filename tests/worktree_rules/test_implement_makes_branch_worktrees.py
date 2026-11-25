"""implement makes the ticket's worktree itself and hands its absolute path to the implementer.

Spec epf3-root, Behaviour 16: epf3 makes every worktree with `git worktree add` under the worktree
root `.worktrees/`, the folder named after its branch with every `/` replaced by `-` (branch
`fix/100-x` -> folder `fix-100-x`). Behaviour 17: implement, which dispatched the implementer with
`isolation: worktree`, creates the ticket's worktree before the dispatch and hands its absolute
path to the implementer. Ticket ER-01, criterion 5.

Every seam is Markdown read as instructions by an agent: skills/implement/SKILL.md, sections
"Dispatch" and "Chain"; skills/implement/implementer-prompt.md, sections "The dispatch" and
"Payload"; and, for the isolation request, those two files whole with skills/implement/worker.md
and agents/implementer.md. A sentence that negates or refuses isolation is excused.
"""

import pytest

IMPLEMENT_SKILL = "skills/implement/SKILL.md"
IMPLEMENTER_PROMPT = "skills/implement/implementer-prompt.md"

WORKTREE_ADD = r"\bworktree\s+add\b"
UNDER_ROOT = r"\.worktrees\b|\bworktree root\b"
FLATTENED = r"`/`[^`]{0,60}`-`|\bslash(es)?\b|\bfix-100-x\b"

IMPLEMENT_TEXTS = [
    IMPLEMENT_SKILL,
    IMPLEMENTER_PROMPT,
    "skills/implement/worker.md",
    "agents/implementer.md",
]


def test_implement_makes_the_ticket_worktree_with_git_worktree_add(section_units, matching):
    units = section_units(IMPLEMENT_SKILL, "Dispatch", "Chain")

    assert matching(units, WORKTREE_ADD) != []


def test_every_worktree_add_in_implement_is_under_the_worktree_root(section_units, units_lacking):
    units = section_units(IMPLEMENT_SKILL, "Dispatch", "Chain")

    outside_root = units_lacking(units, WORKTREE_ADD, UNDER_ROOT)

    assert outside_root == []


def test_implement_names_the_worktree_folder_after_the_branch_with_slashes_flattened(section_units, matching):
    units = section_units(IMPLEMENT_SKILL, "Dispatch", "Chain")

    assert matching(units, FLATTENED) != []


def test_implementer_prompt_hands_the_worktree_by_absolute_path(section_units, matching):
    units = section_units(IMPLEMENTER_PROMPT, "The dispatch", "Payload")

    assert matching(units, r"\babsolute\b", r"\bworktree\b") != []


@pytest.mark.parametrize("relative", IMPLEMENT_TEXTS, ids=IMPLEMENT_TEXTS)
def test_implement_text_asks_for_no_isolation(file_units, unexcused, relative):
    asks = unexcused(file_units(relative), r"\bisolation\b")

    assert asks == []
