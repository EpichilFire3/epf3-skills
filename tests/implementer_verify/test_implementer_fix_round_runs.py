"""In a fix round the implementer runs the findings' tests and the radius of its fix, nothing wider.

Expected values come from spec rerun-radius, Behaviour 16 ("In a fix round it runs the tests the
findings name plus the radius run of its own fix, and nothing wider.") and ticket RR-05 criterion 3
("Given a fix round, when the implementer verifies, then it runs the named tests and the radius of
its fix only.").

Seam: agents/implementer.md, the implementer subagent's system prompt, section "Fix rounds".
"""

WIDE_OR_FULL = r"\bwide[- ]run\b|\bfull[- ](run|suite)s?\b"


def test_fix_round_runs_the_tests_the_findings_name(implementer_section_sentences, unit_matches):
    sentences = implementer_section_sentences("fix rounds")

    assert unit_matches(sentences, r"\brun", r"\bfindings?\b", r"\btests?\b"), (
        "the implementer's Fix rounds section does not run the tests the findings name"
    )


def test_fix_round_runs_the_radius_of_its_own_fix(implementer_section_sentences, unit_matches):
    sentences = implementer_section_sentences("fix rounds")

    assert unit_matches(sentences, r"\bradius\b", r"\bfix\b"), (
        "the implementer's Fix rounds section does not run the radius run of its own fix"
    )


def test_fix_round_runs_nothing_wider(implementer_section_sentences, unexcused_sentences):
    sentences = implementer_section_sentences("fix rounds")
    assert sentences != [], "the implementer's system prompt has no Fix rounds section to read"

    assert unexcused_sentences(sentences, WIDE_OR_FULL) == [], (
        "the implementer's Fix rounds section runs the wide or the full run, wider than the radius of its fix"
    )
