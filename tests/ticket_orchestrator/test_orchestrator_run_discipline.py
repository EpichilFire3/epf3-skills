"""The run discipline the ticket orchestrator states for every stage it drives.

Ticket #183, acceptance criterion 2, and its What to build paragraph. The user's ruling, 2026-11-26:
"one confirming run at the final head (radius or file-scoped where the diff allows); no suite runs on
intermediate commits, never two suites at once". Findings are fixed by reading and editing; a suite
run is a last resort; there is no run-repair-run loop, and run-tests' rounds count against its time
box, which ends them.

The seam is the body of agents/ticket-orchestrator.md, Markdown read as instructions. Text is
whitespace-collapsed; "in one sentence" means no `.`, `!` or `?` followed by whitespace falls between
the phrases.
"""

NEGATION = r"(?i)(\b(never|not|no)\b|n't\b)"


def test_one_confirming_run_at_the_final_head(orchestrator_text, has_sentence_with):
    assert has_sentence_with(
        orchestrator_text,
        r"(?i)\bone\b",
        r"(?i)\bconfirming\b",
        r"(?i)\brun\b",
        r"(?i)\bfinal head\b",
    ), "no sentence gives one confirming run at the final head"


def test_confirming_run_is_radius_or_file_scoped_where_the_diff_allows(
    orchestrator_text, has_sentence_with
):
    assert has_sentence_with(
        orchestrator_text,
        r"(?i)\bradius\b",
        r"(?i)\bfile-scoped\b",
        r"(?i)\bdiff\b",
    ), "no sentence gives a radius or file-scoped run where the diff allows"


def test_confirming_run_is_the_wide_run_otherwise(orchestrator_text, has_sentence_with):
    assert has_sentence_with(
        orchestrator_text,
        r"(?i)\bwide\b",
        r"(?i)\b(otherwise|else)\b",
    ), "no sentence gives the wide run for a diff that is not limited to named files"


def test_no_suite_run_on_an_intermediate_commit(orchestrator_text, has_sentence_with):
    assert has_sentence_with(
        orchestrator_text,
        NEGATION,
        r"(?i)\bintermediate\b",
        r"(?i)\bcommits?\b",
        r"(?i)\b(suites?|runs?)\b",
    ), "no sentence rules out a suite run on an intermediate commit"


def test_never_two_suites_at_once(orchestrator_text, has_sentence_with):
    assert has_sentence_with(
        orchestrator_text,
        r"(?i)\bnever\b",
        r"(?i)\btwo\b",
        r"(?i)\bsuites?\b",
        r"(?i)\b(at once|at the same time|simultaneous\w*|concurrent\w*)",
    ), "no sentence says never two suites at once"


def test_no_run_repair_run_loop(orchestrator_text, has_sentence_with):
    assert has_sentence_with(
        orchestrator_text, NEGATION, r"(?i)\brun-repair\b", r"(?i)\bloops?\b"
    ), "no sentence rules out a run-repair-run loop"


def test_a_suite_run_is_a_last_resort(orchestrator_text, has_sentence_with):
    assert has_sentence_with(
        orchestrator_text, r"(?i)\blast resort\b", r"(?i)\b(suites?|runs?)\b"
    ), "no sentence makes a suite run a last resort"


def test_findings_are_fixed_by_reading_and_editing(orchestrator_text, has_sentence_with):
    assert has_sentence_with(
        orchestrator_text,
        r"(?i)\bfindings?\b",
        r"(?i)\bread\w*\b",
        r"(?i)\bedit\w*\b",
    ), "no sentence says findings are fixed by reading and editing"


def test_run_tests_rounds_count_against_its_time_box(orchestrator_text, has_sentence_with):
    assert has_sentence_with(
        orchestrator_text,
        r"(?i)\brun-tests'?s?\b",
        r"(?i)\brounds?\b",
        r"(?i)\bcount\w*\b",
        r"(?i)\btime[- ]?box\b",
    ), "no sentence counts run-tests' rounds against its time box"
