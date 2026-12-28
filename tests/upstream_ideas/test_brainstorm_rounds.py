"""brainstorm waits for quick lookups, keeps counting its questions and deletes a reversed ADR.

Expected values come from spec upstream-adoption, Behaviour 15 ("waits for quick repo lookups before it
sends a round's questions. It does not wait for long research."), Behaviour 16 ("question numbers
continue across all rounds of one ledger and are never reused, in auto mode too. The ledger records
the number on each decision and open question."; a ledger whose highest question is Q25 is followed
by Q26, in the same session or a resumed one) and Behaviour 17 ("deletes a reversed ADR when it writes
the replacement"), and ticket UA-02 criteria 8, 9 and 10.

Seam: skills/brainstorm/SKILL.md.
"""

import pytest

BRAINSTORM = "skills/brainstorm/SKILL.md"

WAITS = r"(?<!not )(?<!never )(?<!without )(?<!n't )\bwait(s|ing)?\b"
DOES_NOT_WAIT_FOR_RESEARCH = (
    r"(\bnot|\bnever|n't|\bwithout)\s+wait\w*\b[^.;]*\bresearch\b"
    r"|\bresearch\b[^.;]*(\bnot|\bnever|n't|\bwithout)\s+wait"
    r"|\bwait\w*\b[^.;]*\b(not|never)\b[^.;]*\bresearch\b"
)
# A question's number as the ticket writes it (Q25), as a placeholder (Q<n>), or named in prose.
NUMBER = r"\bQ(\d+|<\w+>|n\b)|\bnumber(s|ed|ing)?\b"
CONTINUES = r"\bcontinu|\bcarr(y|ies) on\b|\bacross\b|\bhighest\b|\bnever (restart|reset|reuse)"
# A number under the ledger template's `## Open` heading, before the next heading or the closing fence.
NUMBERED_OPEN_ENTRY = rf"##\s+Open\b(?:(?!##\s|```).)*?(?:{NUMBER})"


def test_round_waits_for_quick_repo_lookups(file_units, sentences_of, matching):
    sentences = sentences_of(file_units(BRAINSTORM))

    assert matching(sentences, WAITS, r"\blook-?ups?\b|\bExplore\b", r"\bquick|\bshort\b|\brepo\b") != [], (
        "brainstorm does not wait for quick repo lookups before a round"
    )


def test_round_does_not_wait_for_long_research(file_units, matching):
    assert matching(file_units(BRAINSTORM), DOES_NOT_WAIT_FOR_RESEARCH) != [], (
        "brainstorm does not say that a round goes out without waiting for long research"
    )


def test_question_numbers_continue_across_rounds(file_units, matching):
    assert matching(file_units(BRAINSTORM), r"\bquestions?\b|\bQ\d", NUMBER, CONTINUES, r"\brounds?\b") != [], (
        "question numbers do not continue across rounds"
    )


def test_question_numbers_are_never_reused(file_units, matching):
    never_reused = r"(\bnever|\bnot|n't|\bno)\b[^.;]*\breus|\bnever\b[^.;]*\b(twice|again)\b"

    assert matching(file_units(BRAINSTORM), NUMBER, never_reused) != [], "a question number may be reused"


def test_next_question_number_comes_from_the_ledger(file_units, matching):
    follows = r"\bhighest\b|\blast\b|\blargest\b|\bnext\b|\bcontinu"

    assert matching(file_units(BRAINSTORM), NUMBER, r"\bquestions?\b|\bQ\d", r"\bledger\b", follows) != [], (
        "the next question's number is not taken from the ledger, so a resumed session could restart it"
    )


def test_question_numbers_continue_in_auto_mode(file_units, section_units, matching):
    stated_in_the_section = matching(section_units(BRAINSTORM, "Auto mode"), NUMBER, CONTINUES)
    stated_with_the_rule = matching(file_units(BRAINSTORM), NUMBER, CONTINUES, r"\bauto mode\b")

    assert stated_in_the_section + stated_with_the_rule != [], "auto mode does not continue the numbering"


@pytest.mark.parametrize(
    "entry",
    [
        pytest.param(r"\bdecisions?\b", id="decision"),
        pytest.param(NUMBERED_OPEN_ENTRY, id="open-question"),
    ],
)
def test_ledger_records_the_number_on_each_entry(section_units, matching, entry):
    assert matching(section_units(BRAINSTORM, "The ledger"), NUMBER, entry) != [], (
        f"the ledger section records no question number with {entry}"
    )


def test_reversed_adr_is_deleted_when_replaced(section_units, matching):
    units = section_units(BRAINSTORM, "Glossary and ADRs")

    assert matching(units, r"\bADRs?\b", r"\brevers|\breplac|\bsupersed", r"\bdelet|\bremov") != [], (
        "a reversed ADR is not deleted when its replacement is written"
    )
