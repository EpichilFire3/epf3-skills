"""The ship reviewers look for reachable bugs, code fitted to a test and loosened checks.

Expected values come from spec upstream-adoption, Behaviour 8 ("when the finding names the input that
triggers it, then it blocks the merge. When the right behaviour is unclear, the finding goes to the
user. A finding with no triggering input does not block.") and Behaviour 9 (code fitted to a test's
own input on the Spec axis, loosened timeouts and CI checks on the Standards axis, "in their existing
tables and with no added review pass"), and ticket UA-02 criteria 1 and 2.

Seams: agents/ship-reviewer.md, and for what a finding leads to also the Markdown of skills/ship/.
"""

import re

import pytest

REVIEWER = "agents/ship-reviewer.md"
REVIEW_FILES = (REVIEWER, "skills/ship/SKILL.md", "skills/ship/checks.md", "skills/ship/reviewer-prompt.md")

TRIGGERING_INPUT = r"\btrigger\w*\b.*\binputs?\b|\binputs?\b.*\btrigger"
NO_TRIGGERING_INPUT = (
    r"\b(no|without|not|lacks?|lacking|missing|cannot|neither)\b[^.;]*\b(trigger|input)|n't\b[^.;]*\b(trigger|input)"
)
BLOCKS = r"(?<!not )(?<!never )(?<!n't )(?<!non-)\bblock(s|ing|er|ers)?\b"
DOES_NOT_BLOCK = r"(\bnot|\bnever|n't|\bcannot)\s+(a\s+)?block|\bnon-?blocking\b|\bnever blocks\b|\badvisory\b"
LOOSENED = r"\bloosen|\brelax|\bweaken|\brais(e|es|ed|ing)\b|\blengthen"


def test_standards_axis_looks_for_bugs_the_spec_does_not_mention(section_units, matching):
    units = section_units(REVIEWER, "Standards axis")

    assert matching(units, r"\bbugs?\b", r"\bspec\b|\breachable\b|\btrigger") != [], (
        "the Standards axis does not look for bugs the spec does not mention"
    )


def test_bug_with_a_triggering_input_blocks_the_merge(file_units, sentences_of, matching):
    sentences = sentences_of(file_units(*REVIEW_FILES))

    assert matching(sentences, TRIGGERING_INPUT, BLOCKS) != [], (
        "no sentence says a finding that names the triggering input blocks"
    )


def test_bug_whose_right_behaviour_is_unclear_goes_to_the_user(file_units, matching):
    units = file_units(*REVIEW_FILES)

    assert matching(units, r"\bbehaviou?r\b", r"\bunclear\b|\bnot clear\b|\bambiguous\b", r"\buser\b") != [], (
        "a bug whose right behaviour is unclear is not sent to the user"
    )


def test_bug_with_no_triggering_input_does_not_block(file_units, matching):
    units = file_units(*REVIEW_FILES)

    assert matching(units, NO_TRIGGERING_INPUT, r"\btrigger", DOES_NOT_BLOCK) != [], (
        "nothing says a finding with no triggering input does not block"
    )


def test_spec_axis_table_checks_for_code_fitted_to_a_test_input(section_units, matching):
    rows = [unit for unit in section_units(REVIEWER, "Spec axis") if unit.startswith("|")]

    fitted = r"\bfit(s|ted|ting)?\b|\btailored\b|\bspecial[- ]cas|\bhard-?cod"
    assert matching(rows, fitted, r"\btests?\b", r"\binputs?\b") != [], (
        "no row of the Spec axis table checks for code fitted to a test's own input"
    )


@pytest.mark.parametrize(
    "guard",
    [
        pytest.param(r"\btimeouts?\b", id="timeout"),
        pytest.param(r"\bCI\b", id="ci-check"),
    ],
)
def test_standards_axis_table_checks_for_a_loosened_guard(section_units, matching, guard):
    rows = [unit for unit in section_units(REVIEWER, "Standards axis") if unit.startswith("|")]

    assert matching(rows, guard, LOOSENED) != [], f"no row of the Standards axis table matches {guard} loosened"


def test_reviewer_gains_no_new_axis(file_units):
    headings = [unit for unit in file_units(REVIEWER) if re.match(r"^#{1,6}\s.*\baxis$", unit, re.IGNORECASE)]

    assert sorted(headings) == ["## Fix axis", "## Spec axis", "## Standards axis"]
