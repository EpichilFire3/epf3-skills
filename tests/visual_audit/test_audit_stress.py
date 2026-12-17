"""The stress pass: worst-case text, right to left when the design doc names right-to-left users.

Expected values come from spec frontend-visual-suite Behaviour 23 (each screen is rendered again with
visible text replaced by long, unbreakable and non-Latin strings, and right to left when the design doc
names right-to-left users; overflow, overlap and clipping are measured; those findings never block) and
Behaviour 22 (the stress findings are listed in their own section).

fixtures/clean.html and tall.html hold a 160 px card with short text, which long unbreakable text
overflows, and two stacked 48 px buttons, #rtl-anchor and #rtl-trap: under dir=rtl the theme pulls
#rtl-trap 40 px up over #rtl-anchor, and under dir=ltr they never meet. Runs (conftest.py): clean_run
(its design doc names no right-to-left users), ghost_run (its design doc does).
"""


def test_stress_pass_lists_findings_for_worst_case_text(clean_run):
    assert clean_run.stress() != [], clean_run.describe()


def test_stress_pass_sets_right_to_left_when_the_doc_names_rtl_users(ghost_run):
    assert ghost_run.stress_naming("rtl-trap", "rtl-anchor") != [], ghost_run.describe()


def test_stress_pass_keeps_left_to_right_when_the_doc_names_no_rtl_users(clean_run):
    assert clean_run.stress_naming("rtl-trap", "rtl-anchor") == [], clean_run.describe()
