"""The /pause skill text after wsl-notify removed its idle toast.

Expected values come from spec merge-epf3-tools, Behaviour 30, and ticket MET-06 criterion 2: the
/pause skill no longer says that wsl-notify shows an idle toast. A paragraph that pairs "idle"
with "toast" is read as that claim, wherever the wording wraps.
"""

import re
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
PAUSE_SKILL = REPO / "skills" / "pause" / "SKILL.md"


def _paragraphs(text):
    blocks = re.split(r"\n\s*\n", text)
    return [" ".join(block.split()).lower() for block in blocks]


def test_pause_skill_does_not_describe_an_idle_toast():
    paragraphs = _paragraphs(PAUSE_SKILL.read_text(encoding="utf-8"))

    idle_toast_paragraphs = [p for p in paragraphs if "idle" in p and "toast" in p]

    assert idle_toast_paragraphs == []
