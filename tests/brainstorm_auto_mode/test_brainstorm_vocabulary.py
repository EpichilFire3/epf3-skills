"""Brainstorm's description and vocabulary for auto mode.

Expected values come from spec brainstorm-autopilot, Behaviour 28 and its technical constraint
"Rules out: 'autopilot' in brainstorm's or one-shot's design-stage text", and ticket BA-01 criterion
6: brainstorm's frontmatter description mentions auto mode, and the canonical term is "auto mode".

Seams: skills/brainstorm/SKILL.md, the frontmatter key `description`, and the whole file.
"""

import re


def test_brainstorm_description_mentions_auto_mode(brainstorm_description):
    assert re.findall(r"\bauto mode\b", brainstorm_description, re.IGNORECASE) != []


def test_brainstorm_text_never_says_autopilot(brainstorm_text):
    assert re.findall(r"autopilot", brainstorm_text, re.IGNORECASE) == []
