"""devops tries a deployed change once, and ship says what a revert does not undo.

Expected values come from spec upstream-adoption, Behaviour 18 ("After a deploy, `devops` tries the
changed behaviour once and reports the result, or reports `deployed, change not checked`. The result
never triggers a rollback.") and Behaviour 19 ("`ship` states what a revert does not undo, only when
the change touched data or something outside the repo."), and ticket UA-02 criteria 11 and 12.

Seams: skills/devops/SKILL.md and skills/devops/release.md, read together; skills/ship/SKILL.md.
"""

DEVOPS_FILES = ("skills/devops/SKILL.md", "skills/devops/release.md")
SHIP = "skills/ship/SKILL.md"

CHANGED_BEHAVIOUR = r"\bchanged behaviou?r\b|\bbehaviou?r\b[^.;]*\bchang"
NOT_UNDONE = r"(\bnot|\bnever|\bcannot|n't)\b[^.;]*\bundo"


def test_deploy_tries_the_changed_behaviour_once(file_units, matching):
    once = r"\bonce\b|\bone (try|request|call|run)\b|\bsingle\b"

    assert matching(file_units(*DEVOPS_FILES), CHANGED_BEHAVIOUR, once) != [], (
        "devops does not try the changed behaviour once after a deploy"
    )


def test_deploy_with_no_try_reports_change_not_checked(file_units, matching):
    assert matching(file_units(*DEVOPS_FILES), r"deployed, change not checked") != [], (
        "devops has no `deployed, change not checked` report"
    )


def test_result_of_the_try_never_triggers_a_rollback(file_units, matching):
    the_try = CHANGED_BEHAVIOUR + r"|\bchange not checked\b|\b(the|this|that|one) try\b"
    no_rollback = (
        r"(\bnot|\bnever|\bno|\bneither|\bnor|n't)\b[^.;]*\b(rollback|roll(s|ed|ing)? (it )?back)\b"
        r"|\brollback\b[^.;]*(\bnot|\bnever|n't)\b"
    )

    assert matching(file_units(*DEVOPS_FILES), the_try, no_rollback) != [], (
        "nothing says the result of the try never triggers a rollback"
    )


def test_ship_says_what_a_revert_does_not_undo(file_units, matching):
    assert matching(file_units(SHIP), r"\brevert", NOT_UNDONE) != [], (
        "ship's report does not say what a revert does not undo"
    )


def test_revert_text_appears_only_for_data_or_changes_outside_the_repo(file_units, matching):
    only_then = r"\bonly\b|\botherwise\b|\bomit|\bleave (it|the line|this) out\b|\babsent\b|\bany other change\b"
    touched = (r"\bdata\b", r"\boutside the repo")

    assert matching(file_units(SHIP), r"\brevert", *touched, only_then) != [], (
        "ship does not limit the revert text to a change that touched data or something outside the repo"
    )
