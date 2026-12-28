"""research cites only the pages it opened.

Expected value comes from spec upstream-adoption, Behaviour 20 ("`research` cites only pages it opened
during that run.") and ticket UA-02 criterion 13. Seam: skills/research/SKILL.md.
"""


def test_research_cites_only_pages_opened_during_the_run(file_units, matching):
    units = file_units("skills/research/SKILL.md")

    assert matching(units, r"\bcit(e|es|ed|ing|ations?)\b", r"\bopen(s|ed)?\b", r"\brun\b") != [], (
        "research may cite a page it did not open during the run"
    )
