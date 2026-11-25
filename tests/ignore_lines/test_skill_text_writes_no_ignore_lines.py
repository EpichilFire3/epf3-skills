"""Only Install writes ignore lines: Onboard, experiment, brainstorm and to-spec add none, and sync runs no
ignore drift check.

Expected values come from spec epf3-root Behaviour 15 ("Onboard does not write .gitignore. No skill adds
its own folder to .gitignore (experiment, brainstorm and to-spec stop doing so). sync no longer checks the
ignore block for drift"), the technical constraint "epf3 writes ignore lines only to .gitignore, only
inside Install's marked region. Rules out: writing .git/info/exclude, and any skill appending its own
ignore line", and ticket ER-03's criteria 5 and 6.

The seams are skill text read as instructions by an agent (ledger Bundle, AC5 and AC6). A unit is one
prose paragraph, one heading, one list item, one table row or one fenced block, whitespace collapsed,
backticks and bold markers removed. A unit tells a write when it names an ignore file and a write verb,
no negation governs the verb, and it is not about Install's own region. The Onboard section runs from
`## Onboard` to the next level-two heading, without the `### The `.gitignore` region` subsection, which
is Install's template.
"""

import re
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
SKILLS = REPO / "skills"
SETUP_SKILL = SKILLS / "setup-skills" / "SKILL.md"
SYNC_SKILL = SKILLS / "sync-skills" / "SKILL.md"

IGNORE_FILE = r"\.gitignore\b|\bgitignore\b|info/exclude|\bignore (lines?|entry|entries|rules?|block|list)\b"
WRITE = (
    r"\b(add|adds|adding|append|appends|appending|write|writes|writing|create|creates|creating"
    r"|insert|inserts|inserting|echo)\b|>>"
)
NEGATED_WRITE = (
    r"\b(not|never|no longer|nor|don't|doesn't|stops?|stopped|no skill)\s+(\w+\s+){0,3}?"
    r"(add|adds|adding|append\w*|write|writes|writing|creat\w*|insert\w*|touch\w*|edit\w*)\b"
    r"|\bnothing (is )?(added|appended|written)\b"
)
DRIFT = r"\bdrift\w*|\bmissing\b|\black\w*|\bcompar\w*|\bout of date\b|\bstale\b|\bmismatch\w*"
NEGATED_DRIFT = (
    r"\b(not|never|no longer|nor|don't|doesn't|stops?|stopped|no|nothing)\s+(\w+\s+){0,3}?"
    r"(check\w*|compar\w*|runs?|look\w*|diff\w*|drift\w*)\b"
)
INSTALL_REGION = r"\bInstall\b|\bregion\b"

_HEADING = re.compile(r"^(#{1,6})\s+(.*?)\s*#*\s*$")
_FENCE = re.compile(r"^\s*(`{3,}|~{3,})")
_GITIGNORE_FENCE = re.compile(r"^\s*(`{3,}|~{3,})\s*gitignore\b")
_LIST_ITEM = re.compile(r"^\s*(\d+\.|[-*])\s+")
_TABLE_SEPARATOR = re.compile(r"^\|[\s:|-]+\|$")


def _headings(lines):
    """(index, level, title) of every heading outside a fenced block."""
    found = []
    fence = None
    for index, line in enumerate(lines):
        marker = _FENCE.match(line)
        if marker:
            if fence is None:
                fence = marker.group(1)[0]
            elif marker.group(1)[0] == fence:
                fence = None
            continue
        heading = _HEADING.match(line) if fence is None else None
        if heading:
            found.append((index, len(heading.group(1)), heading.group(2).strip()))
    return found


def _span(lines, pattern, level):
    """The index range of the first level-`level` heading whose title matches `pattern`, up to the next
    heading of the same or a higher level; None when there is none."""
    headings = _headings(lines)
    for position, (index, found_level, title) in enumerate(headings):
        if found_level == level and re.search(pattern, title):
            later = [start for start, later_level, _ in headings[position + 1 :] if later_level <= level]
            return index, (later[0] if later else len(lines))
    return None


def _onboard_lines():
    lines = SETUP_SKILL.read_text(encoding="utf-8").splitlines()
    span = _span(lines, r"^Onboard\b", 2)
    if span is None:
        return []
    section = lines[span[0] : span[1]]
    template = _span(section, r"^The `\.gitignore` region$", 3)
    if template is None:
        return section
    return section[: template[0]] + section[template[1] :]


def _units(lines):
    """Paragraphs, headings, list items, table rows and fenced blocks, whitespace collapsed, backticks and
    bold markers removed."""
    found = []
    current = []

    def close():
        joined = " ".join(" ".join(current).replace("`", "").replace("**", "").split())
        if joined:
            found.append(joined)
        current.clear()

    fence = None
    for line in lines:
        marker = _FENCE.match(line)
        if fence is not None:
            current.append(line)
            if marker and marker.group(1)[0] == fence:
                fence = None
                close()
            continue
        if marker:
            close()
            fence = marker.group(1)[0]
            current.append(line)
            continue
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
                current.append(line)
                close()
        elif _LIST_ITEM.match(line):
            close()
            current.append(line)
        else:
            current.append(line)
    close()
    return found


def _tells_ignore_write(unit):
    return (
        re.search(IGNORE_FILE, unit, re.IGNORECASE) is not None
        and re.search(WRITE, unit, re.IGNORECASE) is not None
        and re.search(NEGATED_WRITE, unit, re.IGNORECASE) is None
        and re.search(INSTALL_REGION, unit) is None
    )


def _tells_drift_check(unit):
    return (
        re.search(IGNORE_FILE, unit, re.IGNORECASE) is not None
        and re.search(DRIFT, unit, re.IGNORECASE) is not None
        and re.search(NEGATED_DRIFT, unit, re.IGNORECASE) is None
        and re.search(INSTALL_REGION, unit) is None
    )


# AC5: Onboard writes no .gitignore lines.


def test_onboard_section_tells_no_gitignore_write():
    onboard = _units(_onboard_lines())

    assert onboard != [], "skills/setup-skills/SKILL.md has no `## Onboard` section"
    assert [unit for unit in onboard if _tells_ignore_write(unit)] == []


def test_onboard_section_carries_no_gitignore_block():
    lines = _onboard_lines()

    assert lines != [], "skills/setup-skills/SKILL.md has no `## Onboard` section"
    assert [line for line in lines if _GITIGNORE_FENCE.match(line)] == []


# AC5: experiment, brainstorm and to-spec add no ignore line of their own.


@pytest.mark.parametrize(
    "rel",
    [
        "experiment/SKILL.md",
        "experiment/experimenter-prompt.md",
        "brainstorm/SKILL.md",
        "to-spec/SKILL.md",
        "to-spec/spec-reviewer-prompt.md",
    ],
    ids=["experiment_skill", "experimenter_prompt", "brainstorm_skill", "to_spec_skill", "spec_reviewer_prompt"],
)
def test_skill_text_adds_no_ignore_line(rel):
    text = (SKILLS / rel).read_text(encoding="utf-8")

    found = _units(text.splitlines())

    assert [unit for unit in found if _tells_ignore_write(unit)] == []


# AC6: sync runs no ignore drift check.


def test_sync_skill_runs_no_ignore_drift_check():
    found = _units(SYNC_SKILL.read_text(encoding="utf-8").splitlines())

    assert [unit for unit in found if _tells_drift_check(unit)] == []
