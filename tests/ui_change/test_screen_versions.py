"""Several working versions of one screen, one of which stays.

Expected values come from spec upstream-adoption, Behaviour 50 ("On request, Claude builds 2 to 5 working
versions of one screen in the running app, and number keys switch between them. When the user picks one,
the others and the switcher are deleted before any commit."), and ticket #219, criterion 12. Seam:
skills/ui-change/SKILL.md, section "Several versions", and variants.md.
"""


def test_two_to_five_versions_are_built(versions_units, unit_matches):
    assert unit_matches(versions_units, r"\b(?:2|two)\s*(?:to|-)\s*(?:5|five)\b")


def test_versions_work_in_the_running_app(versions_units, unit_matches):
    assert unit_matches(versions_units, r"\brunning app\b")


def test_number_keys_switch_between_versions(versions_units, unit_matches):
    assert unit_matches(versions_units, r"\bnumber keys?\b", r"\bswitch")


DELETION_BEFORE_COMMIT = "|".join(
    (
        # before any commit
        r"\bbefore\b(?:(?!delet|remov)[^.;])*\bcommit",
        # delete ... (only) then ... commit
        r"\b(?:delet|remov).*\b(?:then|only after that|after that,)(?:(?!delet|remov)[^.;])*\bcommit",
        # once / after they are deleted ... commit
        r"\b(?:after|once)\b(?:(?!commit)[^.;,])*(?:delet|remov|\bgone\b)[^.;]*\bcommit",
        # commit only after / once they are deleted
        r"\bcommit(?:(?!\bbefore\b)[^.;])*(?:\bonly (?:after|once|when)\b|\bafter (?=delet|remov))"
        r"(?:(?!commit)[^.;,])*(?:delet|remov|\bgone\b)",
        # nothing is committed until they are deleted
        r"\b(?:nothing|not|never|no)\b[^.;]*\bcommit[^.;]*\buntil\b[^.;]*(?:delet|remov|\bgone\b)",
    )
)


def test_other_versions_and_switcher_are_gone_before_any_commit(versions_units, unit_matches):
    assert unit_matches(
        versions_units, r"\b(?:delet|remov)", r"\bswitcher\b", DELETION_BEFORE_COMMIT
    )
