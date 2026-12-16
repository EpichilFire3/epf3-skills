"""Entering and leaving brainstorm's auto mode.

Expected values come from spec brainstorm-autopilot, Behaviour 1-7, and ticket BA-01 criteria 1 and
2: `auto` as the first word of the arguments selects auto mode and is not part of the topic;
`/brainstorm auto <topic>` opens a ledger reading `Mode: auto` under `Status:`; `/brainstorm auto
<slug>` on an open ledger and "auto from here" switch to auto mode; "stop" or "manual" switch back,
with the current round's questions put to the user unanswered; `/brainstorm <slug>` without `auto`
resumes interactive, and a ledger with no `Mode:` line gains none and is interactive; `/brainstorm
auto <slug>` on a `greenlit` or `handed off` ledger refuses, names `to-spec` with the ledger path,
and changes nothing.

Seam: skills/brainstorm/SKILL.md, section "Auto mode", read whole.
"""

import re


def test_brainstorm_has_a_level_two_auto_mode_heading(brainstorm_text):
    assert re.findall(r"^## Auto mode\s*$", brainstorm_text, re.MULTILINE | re.IGNORECASE) != []


def test_auto_as_first_word_of_the_arguments_selects_auto_mode(auto_units, matching):
    assert matching(auto_units, r"\bfirst word\b", r"\bauto\b", r"\barguments?\b") != []


def test_first_word_auto_is_not_part_of_the_topic(auto_units, matching):
    assert matching(auto_units, r"\bfirst word\b", r"\btopic\b") != []


def test_brainstorm_auto_topic_starts_a_new_brainstorm(auto_units, matching):
    assert matching(auto_units, r"/brainstorm auto <topic>") != []


def test_auto_mode_ledger_carries_mode_auto_under_status(auto_units, matching):
    assert matching(auto_units, r"Mode: auto", r"Status:") != []


def test_brainstorm_auto_slug_on_an_open_ledger_switches_to_auto(auto_units, matching):
    assert matching(auto_units, r"/brainstorm auto <slug>", r"\bopen\b") != []


def test_auto_from_here_switches_the_ledger_to_mode_auto(auto_units, matching):
    assert matching(auto_units, r"auto from here", r"Mode: auto") != []


def test_auto_from_here_takes_the_current_questions_recommendations(auto_units, matching):
    assert matching(auto_units, r"auto from here", r"\brecommendations?\b") != []


def test_stop_or_manual_switches_to_mode_interactive(auto_units, matching):
    assert matching(auto_units, r"\bstop\b", r"\bmanual\b", r"Mode: interactive") != []


def test_stop_or_manual_puts_the_current_questions_unanswered(auto_units, matching):
    assert matching(auto_units, r"\bmanual\b", r"\bunanswered\b") != []


def test_plain_brainstorm_slug_resumes_interactive(auto_units, matching):
    assert matching(auto_units, r"/brainstorm <slug>", r"\binteractive\b") != []


def test_plain_resume_turns_mode_auto_into_mode_interactive(auto_units, matching):
    assert matching(auto_units, r"/brainstorm <slug>", r"Mode: interactive") != []


def test_ledger_with_no_mode_line_gains_none(auto_units, matching):
    assert matching(auto_units, r"\bno `?Mode:`? line\b", r"\bnone\b|\bunchanged\b|\bas it is\b") != []


def test_ledger_with_no_mode_line_is_interactive(auto_units, matching):
    assert matching(auto_units, r"\bno `?Mode:`? line\b", r"\binteractive\b") != []


def test_auto_on_a_greenlit_or_handed_off_ledger_refuses(auto_units, matching):
    assert matching(auto_units, r"\bgreenlit\b", r"\bhanded off\b", r"\brefus") != []


def test_refusal_names_to_spec_with_the_ledger_path(auto_units, matching):
    assert matching(auto_units, r"\brefus", r"\bto-spec\b", r"\bpath\b") != []


def test_refusal_changes_nothing_in_the_ledger(auto_units, matching):
    assert matching(auto_units, r"\brefus", r"\bnothing\b|\bunchanged\b") != []
