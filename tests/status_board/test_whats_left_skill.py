"""The whats-left skill: its sources, what it says without the board, and how it answers.

Seam: skills/whats-left/SKILL.md, the text Claude follows, read with its line breaks folded.

Spec upstream-adoption, Behaviour 43 (the board's open items, the run ledgers and the open tickets),
Failure 67 (without the board it says it cannot see open items) and Behaviour 27, rules 15 (sessions by
title, not ID) and 17 (one full answer after background work ends). Matched on the spec's own words, in any
case (ledger, Rulings).
"""

import re
from pathlib import Path

import pytest

SKILL = Path(__file__).resolve().parents[2] / "skills" / "whats-left" / "SKILL.md"


@pytest.fixture
def skill():
    return SKILL.read_text(encoding="utf-8")


@pytest.fixture
def prose(skill):
    return " ".join(skill.replace("**", "").split()).lower()


def test_skill_is_named_whats_left(skill):
    frontmatter = skill.split("---")[1]

    assert re.findall(r"^name:\s*(\S+)\s*$", frontmatter, re.MULTILINE) == ["whats-left"]


def code_fragments(markdown):
    """Each line of the fenced blocks and each inline code span: where a skill writes its commands."""
    fence = re.compile(r"^[ \t]*```[^\n]*\n(.*?)^[ \t]*```", re.MULTILINE | re.DOTALL)
    lines = [line for block in fence.findall(markdown) for line in block.splitlines()]
    spans = [" ".join(span.split()) for span in re.findall(r"`([^`]+)`", fence.sub("", markdown))]
    return lines + spans


def test_skill_reads_the_boards_open_items(skill, prose):
    """The panel shows what `list` of its reader, records.py, prints, so both list the same items.

    The skill runs that `list` either on records.py by name or on the path the board's config holds
    under "reader".
    """
    by_name = re.search(r"records\.py\S*\s+list\b", prose)
    by_config = (
        "claude-status-board/config.json" in prose
        and re.search(r"\breader\b", prose)
        and any(
            re.search(r"(?:^|\s)list(?:\s*$|\s*[|>;&)#]|\s+2>)", fragment.lower())
            for fragment in code_fragments(skill)
        )
    )

    assert by_name or by_config, "the skill runs `list` on neither records.py nor the board's configured reader"


@pytest.mark.parametrize("source", ["ledger", "ticket"])
def test_skill_reads_ledgers_and_tickets(prose, source):
    assert re.search(rf"\b{source}s?\b", prose), f"the skill does not name the {source}s"


def test_skill_says_it_cannot_see_open_items_without_the_board(prose):
    assert re.search(r"(cannot|can't|can not) see (\w+ ){0,3}open items", prose), (
        "the skill does not say it cannot see open items"
    )


def test_skill_names_sessions_by_title(prose):
    assert re.search(r"\btitle\b[^.]*\b(?:not|never)\b[^.]*\bids?\b|\bnever\b[^.]*\bids?\b[^.]*\btitle\b", prose), (
        "the skill does not say to name a session by its title, not its ID"
    )


def test_skill_gives_one_full_answer_after_background_work(prose):
    assert re.search(r"\bone full answer\b", prose), "the skill does not ask for one full answer"
    assert "background" in prose
