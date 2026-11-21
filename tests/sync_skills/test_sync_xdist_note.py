"""The pytest-xdist note in sync-skills' report.

Expected values come from spec test-time-budget, Behaviour 23 (the line, quoted verbatim below as
NOTE, and "it changes nothing in the repo"), Behaviour 24 (sync-skills runs the same check and says
the same line), Addendum 1 Behaviour 36 (the line is said on every sync while pytest-xdist is still
missing from the full run's environment; there is no record of having said it), the technical
constraint that the skills change no product repo's dependencies or test configuration, and ticket
TTB-09 criteria 1, 2 and 3. A pytest repo with xdist, or a jest repo, gets no line.

The seam is skills/sync-skills/SKILL.md, read as instructions by an agent. The note's units are every
unit of a section whose heading names xdist, plus every unit elsewhere in the file that names xdist.
A section runs from its heading to the next heading of the same or a higher level; a `#` line inside
a fenced block is no heading. A unit is one prose paragraph, one heading, one list item, one table
row or one fenced block, whitespace collapsed, backticks and bold markers removed. A stripped unit
also has NOTE removed and "pytest-xdist" shortened to "xdist", so the words inside the note ("not
found", "full run", "pytest") never satisfy a condition by themselves.
"""

import re
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
SYNC_SKILL = REPO / "skills" / "sync-skills" / "SKILL.md"

NOTE = "pytest-xdist not found; adding it as a dev dependency lets the full run go parallel"

