"""ship carries the latest growth line in its report and PR body, and records its own full runs.

Expected values come from spec test-time-budget, Behaviour 11, 12, 15 and Failure 30, data flow "Full
run in ship after a fix wave", and ticket TTB-04 criteria 7 and 8. ship's report and its PR body
carry the latest growth line for the ticket: run-tests' line when ship stands on run-tests' result,
or the line from ship's own full run when it ran one. Every full run, ship's included, writes the 25
slowest tests to the ledger and goes to the history script. The growth line never changes an
outcome.

The seam is skills/ship/SKILL.md: section "Report", section "Process", and the whole file where the
bundle names no section. This repo's branches have no PR; ship's merge commit message file
`.epf3/ship/<n>.merge.md` stands for the PR body (ledger, Bundle, Seams). The growth line is published as
the `Suite` line (ledger, Bundle, round 1: ship's Report template line "Suite <the latest `Suite`
line: run-tests' when the suite is reused, this run's otherwise>"), so it is matched as either the
word growth or the `Suite` line.
"""

GROWTH = r"\bgrowth\b|\bSuite`? line\b"
SUITE_LINE = r"\bSuite\b"
PR_BODY = r"\bPR body\b|\bpull request\b|merge\.md|\bmerge (commit )?message\b"
RUN_TESTS = r"\brun-tests\b"
HISTORY_SCRIPT = r"suite-history|suite history|history script"
SLOWEST = r"\bslowest\b|--durations=25"
NEGATION = r"\bnever\b|\bnot\b|\bno\b|n't"
OUTCOME = r"\boutcome\b|\bgreen\b|\bgate\w*|\bfail\w*|\bverdict\b|\bmerge\b|\bblock\w*|\bhold\w*"


def test_ship_report_carries_the_growth_line(ship_section_units, unit_matches):
    assert unit_matches(ship_section_units("report"), SUITE_LINE, RUN_TESTS, flags=0), (
        "the ship Report section carries no `Suite` line taken from run-tests or this run"
    )


def test_ship_merge_message_carries_the_growth_line(ship_text, sentence_matches):
    assert sentence_matches(ship_text, GROWTH, PR_BODY), (
        "ship never puts the growth line in its PR body or merge message"
    )


def test_ship_standing_on_run_tests_carries_its_growth_line(ship_text, sentence_matches):
    assert sentence_matches(ship_text, GROWTH, RUN_TESTS), (
        "ship never carries run-tests' growth line when it stands on run-tests' result"
    )


def test_ship_full_run_records_with_the_history_script(ship_process_text, sentence_matches):
    assert sentence_matches(ship_process_text, r"\bfull\b", HISTORY_SCRIPT), (
        "ship Process does not send its own full run to the history script"
    )


def test_ship_full_run_writes_the_25_slowest_tests(ship_text, sentence_matches):
    assert sentence_matches(ship_text, SLOWEST), (
        "ship never writes its full run's 25 slowest tests to its ledger"
    )


def test_ship_says_timing_lines_never_change_the_outcome(ship_section_units, unit_matches):
    assert unit_matches(ship_section_units("process"), GROWTH, NEGATION, OUTCOME), (
        "ship never says the growth line leaves the outcome alone"
    )
