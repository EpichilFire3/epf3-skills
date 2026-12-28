"""The implementer runs the ticket's Demo and corrects the documentation its change makes wrong.

Expected values come from spec upstream-adoption, Behaviour 10 ("runs the ticket's Demo once before
handing over and puts the output in its report. For a UI it uses the repo's Preview command."),
Behaviour 11 ("corrects documentation its change makes wrong, and the size check does not count those
lines") and Failure 56 ("When a Demo cannot run in the ticket's worktree, the implementer's report
says so and gives the reason, and the handover goes ahead."), and ticket UA-02 criteria 3 and 4.

Seams: agents/implementer.md and skills/implement/worker.md, read together; skills/ship/checks.md,
section "Size".
"""

IMPLEMENTER = "agents/implementer.md"
WORKER = "skills/implement/worker.md"

DEMO = r"\bdemo\b"
CANNOT_RUN = r"\b(cannot|can not|could not|did not|does not|not)\b[^.;]*\brun|n't\b[^.;]*\brun|\bnot run\b"
GOES_AHEAD = (
    r"\bgo(es)? ahead\b|\bhand(s|ed|ing)?[- ]?over\b|\bstill\b|\bcontinue|\bproceed|\banyway\b"
    r"|(\bnot|\bnever|n't)\s+(a\s+)?(block|stop|hold)"
)
DOCUMENTATION = r"\bdoc(s|uments?|umentation)?\b"
NOT_COUNTED = (
    r"(\bnot\b|\bnever\b|n't\b|\bwithout\b)[^.;]*\bcount|\buncounted\b|\bexclud|\bexempt|\bignor"
    r"|\b(leaves?|left|leaving) out\b|\bsubtract|\bexcept\b"
)


def test_implementer_runs_the_demo_once(file_units, matching):
    assert matching(file_units(IMPLEMENTER, WORKER), DEMO, r"\bonce\b|\bone run\b") != [], (
        "the implementer is not told to run the ticket's Demo once"
    )


def test_demo_output_goes_in_the_report(file_units, matching):
    assert matching(file_units(IMPLEMENTER, WORKER), DEMO, r"\boutput\b|\bprint(s|ed)\b") != [], (
        "the implementer is not told to report the Demo's output"
    )


def test_report_section_has_a_place_for_the_demo(section_units, matching):
    reports = section_units(IMPLEMENTER, "Report") + section_units(WORKER, "Report")

    assert matching(reports, DEMO) != [], "neither Report section of the implementer names the Demo"


def test_ui_demo_uses_the_preview_command(file_units, matching):
    assert matching(file_units(IMPLEMENTER, WORKER), DEMO, r"\bpreview\b[`* ]*\bcommand\b") != [], (
        "the Demo of a UI is not run through the Preview command"
    )


def test_demo_that_cannot_run_is_reported_with_its_reason(file_units, matching):
    assert matching(file_units(IMPLEMENTER, WORKER), DEMO, CANNOT_RUN, r"\breasons?\b|\bwhy\b") != [], (
        "a Demo that cannot run is not reported with its reason"
    )


def test_demo_that_cannot_run_does_not_stop_the_handover(file_units, matching):
    assert matching(file_units(IMPLEMENTER, WORKER), DEMO, CANNOT_RUN, GOES_AHEAD) != [], (
        "nothing says the handover goes ahead when the Demo cannot run"
    )


def test_implementer_corrects_documentation_its_change_makes_wrong(file_units, matching):
    made_wrong = r"\bwrong\b|\bstale\b|\boutdated\b|\bout of date\b|\bfalse\b|\bcontradict|\bno longer (true|correct|right)\b"
    corrected = r"\bcorrect(s|ed|ing)?\b|\bfix(es|ed)?\b|\bupdat"

    assert matching(file_units(IMPLEMENTER, WORKER), DOCUMENTATION, made_wrong, corrected) != [], (
        "the implementer is not told to correct documentation its change makes wrong"
    )


def test_size_check_does_not_count_documentation_lines(section_units, matching):
    assert matching(section_units("skills/ship/checks.md", "Size"), DOCUMENTATION, NOT_COUNTED) != [], (
        "the size check does not leave out documentation lines"
    )
