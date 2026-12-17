"""Onboard's Agent workflow template carries the Preview command line, commented, and sync-skills does
not count it as drift.

Expected values come from spec frontend-visual-suite Behaviour 25: the template carries a commented
`- Preview command: <command that serves the UI>, then <the URL it serves>` line beside Wide-run command,
and sync-skills does not count that line as drift. The line's text is the spec's quotation.

Seams: the fenced block of skills/setup-skills/SKILL.md's Onboard section that carries a `## Agent
workflow` line, and the "Onboard drift" section of skills/sync-skills/SKILL.md, read through the
rerun_radius readers (conftest.py). An entry is one line of the block, a wrapped continuation joined. A
line is commented when its text sits inside an HTML comment, the comment form Markdown has. "Beside"
means neighbouring entries once entries that are only a comment marker are left out (ledger ruling).
"""

import re

PREVIEW_LINE = "Preview command: <command that serves the UI>, then <the URL it serves>"
WIDE_RUN = re.compile(r"Wide-run command(\s*\([^)]*\))?\s*:")
COMMENT_MARK = re.compile(r"<!--|-->")

ACCEPTS = (
    r"\boptional\b|\bno drift\b|\bnot (a |as |reported as |counted as )?drift\b"
    r"|\bnever (a |as |reported as |counted as )?drift\b|\bwith or without\b|\bpresent or absent\b"
    r"|\babsent or present\b|\beither way\b|\bignor(e|es|ed|ing)\b|\bnot count(ed)?\b|\bdoes not count\b"
)


def _plain(entry):
    return entry.replace("`", "")


def _inside_comment(entry, state, upto):
    for mark in COMMENT_MARK.finditer(entry[:upto]):
        state = mark.group() == "<!--"
    return state


def _commented_preview_entries(entries):
    found = []
    in_comment = False
    for entry in entries:
        text = _plain(entry)
        at = text.find(PREVIEW_LINE)
        if at >= 0 and _inside_comment(text, in_comment, at):
            found.append(entry)
        in_comment = _inside_comment(text, in_comment, len(text))
    return found


def _content_entries(entries):
    return [entry for entry in entries if COMMENT_MARK.sub("", entry).strip()]


def test_onboard_template_carries_the_preview_command_line_once(onboard_template_entries):
    carrying = [entry for entry in onboard_template_entries if PREVIEW_LINE in _plain(entry)]

    assert len(carrying) == 1, f"template entries carrying the Preview command line: {carrying}"


def test_onboard_template_comments_the_preview_command_line_out(onboard_template_entries):
    assert _commented_preview_entries(onboard_template_entries) != [], (
        "the Preview command line of the onboarding template is not inside an HTML comment"
    )


def test_preview_command_line_sits_beside_the_wide_run_command_line(onboard_template_entries):
    entries = _content_entries(onboard_template_entries)
    preview = [index for index, entry in enumerate(entries) if PREVIEW_LINE in _plain(entry)]
    wide_run = [index for index, entry in enumerate(entries) if WIDE_RUN.search(_plain(entry))]

    assert [(p, w) for p in preview for w in wide_run if abs(p - w) == 1] != [], (
        f"Preview command entries at {preview}, Wide-run command entries at {wide_run}: not neighbours"
    )


def test_onboard_drift_does_not_count_the_preview_command_line(onboard_drift_units):
    accepting = [
        unit
        for unit in onboard_drift_units
        if re.search(r"Preview command", unit) and re.search(ACCEPTS, unit, re.IGNORECASE)
    ]

    assert accepting != [], "sync-skills' Onboard drift section does not exempt the Preview command line from drift"
