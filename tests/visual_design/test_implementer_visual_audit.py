"""The implementer runs the visual audit last in Verify and fixes what it measures before reporting.

Expected values come from spec frontend-visual-suite, Behaviour 8 ("after the stack profile's
commands it runs the visual audit, fixes what the audit measures in its own code, and reruns the
audit at most twice after fixing. Its report cites the last audit report as evidence, lists every
measured finding still open, and the ticket reports done ... Given a declared preview that fails
during this Verify, the implementer marks the audit unverified with the reason and the ticket reports
done ... The audit's output goes to the implementer's own visual folder in the implement working
folder, which joins its ledger and worker sidecar as the paths it may write outside its worktree."),
Failure 1, the implementer clause ("The implementer does not run its audit." with no preview
command), and ticket FVS-02 criteria 4, 5 and 6. Ship's clauses are FVS-03.

Seams: skills/implement/worker.md, step "Verify." and sections "Ledger" and "Report";
agents/implementer.md, sections "Statuses" and "Report".
"""

AUDIT = r"\baudit\b"
OPEN = r"\bopen\b|\bremain\w*|\bstill\b"
VISUAL_FOLDER = r"\.visual\b|\bvisual folder\b"
NO_PREVIEW = (
    r"\b(no|without|lacks?|absent|missing)\b[^.]*\bpreview\b|\bpreview\b[^.]*\b(absent|missing|none)\b"
)


def test_verify_runs_the_visual_audit_after_the_stack_profile_commands(verify_step_units, unit_matches):
    assert unit_matches(verify_step_units, AUDIT, r"\bafter\b|\blast\b", r"\bstack\b|\bcommands?\b"), (
        "the worker's Verify step does not run the visual audit after the stack profile's commands"
    )


def test_verify_runs_the_audit_on_a_visual_change_with_a_preview_command(verify_step_units, unit_matches):
    assert unit_matches(verify_step_units, AUDIT, r"\bvisual\b", r"\bpreview\b"), (
        "the worker's Verify step does not run the audit on a visual change in a repo with a preview command"
    )


def test_verify_fixes_what_the_audit_measures(verify_step_units, unit_matches):
    assert unit_matches(verify_step_units, AUDIT, r"\bfix", r"\bmeasur|\bfindings?\b"), (
        "the worker's Verify step does not fix what the audit measures"
    )


def test_verify_reruns_the_audit_at_most_twice(verify_step_units, unit_matches):
    assert unit_matches(verify_step_units, AUDIT, r"\brerun|\bre-run|\bagain\b", r"\btwice\b|\btwo\b|\b2\b"), (
        "the worker's Verify step does not rerun the audit at most twice"
    )


def test_report_cites_the_last_audit_report_as_evidence(audit_units, unit_matches):
    assert unit_matches(audit_units, r"\baudit report\b", r"\blast\b|\blatest\b|\bfinal\b", r"\bevidence\b|\bcit"), (
        "the implementer's report does not cite the last audit report as evidence"
    )


def test_report_lists_every_measured_finding_still_open(audit_units, unit_matches):
    assert unit_matches(audit_units, r"\bfindings?\b", OPEN, r"\blist|\bevery\b|\beach\b", r"\bmeasur|\baudit\b"), (
        "the implementer's report does not list every measured finding still open"
    )


def test_open_audit_findings_leave_the_ticket_done(audit_units, unit_matches):
    assert unit_matches(audit_units, r"\bdone\b", r"\bfindings?\b", OPEN), (
        "the implementer does not report done with audit findings still open"
    )


def test_open_findings_never_report_the_ticket_blocked(audit_units, unexcused):
    assert audit_units != [], "the worker and implementer documents hold no Verify or Report text"

    assert unexcused(audit_units, r"\bfindings?\b", AUDIT, r"\bblocked\b") == []


def test_failed_preview_marks_the_audit_unverified_with_the_reason(audit_units, unit_matches):
    assert unit_matches(audit_units, r"\bunverified\b", r"\bpreview\b", r"\breason\b"), (
        "a failed preview does not mark the audit unverified with the reason"
    )


def test_failed_preview_still_reports_the_ticket_done(audit_units, unit_matches):
    assert unit_matches(audit_units, r"\bunverified\b", r"\bdone\b"), (
        "a failed preview does not leave the ticket reporting done"
    )


def test_no_preview_command_runs_no_audit(verify_step_units, unit_matches):
    assert unit_matches(verify_step_units, NO_PREVIEW, AUDIT), (
        "the worker's Verify step does not leave the audit out in a repo with no preview command"
    )


def test_audit_output_goes_to_the_visual_folder(verify_step_units, worker_ledger_units, unit_matches):
    assert unit_matches(verify_step_units + worker_ledger_units, VISUAL_FOLDER, r"\baudit\b|\boutput\b"), (
        "the worker does not send the audit's output to its visual folder"
    )


def test_ledger_section_names_the_visual_folder_beside_the_sidecar(worker_ledger_units, unit_matches):
    # The section may list each path as its own item, so the whole section is one text here.
    assert unit_matches([" ".join(worker_ledger_units)], VISUAL_FOLDER, r"\bsidecar\b|\.workers\b"), (
        "the worker's Ledger section does not name the visual folder beside the worker sidecar"
    )
