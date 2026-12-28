"""A vague request becomes a named change, and the guide behind it explains every term.

Expected values come from spec upstream-adoption, Behaviour 26 ("Given "make it cleaner", when Claude acts
on it, then its reply names the change it took that to mean ... The guide behind this explains, in our own
words: ..."), and ticket #219, criterion 11. The terms are the spec's list. A term is explained when one
unit holds it and at least five more words (ledger ruling); a bare list of the terms explains none.
"""

import re

import pytest

TERMS = [
    "visual hierarchy",
    "whitespace",
    "8-point grid",
    "type scale",
    "one accent colour",
    "contrast ratio",
    "optical alignment",
    "empty state",
    "skeleton screen",
    "micro-interaction",
    "affordance",
    "restraint",
    "idempotent",
    "invariant",
    "tracer bullet",
    "deep module",
    "seam",
    "guard clause",
    "blast radius",
    "feature flag",
    "backoff with jitter",
    "golden test",
    "single source of truth",
    "property-based test",
]


def _words_beside(term, unit):
    """The words of the unit once every listed term is taken out, or none when `term` is not in it."""
    text = unit.lower()
    if not re.search(rf"\b{re.escape(term)}", text):
        return []
    for listed in TERMS:
        text = text.replace(listed, " ")
    return re.findall(r"[a-z]+", text)


def test_skill_is_triggered_by_make_it_cleaner(skill_text):
    assert "make it cleaner" in skill_text.lower()


def test_skill_tells_the_user_which_change_it_took_the_request_to_mean(name_the_change_units, unit_matches):
    assert unit_matches(
        name_the_change_units, r"\bchange\b", r"\b(?:repl(?:y|ies)|tells?|says?|names?)\b", r"\b(?:repl(?:y|ies)|user|request)\b"
    )


@pytest.mark.parametrize("term", TERMS, ids=TERMS)
def test_guide_explains_the_term(words_units, term):
    longest = max(len(_words_beside(term, unit)) for unit in words_units)

    assert longest >= 5, f"no unit of words.md explains {term!r}"
