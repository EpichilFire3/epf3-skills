"""Ship routes measured audit findings to static fix waves, and never holds for stress findings.

Expected values come from spec frontend-visual-suite, Behaviour 11 ("the finding goes to the
implementer in a static fix wave with no re-review; the re-check runs the audit again; and a
measured finding still open after five fix waves holds the ticket."), Failure 8 ("Given stress
findings and no measured findings, when ship decides the merge gate, then the stress findings appear
in the report and nothing is held for them."), and ticket #206 criteria 3 and 13. Seam: every
Markdown file under skills/ship/.
"""

MEASURED = r"\bmeasured\b"
NEGATION = r"\b(?:no|not|never|without|nor)\b"
HELD = r"\b(?:held|holds?|holding)\b"
STRESS = r"\bstress\b"


def test_ship_sends_a_measured_finding_to_the_implementer_in_a_static_fix_wave(
    ship_units, unit_matches
):
    assert unit_matches(ship_units, MEASURED, r"\bimplementer\b", r"\bstatic\b", r"\bfix waves?\b"), (
        "ship's text does not send a measured finding to the implementer in a static fix wave"
    )


def test_ship_gives_a_measured_finding_no_re_review(ship_units, sentence_units, unit_matches):
    assert unit_matches(sentence_units(ship_units), MEASURED, r"\bre-?reviews?\b", NEGATION), (
        "no sentence of ship's text gives a measured finding no re-review"
    )


def test_ship_reruns_the_audit_on_the_re_check(ship_units, unit_matches):
    assert unit_matches(
        ship_units,
        r"\bre-?checks?\b",
        r"\baudit\b",
        r"\b(?:again|re-?runs?|each|every)\b",
    ), "ship's text does not run the audit again on the re-check"


def test_ship_holds_a_measured_finding_open_after_five_fix_waves(ship_units, unit_matches):
    assert unit_matches(
        ship_units,
        MEASURED,
        r"\b(?:five|5)\b[^.;]{0,20}?\bfix waves?\b|\bfix waves?\b[^.;]{0,20}?\b(?:five|5)\b",
        HELD,
    ), "ship's text does not hold a measured finding still open after five fix waves"


def test_ship_reports_stress_findings(ship_units, unit_matches):
    assert unit_matches(ship_units, STRESS, r"\breports?\b"), (
        "ship's text does not put stress findings in the report"
    )


def test_ship_holds_nothing_for_stress_findings(ship_units, sentence_units, unit_matches):
    assert unit_matches(
        sentence_units(ship_units),
        STRESS,
        r"\b(?:never|not|no|nothing)\b[^.;]*\b(?:held|holds?|block\w*)\b"
        r"|\b(?:held|holds?|block\w*)\b[^.;]*\b(?:never|not|no|nothing)\b",
    ), "no sentence of ship's text holds nothing for stress findings"
