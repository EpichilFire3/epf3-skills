"""The ledger check lines of a resumed ship run say reused or ran, with the range.

Expected values come from ticket RR-10 criteria 1 and 3 ("the ledger names the reused results";
"each check line says reused or ran, with the range") and the ledger formats resume.md and SKILL.md
step 5 publish (ledger, Bundle, Published formats), verbatim:

    Check hooks            reused  origin/<target>..<H>   (ran <date>)
    Check hooks            ran     <H>..HEAD
    Check commit messages  ran     <H>..HEAD

and the ledger line name `ran origin/<target>..HEAD` of a fresh verify. The columns are alignment,
so lines are compared with whitespace collapsed.

Seams: skills/ship/resume.md, the fenced ledger block of "Reuse on resume." and the whole file for
the `ran origin/<target>..HEAD` name. The spec does not say SKILL.md step 5 holds that literal, so
no test requires it there.
"""

import re

import pytest

# A check line: `Check <name> reused|ran <a>..<b>`, optionally followed by a parenthesised note.
CHECK_LINE = re.compile(r"^Check\s+\S.*?\s+(reused|ran)\s+\S+\.\.\S+(\s+\(.*\))?$")
# A line of the block that is a check line at all; `Checks passed:` is a different line.
IS_CHECK_LINE = re.compile(r"^Check\s")

PUBLISHED = [
    pytest.param("Check hooks reused origin/<target>..<H> (ran <date>)", id="hooks_reused_up_to_h"),
    pytest.param("Check hooks ran <H>..HEAD", id="hooks_ran_since_h"),
    pytest.param("Check commit messages ran <H>..HEAD", id="commit_messages_ran_since_h"),
]


@pytest.mark.parametrize("line", PUBLISHED)
def test_resume_ledger_shows_published_check_line(reuse_ledger_lines, line):
    assert line in reuse_ledger_lines, (
        f"the Reuse on resume ledger block lacks the published line {line!r}"
    )


def test_every_resume_check_line_says_reused_or_ran_with_a_range(reuse_ledger_lines):
    check_lines = [line for line in reuse_ledger_lines if IS_CHECK_LINE.match(line)]

    without_verb_or_range = [line for line in check_lines if not CHECK_LINE.match(line)]

    assert without_verb_or_range == [], (
        "these check lines of the Reuse on resume block do not say reused or ran with a range"
    )


def test_resume_md_names_the_ran_line_of_a_fresh_verify_over_the_whole_range(resume_units, unit_matches):
    assert unit_matches(resume_units, r"\bran origin/<target>\.\.HEAD\b", flags=0), (
        "resume.md does not name the ledger line `ran origin/<target>..HEAD` of a fresh verify"
    )