XDIST = r"\bxdist\b"
REPORT = r"\breport\b"
REPORT_HEADING = r"^(\d+\.\s*)?report$"
CHECK = r"\bcheck"
CHECK_SOURCE = (
    r"python-pytest|\b(pytest|stack) profile\b|\bprofile'?s\b|\bsame check\b|\bsetup-skills\b"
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
EVERY_SYNC = (
    r"\b(every|each) (sync|run|time)\b|\bonce (per|each|every) sync\b|\bagain\b|\bwhenever\b"
    r"|\bon every\b"
)
NO_RECORD = (
    r"\bno (record|state|marker|stamp|memory)\b"
    r"|\b(keeps?|writes?|stores?|leaves?|holds?) no (record|state|marker|stamp|file)\b"
    r"|\b(does not|doesn't|do not|don't|never|not|nor)\s+(\w+\s+){0,2}?"
    r"(record|remember|store|track)s?\b"
    r"|\bwithout (a |any )?(record|state|marker|stamp)\b"
    r"|\bnothing (is )?(recorded|remembered|stored)\b"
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


def sections_where(text, pattern):
    """The raw text under every heading whose title matches `pattern`, each up to the next heading
    of the same or a higher level."""
    lines = text.splitlines()
    headings = _headings(lines)
    found = []
    for position, (index, match) in enumerate(headings):
        if not re.search(pattern, match.group(2).strip(), re.IGNORECASE):
            continue
        level = len(match.group(1))
        end = len(lines)
        for later, later_match in headings[position + 1 :]:
            if len(later_match.group(1)) <= level:
                end = later
                break
        found.append("\n".join(lines[index + 1 : end]))
    return found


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
def sync_skill_text():
    return SYNC_SKILL.read_text(encoding="utf-8")


@pytest.fixture
def whole_file_units(sync_skill_text):
    """Stripped units of the whole sync-skills SKILL.md."""
    return [_stripped(unit) for unit in units(sync_skill_text)]


@pytest.fixture
def xdist_note_units(sync_skill_text):
    """Stripped units of every section whose heading names xdist, plus every other unit of the file
    that names xdist before stripping."""
    in_sections = [
        _plain(unit) for raw in sections_where(sync_skill_text, XDIST) for unit in units(raw)
    ]
    naming_xdist = [
        _plain(unit) for unit in units(sync_skill_text) if re.search(XDIST, _plain(unit), re.IGNORECASE)
    ]
    return [_stripped(unit) for unit in in_sections + naming_xdist]


@pytest.fixture
def report_units(sync_skill_text):
    """Plain units of the Report section (its heading may carry a step number)."""
    return [_plain(unit) for raw in sections_where(sync_skill_text, REPORT_HEADING) for unit in units(raw)]


def test_sync_skills_carries_the_xdist_note_verbatim(sync_skill_text):
    plain_text = " ".join(_plain(unit) for unit in units(sync_skill_text))

    assert NOTE in plain_text, f"sync-skills does not carry the line {NOTE!r} verbatim"


def test_sync_report_carries_the_xdist_note(xdist_note_units, report_units):
    in_report = _any_matches(xdist_note_units, REPORT) or _any_matches(report_units, XDIST)

    assert in_report, "sync-skills does not put the pytest-xdist line in its report"


def test_sync_xdist_note_uses_the_check_setup_skills_uses(xdist_note_units):
    assert _any_matches(xdist_note_units, CHECK, CHECK_SOURCE), (
        "sync-skills does not check for pytest-xdist with the check setup-skills uses (the pytest "
        "profile's check, in the full run's environment)"
    )


def test_sync_xdist_note_depends_on_xdist_missing_from_the_full_run_environment(xdist_note_units):
    assert _any_matches(xdist_note_units, ABSENT), (
        "sync-skills gives the pytest-xdist line without making it depend on xdist being missing, so a "
        "repo with xdist would get it too"
    )


def test_sync_xdist_note_is_given_only_to_a_pytest_repo(xdist_note_units):
    assert _any_matches(xdist_note_units, PYTEST_STACK), (
        "sync-skills does not limit the pytest-xdist line to a pytest repo"
    )


def test_sync_gives_a_jest_repo_no_xdist_note(xdist_note_units):
    giving = [
        unit
        for unit in xdist_note_units
        if re.search(OTHER_STACK, unit, re.IGNORECASE) and not re.search(STACK_NEGATION, unit, re.IGNORECASE)
    ]

    assert giving == [], "sync-skills gives the pytest-xdist line to a non-pytest stack"


def test_sync_xdist_note_changes_nothing_in_the_repo(sync_skill_text, xdist_note_units):
    rules_units = [
        _stripped(unit)
        for raw in sections_where(sync_skill_text, r"^rules$")
        for unit in units(raw)
        if re.search(XDIST, _plain(unit), re.IGNORECASE)
    ]

    found = xdist_note_units + rules_units

    assert (
        _any_matches(found, CHANGES_NOTHING)
        or _any_matches(found, NOTHING_COMMITTED)
        or _any_matches(found, UNCHANGED, REPO_SUBJECT)
    ), "sync-skills does not say the pytest-xdist line changes nothing in the repo"


def test_sync_skills_never_tells_the_repo_to_add_pytest_xdist(whole_file_units):
    adding = [
        unit
        for unit in whole_file_units
        if re.search(ADD_XDIST, unit, re.IGNORECASE) and not re.search(NEGATION, unit, re.IGNORECASE)
    ]

    assert adding == [], "sync-skills tells the agent to add pytest-xdist to the repo's dependencies"


def test_sync_skills_never_writes_n_into_the_repo_pytest_options(whole_file_units):
    writing = [
        unit
        for unit in whole_file_units
        if ((re.search(N_FLAG, unit) and re.search(TEST_CONFIG, unit, re.IGNORECASE)) or re.search(N_AUTO, unit))
        and not re.search(NEGATION, unit, re.IGNORECASE)
    ]

    assert writing == [], "sync-skills writes a pytest -n option into the repo's test configuration"


def test_sync_says_the_xdist_note_on_every_sync(xdist_note_units):
    assert _any_matches(xdist_note_units, EVERY_SYNC), (
        "sync-skills does not say the pytest-xdist line on every sync while xdist is still missing, so a "
        "second sync would stay silent"
    )


def test_sync_keeps_no_record_of_having_said_the_xdist_note(xdist_note_units):
    assert _any_matches(xdist_note_units, NO_RECORD), (
        "sync-skills does not state that it keeps no record of having said the pytest-xdist line"
    )
