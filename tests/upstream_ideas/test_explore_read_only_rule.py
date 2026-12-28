"""The Explore agent's read-only rule is one plain sentence.

Expected values come from spec upstream-adoption, Behaviour 23 ("The Explore agent's all-capitals block
becomes one plain sentence with the same meaning.") and ticket UA-02 criterion 16 ("the read-only rule
is one plain sentence with no all-capitals block"). Seam: agents/Explore.md, after the frontmatter.
"""

import re

# Three or more words in capitals in a row, inline code left out.
CAPITALS_RUN = r"\b[A-Z][A-Z'-]+(?:[\s,.:;()=*!-]+[A-Z][A-Z'-]*\b){2,}"


def test_explore_has_no_all_capitals_block(body_text):
    prose = re.sub(r"`[^`]*`", "", body_text("agents/Explore.md"))

    assert [match.group(0) for match in re.finditer(CAPITALS_RUN, prose)] == []


def test_explore_states_the_read_only_rule_in_a_plain_sentence(file_units, sentences_of, matching):
    plain = [sentence for sentence in sentences_of(file_units("agents/Explore.md")) if sentence != sentence.upper()]

    read_only = (
        r"\bread[- ]only\b|(\bnever|\bnot|\bcannot|n't|\bno)\b[^.;]*\b(writ(e|es|ing)|edit|modif(y|ies)|chang(e|es)|creat(e|es))\b"
    )
    assert matching(plain, read_only) != [], "agents/Explore.md does not state the read-only rule in a plain sentence"
