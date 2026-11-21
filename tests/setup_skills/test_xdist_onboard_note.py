"""The pytest-xdist note in setup-skills' onboarding report.

Expected values come from spec test-time-budget, Behaviour 23, its data flow "Plugin notice at setup
and sync", the technical constraint that the skills change no product repo's dependencies or test
configuration, and ticket TTB-07 criteria 1, 2 and 3. When setup-skills onboards a pytest repo whose
full run's environment lacks pytest-xdist (the same check the full run uses), the onboarding report
carries one line, quoted verbatim below as NOTE. It changes nothing in the repo. A repo with xdist,
or a non-pytest stack, gets no line.

The seam is skills/setup-skills/SKILL.md, read as instructions by an agent. The note, its condition
and its place in the report are read from the "Onboard" section without its "Not yet" subsection;
the rule against changing the repo's dependencies and test configuration is read from the whole
file. A section runs from its heading to the next heading of the same or a higher level; a `#` line
inside a fenced block is no heading. A unit is one prose paragraph, one heading, one list item, one
table row or one fenced block, whitespace collapsed, backticks and bold markers removed. A stripped
unit also has NOTE removed and "pytest-xdist" shortened to "xdist", so the words inside the note
("not found", "full run", "pytest") never satisfy a condition by themselves.
"""

import re
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
SETUP_SKILL = REPO / "skills" / "setup-skills" / "SKILL.md"

NOTE = "pytest-xdist not found; adding it as a dev dependency lets the full run go parallel"

XDIST = r"\bxdist\b"
REPORT = r"\breport\b"
CHECK = r"\bcheck"
CHECK_SOURCE = (
    r"python-pytest|\b(pytest|stack) profile\b|\bprofile'?s\b|\bsame check\b"
    r"|\bfull[- ]run'?s? (environment|interpreter|runner|prefix|command|check)\b"
    r"|\b(environment|interpreter|runner|prefix|command|check) (of|for|that|the) (the )?full run\b"
    r"|\bfull run uses\b"
)
ABSENT = (
    r"\bnot (available|installed|found|importable|present)\b|\bunavailable\b|\bmissing\b"
    r"|\babsent\b|\black\w*\b|\bwithout\b|\bno xdist\b|\bfail\w*"
)
PYTEST_STACK = r"\bpytest\b"
OTHER_STACK = r"\bjest\b|\bvitest\b|\btypescript\b|\bnode\b|\bjavascript\b"
STACK_NEGATION = r"\bnot\b|\bno\b|\bnever\b|n't|\bnothing\b|\bonly\b|\bskip\w*"
CHANGES_NOTHING = (
    r"\bchanges? nothing\b|\bnothing (is |else )?(changed|added|installed|written)\b|\bno changes?\b"
    r"|\bleaves? the repo\b|\breport[- ]only\b"
    r"|\b(does not|do not|doesn't|don't|never|not|nor)\s+(\w+\s+){0,2}?"
    r"(adds?|installs?|changes?|edits?|writes?|touch(es)?)\b"
)
NOTHING_COMMITTED = r"\bnothing is committed\b"
UNCHANGED = r"\bunchanged\b|\bstays? as (it is|they are)\b"
REPO_SUBJECT = (
    r"\b(repo|repository)'?s? (dependencies|test configuration)\b|\bdependencies\b"
    r"|\btest configuration\b|\bpytest options\b"
)
ADD_XDIST = (
    r"\b(adds?|adding|installs?|installing)\s+(the\s+)?xdist\b"
    r"|\b(uv add|uv pip install|pip install|poetry add)\b[^.;]*\bxdist\b"
)
N_FLAG = r"(?<![\w-])-n\b"
TEST_CONFIG = r"\baddopts\b|pytest\.ini|pyproject|setup\.cfg|tox\.ini|\bpytest options\b"
N_AUTO = r"(?<![\w-])-n auto\b"
NEGATION = r"\bnot\b|\bnever\b|\bno\b|n't|\bnothing\b|\bnor\b"

