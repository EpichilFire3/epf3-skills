"""An experiment names what limited its result and configures every option as production would.

Expected values come from spec upstream-adoption, Behaviour 14 ("`experiment` names what limits the
result, taken from a profile, and configures every option as production would.") and ticket UA-02
criterion 7.

Seams: skills/experiment/SKILL.md and agents/experimenter.md, read together; the "Verdict" section of
agents/experimenter.md.
"""

EXPERIMENT_FILES = ("skills/experiment/SKILL.md", "agents/experimenter.md")

LIMIT = r"\blimit(s|ed|ing)?\b|\bbottleneck\b"


def test_limit_on_the_result_comes_from_a_profile(file_units, matching):
    assert matching(file_units(*EXPERIMENT_FILES), LIMIT, r"\bprofil(e|es|er|ed|ing)\b") != [], (
        "what limits the result is not taken from a profile"
    )


def test_verdict_names_what_limited_the_result(section_units, matching):
    assert matching(section_units("agents/experimenter.md", "Verdict"), LIMIT) != [], (
        "the experimenter's verdict does not name what limited the result"
    )


def test_every_option_is_configured_as_production_would_be(file_units, matching):
    options = r"\boptions?\b|\barms?\b|\bcandidates?\b"
    configured = r"\bconfigur|\bsettings?\b|\bset up\b|\btuned\b"

    assert matching(file_units(*EXPERIMENT_FILES), options, configured, r"\bproduction\b") != [], (
        "the options are not configured as production would be"
    )
