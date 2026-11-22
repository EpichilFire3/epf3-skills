"""The wide-run row of each stack profile's Commands table.

Expected values come from spec rerun-radius, Behaviour 36 (the wide run is the command named by a
`Wide-run command:` line in the repo's `## Agent workflow` block; with none named, the full command
is the wide run), and ticket RR-02 criterion 3 (a block with no `Wide-run command:` line resolves the
profile's wide-run row to the full command).

The seam is the table in section "Commands, run by the orchestrator, never by the author" of
skills/implement-tests/profiles/python-pytest.md and typescript-jest.md, columns Step, Command, If
absent. The wide-run row is the row whose Step cell names "wide". Its fallback is read from its
cells other than Step, since the bundle does not fix which of Command and If absent carries it.
"""

import re

WIDE_STEP = r"\bwide\b"
WIDE_RUN_LINE = r"Wide-run command"
FULL = r"\bfull\b"


def _wide_rows(rows):
    return [row for row in rows if row and re.search(WIDE_STEP, row[0], re.IGNORECASE)]


def test_profile_has_one_wide_run_row(profile_rows):
    steps = [row[0] for row in _wide_rows(profile_rows)]

    assert len(steps) == 1, f"the profile's Commands table has wide-run rows {steps!r}, not exactly one"


def test_wide_run_row_reads_the_wide_run_command_line(profile_rows):
    reading = [row for row in _wide_rows(profile_rows) if re.search(WIDE_RUN_LINE, " | ".join(row[1:]))]

    assert reading != [], (
        "the profile's wide-run row does not take its command from the `Wide-run command:` line of "
        "the repo's `## Agent workflow` block"
    )


def test_wide_run_row_falls_back_to_the_full_command(profile_rows):
    falling_back = [
        row for row in _wide_rows(profile_rows) if re.search(FULL, " | ".join(row[1:]), re.IGNORECASE)
    ]

    assert falling_back != [], (
        "the profile's wide-run row does not resolve to the full command when the repo's block has no "
        "`Wide-run command:` line"
    )
