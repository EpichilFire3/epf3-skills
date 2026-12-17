"""Ship runs the visual audit on a visual change, after the suite, as one of its named checks.

Expected values come from spec frontend-visual-suite, Behaviour 9 ("ship runs the visual audit after
the suite and writes the audit's report and screenshots to the ticket's visual folder in the ship
working folder. ship always runs its own audit, whatever the implementer reported."), Failure 7 ("a
diff whose only visual-change file holds a hook and no markup ... the audit and the visual reviewer
run as for any visual change"), the technical constraint "A visual change is decided at ship by the
files the diff touches (component files, markup and stylesheets, per the glossary)", and ticket #206
criteria 1 and 12. Seam: every Markdown file under skills/ship/.
"""

AUDIT = r"\baudit\b"
SUITE = r"\bsuite\b"
AFTER = r"\b(?:after|then|once|follows?|following)\b"


def test_ship_runs_the_visual_audit_after_the_suite(ship_units, sentence_units, unit_matches):
    assert unit_matches(sentence_units(ship_units), AUDIT, SUITE, AFTER), (
        "no sentence of ship's text runs the audit after the suite"
    )


def test_ship_names_the_visual_audit_among_its_checks(ship_units, unit_matches):
    assert unit_matches(ship_units, r"\bvisual audit\b", r"\bchecks?\b"), (
        "ship's text names no visual audit among its checks"
    )


def test_ship_writes_the_audit_report_and_tiles_to_the_visual_folder(ship_units, unit_matches):
    assert unit_matches(
        ship_units,
        r"\bvisual\b",
        r"\bfolder\b",
        r"\breport\b",
        r"\b(?:tiles?|screenshots?)\b",
    ), "ship's text writes no audit report and tiles to a visual folder"


def test_ship_runs_its_own_audit_whatever_the_implementer_reported(
    ship_units, sentence_units, unit_matches
):
    assert unit_matches(
        sentence_units(ship_units),
        AUDIT,
        r"\bimplementer\b",
        r"\b(?:whatever|regardless|always|even if|even when|own)\b",
    ), "no sentence of ship's text runs ship's own audit whatever the implementer reported"


def test_ship_decides_a_visual_change_by_the_files_the_diff_touches(ship_units, unit_matches):
    assert unit_matches(
        ship_units,
        r"\bvisual change\b",
        r"\bdiff\b",
        r"\b(?:components?|markup|stylesheets?)\b",
    ), "ship's text does not decide a visual change by the diff's component, markup or stylesheet files"


def test_ship_treats_a_hook_file_with_no_markup_as_a_visual_change(ship_units, unit_matches):
    assert unit_matches(
        ship_units,
        r"\bhooks?\b",
        r"\b(?:markup|render\w*)\b",
        r"\b(?:visual change|audit)\b",
    ), "ship's text does not run the audit on a visual-change file holding only a hook"
