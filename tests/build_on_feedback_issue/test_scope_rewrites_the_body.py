"""Manage-tickets' scope block, run against a fake gh: the ticket marker goes on top, the two sections
go below, the original body stays word for word, and a second run changes nothing.

Expected values come from ticket #175, What to build "manage-tickets" ("on a feedback issue,
prepend the `epf3:ticket origin=<kind>` marker line and append `## What to build` and `## Acceptance
criteria` below the original body, which stays word for word. No new issue.") and acceptance
criterion 2 ("prepends the marker, appends the two sections, and leaves the original body
unchanged; a re-run is idempotent"). Seam: the fenced bash block of skills/manage-tickets/SKILL.md,
section "scope `<n>`", filled as Bundle round 1 (1) says the caller fills it, run under bash.

The marker line's form is the one on the ticket's own scoped body, `<!-- epf3:ticket
origin=discovered -->`, directly above the original body's first line (Ruling 5). The original body
is compared with its trailing newlines removed (Ruling 4).
"""

import pytest

FEEDBACK_BODY = (
    "<!-- epf3:feedback piece=implement kind=rule -->\n"
    "> *AI agent: skill-feedback | owner/name | fix/some-branch*\n"
    "\n"
    "## Concern\n"
    "\n"
    "> addressing a feedback ticket needn't be a new ticket\n"
)

SECTIONS = (
    "Build on the feedback issue itself.",
    "- [ ] Given a scoped feedback issue, then the input gate accepts it.",
    "Scope a test issue and read it back.",
)


@pytest.mark.parametrize(
    ("kind", "marker"),
    [
        ("bug", "<!-- epf3:ticket origin=bug -->"),
        ("discovered", "<!-- epf3:ticket origin=discovered -->"),
    ],
    ids=["bug", "discovered"],
)
def test_scope_prepends_the_ticket_marker_line(run_scope, kind, marker):
    (run,) = run_scope(FEEDBACK_BODY, SECTIONS, kind=kind)
    assert run.returncode == 0, run.stderr
    assert run.body.split("\n")[0] == marker


@pytest.mark.parametrize(
    "original",
    [
        FEEDBACK_BODY,
        FEEDBACK_BODY + "\nRan `gh issue list` with $HOME, $(date) and ${PATH}; said \"no\", 'yes', a\\b and a\\nb.\n",
        FEEDBACK_BODY + "\n100% of runs, %s and %d and %%.\n",
        FEEDBACK_BODY + "\n```text\nEOF\n```\n",
        FEEDBACK_BODY + "\n    indented line\n\ttabbed line\ntrailing spaces   \n\n\nafter two blank lines\n",
        FEEDBACK_BODY.rstrip("\n"),
        FEEDBACK_BODY + "\nCafé, 漢字, שלום.\n",
    ],
    ids=[
        "plain",
        "shell_metacharacters",
        "printf_format_specifiers",
        "heredoc_terminator_line",
        "indentation_tabs_and_blank_lines",
        "no_trailing_newline",
        "non_ascii",
    ],
)
def test_scope_keeps_the_original_body_word_for_word_below_the_marker(run_scope, original):
    (run,) = run_scope(original, SECTIONS)
    assert run.returncode == 0, run.stderr
    below_marker = run.body.partition("\n")[2]
    assert below_marker.startswith(original.rstrip("\n") + "\n"), run.body


def test_scope_appends_what_to_build_and_acceptance_criteria_below_the_original_body(run_scope):
    (run,) = run_scope(FEEDBACK_BODY, SECTIONS)
    assert run.returncode == 0, run.stderr
    tail = run.body.partition("\n")[2][len(FEEDBACK_BODY.rstrip("\n")) :]
    watched = {
        "## What to build",
        "Build on the feedback issue itself.",
        "## Acceptance criteria",
        "- [ ] Given a scoped feedback issue, then the input gate accepts it.",
    }
    picked = [line.strip() for line in tail.split("\n") if line.strip() in watched]
    assert picked == [
        "## What to build",
        "Build on the feedback issue itself.",
        "## Acceptance criteria",
        "- [ ] Given a scoped feedback issue, then the input gate accepts it.",
    ], run.body


def test_scope_run_twice_leaves_the_body_of_the_first_run(run_scope):
    first, second = run_scope(FEEDBACK_BODY, SECTIONS, runs=2)
    assert first.returncode == 0, first.stderr
    assert second.body == first.body