_HEADING = re.compile(r"^(#{1,6})\s+(.*?)\s*#*\s*$")
_FENCE = re.compile(r"^\s*(`{3,}|~{3,})")
_LIST_ITEM = re.compile(r"^\s*(\d+\.|[-*])\s+")
_TABLE_SEPARATOR = re.compile(r"^\|[\s:|-]+\|$")


def _fence_flags(lines):
    """For each line, True when it is a fence marker or inside a fenced block."""
    flags = []
    fence = None
    for line in lines:
        marker = _FENCE.match(line)
        if marker:
            if fence is None:
                fence = marker.group(1)[0]
            elif marker.group(1)[0] == fence:
                fence = None
            flags.append(True)
            continue
        flags.append(fence is not None)
    return flags


def _headings(lines):
    fenced = _fence_flags(lines)
    return [
        (index, match)
        for index, match in ((i, _HEADING.match(line)) for i, line in enumerate(lines))
        if match and not fenced[index]
    ]


def _span(lines, title):
    """(start, end) of the heading `title` through its section, or None when it is absent."""
    headings = _headings(lines)
    for position, (index, match) in enumerate(headings):
        if match.group(2).strip().lower() == title.lower():
            level = len(match.group(1))
            end = len(lines)
            for later, later_match in headings[position + 1 :]:
                if len(later_match.group(1)) <= level:
                    end = later
                    break
            return index, end
    return None


def read_section(text, title):
    """The raw text under the heading `title`, up to the next heading of the same or higher level."""
    lines = text.splitlines()
    found = _span(lines, title)
    if found is None:
        return ""
    start, end = found
    return "\n".join(lines[start + 1 : end])


def without_subsection(raw, title):
    """`raw` with the subsection headed `title`, heading included, cut out."""
    lines = raw.splitlines()
    found = _span(lines, title)
    if found is None:
        return raw
    start, end = found
    return "\n".join(lines[:start] + lines[end:])


def units(raw):
    """Prose paragraphs, list items, table rows and fenced blocks of `raw`, whitespace collapsed."""
    lines = raw.splitlines()
    fenced = _fence_flags(lines)
    found = []
    current = []

    def close():
        joined = " ".join(" ".join(current).split())
        if joined:
            found.append(joined)
        current.clear()

    in_fence = False
    for line, is_fenced in zip(lines, fenced):
        if is_fenced:
            if not in_fence:
                close()
                in_fence = True
            current.append(line)
            continue
        if in_fence:
            close()
            in_fence = False
        stripped = line.strip()
        if not stripped:
            close()
        elif _HEADING.match(line):
            close()
            current.append(line)
            close()
        elif stripped.startswith("|"):
            close()
            if not _TABLE_SEPARATOR.match(stripped):
                found.append(" ".join(stripped.split()))
        elif _LIST_ITEM.match(line):
            close()
            current.append(line)
        else:
            current.append(line)
    close()
    return found


def _plain(unit):
    return " ".join(unit.replace("`", "").replace("**", "").split())


def _stripped(unit):
    return re.sub(r"pytest-xdist", "xdist", _plain(unit).replace(NOTE, " "), flags=re.IGNORECASE)


def _any_matches(found, *patterns):
    return any(all(re.search(p, unit, re.IGNORECASE) for p in patterns) for unit in found)


@pytest.fixture
def setup_skill_text():
    return SETUP_SKILL.read_text(encoding="utf-8")


@pytest.fixture
def onboard_units(setup_skill_text):
    """Units of the Onboard section without its Not yet subsection, plain."""
    onboard = read_section(setup_skill_text, "Onboard")
    return [_plain(unit) for unit in units(without_subsection(onboard, "Not yet"))]


