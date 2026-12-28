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


def test_skill_reads_the_boards_open_items(prose):
    """`records.py list` is what the panel shows, so both list the same items."""
    assert re.search(r"records\.py\S*\s+list\b", prose), "the skill does not run records.py list"


@pytest.mark.parametrize("source", ["ledger", "ticket"])
def test_skill_reads_ledgers_and_tickets(prose, source):
    assert re.search(rf"\b{source}s?\b", prose), f"the skill does not name the {source}s"


def test_skill_says_it_cannot_see_open_items_without_the_board(prose):
    assert re.search(r"(cannot|can't|can not) see (\w+ ){0,3}open items", prose), (
        "the skill does not say it cannot see open items"
    )


def test_skill_names_sessions_by_title(prose):
    assert re.search(r"\btitle\b[^.]*\bnot\b[^.]*\bids?\b|\bnever\b[^.]*\bids?\b[^.]*\btitle\b", prose), (
        "the skill does not say to name a session by its title, not its ID"
    )


def test_skill_gives_one_full_answer_after_background_work(prose):
    assert re.search(r"\bone full answer\b", prose), "the skill does not ask for one full answer"
    assert "background" in prose
