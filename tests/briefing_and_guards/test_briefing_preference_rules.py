"""The startup briefing states the two preferences that no single skill owns.

Expected values come from spec upstream-adoption, Behaviour 27, rule 3 ("On a denied permission, stop and
explain") and rule 17 ("Send one full answer after background work ends"), and ticket UA-06 criterion 2.

Seam: session-brief.py run as the SessionStart hook with no argument, which prints the rules text. A rule is
looked for in two neighbouring sentences, so it may be split over a full stop but not over the whole text.
"""

import re

import pytest


@pytest.fixture
def passages(briefing):
    """Every two neighbouring sentences of the rules text, whitespace collapsed."""
    sentences = re.split(r"(?<=[.;])\s+", " ".join(briefing().split()))
    return [" ".join(sentences[index : index + 2]) for index in range(len(sentences))]


def _matching(passages, *patterns):
    return [passage for passage in passages if all(re.search(p, passage, re.IGNORECASE) for p in patterns)]


def test_briefing_says_to_stop_and_explain_on_a_denied_permission(passages):
    denied = r"\bden(?:y|ied|ies|ial)\b|\brefus|\bdeclin"
    said_what_for = r"\b(?:say(?:s|ing)?|stat(?:es?|ing))\b[^.;]*\bwhat\b[^.;]*\bfor\b"
    explain = r"\bexplain|\bsay why\b|\btell the user\b|" + said_what_for

    assert _matching(passages, denied, r"\bpermissions?\b", r"\bstop\b", explain) != [], (
        "the briefing does not say to stop and explain on a denied permission"
    )


def test_briefing_asks_for_one_full_answer_after_background_work(passages):
    one_answer = r"\b(?:one|full|whole|complete)\b[^.;]*\b(?:answer|message|reply)\b"

    assert _matching(passages, r"\bbackground\b", one_answer) != [], (
        "the briefing does not ask for one full answer after background work"
    )
