"""The two optional lines in setup-skills' onboarding template of the `## Agent workflow` block.

Expected values come from spec rerun-radius, Behaviour 30 (the always-run list is one `Always-run
tests:` line in the block, and it is optional) and Behaviour 37 (the onboarding template carries the
`Wide-run command:` and `Always-run tests:` lines as optional lines), and ticket RR-02 criterion 1
(a fresh onboarding shows both lines as optional, commented-out or empty).

The seam is the fenced block in the Onboard section of skills/setup-skills/SKILL.md that carries a
`## Agent workflow` line. An entry is one line of that block, a wrapped continuation joined. A line
counts as optional when it carries the word "optional", when it sits inside an HTML comment, when
nothing follows its colon, or when a prose unit of the Onboard section names it and calls it
optional. The name may carry a parenthetical before its colon, as in "Wide-run command (optional):".
"""

import re

import pytest

LINES = [
    pytest.param("Wide-run command", id="wide-run-command"),
    pytest.param("Always-run tests", id="always-run-tests"),
]

OPTIONAL = r"\boptional\b"
_COMMENT_MARK = re.compile(r"<!--|-->")


def _name_with_colon(name):
    return re.escape(name) + r"(\s*\([^)]*\))?\s*:"


def _inside_comment(entry, state, upto):
    """Whether position `upto` of `entry` is inside an HTML comment, given the state at its start."""
    for mark in _COMMENT_MARK.finditer(entry[:upto]):
        state = mark.group() == "<!--"
    return state


def _optional_entries(entries, name):
    """The entries naming `name` that show it as optional, commented-out or empty."""
    found = []
    in_comment = False
    for entry in entries:
        named = re.search(_name_with_colon(name), entry)
        if named is not None:
            commented = _inside_comment(entry, in_comment, named.start())
            rest = _COMMENT_MARK.sub("", entry[named.end() :]).replace("`", "").replace("*", "").strip(" .")
            if commented or rest == "" or re.search(OPTIONAL, entry, re.IGNORECASE):
                found.append(entry)
        in_comment = _inside_comment(entry, in_comment, len(entry))
    return found


@pytest.mark.parametrize("name", LINES)
def test_onboard_template_carries_the_line_once(onboard_template_entries, name):
    assert any(entry.startswith("## Agent workflow") for entry in onboard_template_entries), (
        "setup-skills' Onboard section has no fenced block carrying the `## Agent workflow` template"
    )

    naming = [entry for entry in onboard_template_entries if re.search(_name_with_colon(name), entry)]

    assert len(naming) == 1, (
        f"the onboarding template of the `## Agent workflow` block carries {len(naming)} "
        f"`{name}:` lines, not exactly one"
    )


@pytest.mark.parametrize("name", LINES)
def test_onboard_template_shows_the_line_as_optional(onboard_template_entries, onboard_prose_units, name):
    in_block = _optional_entries(onboard_template_entries, name)
    in_prose = [
        unit
        for unit in onboard_prose_units
        if re.search(re.escape(name), unit) and re.search(OPTIONAL, unit, re.IGNORECASE)
    ]

    assert in_block + in_prose != [], (
        f"the onboarding template shows the `{name}:` line as a required entry: it is not called "
        "optional, not commented out and not left empty"
    )