@pytest.fixture
def onboard_xdist_units(onboard_units):
    """Stripped Onboard units that mention xdist before stripping."""
    return [_stripped(unit) for unit in onboard_units if re.search(XDIST, unit, re.IGNORECASE)]


@pytest.fixture
def whole_file_units(setup_skill_text):
    """Stripped units of the whole setup-skills SKILL.md."""
    return [_stripped(unit) for unit in units(setup_skill_text)]


def test_onboarding_report_carries_the_xdist_note_verbatim(onboard_units):
    onboard_text = " ".join(onboard_units)

    assert NOTE in onboard_text, (
        "the setup-skills Onboard section does not carry the line "
        f"{NOTE!r} verbatim outside its Not yet subsection"
    )


def test_onboard_puts_the_xdist_note_in_the_onboarding_report(onboard_units):
    assert _any_matches(onboard_units, XDIST, REPORT), (
        "no unit of the setup-skills Onboard section puts the pytest-xdist line in the onboarding report"
    )


def test_xdist_note_uses_the_check_the_full_run_uses(onboard_xdist_units):
    assert _any_matches(onboard_xdist_units, CHECK, CHECK_SOURCE), (
        "the setup-skills Onboard section does not check for pytest-xdist with the full run's check "
        "(the pytest profile's check, in the full run's environment)"
    )


def test_xdist_note_depends_on_xdist_missing_from_the_full_run_environment(onboard_xdist_units):
    assert _any_matches(onboard_xdist_units, ABSENT), (
        "the setup-skills Onboard section gives the pytest-xdist line without making it depend on "
        "xdist being missing, so a repo with xdist would get it too"
    )


def test_xdist_note_is_given_only_to_a_pytest_repo(onboard_xdist_units):
    assert _any_matches(onboard_xdist_units, PYTEST_STACK), (
        "the setup-skills Onboard section does not limit the pytest-xdist line to a pytest repo"
    )


def test_onboard_gives_a_jest_repo_no_xdist_note(onboard_xdist_units):
    giving = [
        unit
        for unit in onboard_xdist_units
        if re.search(OTHER_STACK, unit, re.IGNORECASE)
        and not re.search(STACK_NEGATION, unit, re.IGNORECASE)
    ]

    assert giving == [], "the setup-skills Onboard section gives the pytest-xdist line to a non-pytest stack"


def test_onboard_states_the_xdist_note_changes_nothing_in_the_repo(setup_skill_text, onboard_xdist_units):
    rules_xdist_units = [
        _stripped(unit)
        for unit in units(read_section(setup_skill_text, "Rules"))
        if re.search(XDIST, unit, re.IGNORECASE)
    ]

    found = onboard_xdist_units + rules_xdist_units

    assert (
        _any_matches(found, CHANGES_NOTHING)
        or _any_matches(found, NOTHING_COMMITTED)
        or _any_matches(found, UNCHANGED, REPO_SUBJECT)
    ), (
        "neither the setup-skills Onboard section nor its Rules says the pytest-xdist line changes "
        "nothing in the repo"
    )


def test_setup_skills_never_tells_the_repo_to_add_pytest_xdist(whole_file_units):
    adding = [
        unit
        for unit in whole_file_units
        if re.search(ADD_XDIST, unit, re.IGNORECASE) and not re.search(NEGATION, unit, re.IGNORECASE)
    ]

    assert adding == [], "setup-skills tells the agent to add pytest-xdist to the repo's dependencies"


def test_setup_skills_never_writes_n_into_the_repo_pytest_options(whole_file_units):
    writing = [
        unit
        for unit in whole_file_units
        if (
            (re.search(N_FLAG, unit) and re.search(TEST_CONFIG, unit, re.IGNORECASE))
            or re.search(N_AUTO, unit)
        )
        and not re.search(NEGATION, unit, re.IGNORECASE)
    ]

    assert writing == [], "setup-skills writes a pytest -n option into the repo's test configuration"
