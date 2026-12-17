"""The visual profile states its rules, each with the mistake it prevents and an audit mark.

Expected values come from spec frontend-visual-suite, Behaviour 7: the profile "states rules, each
with the mistake it prevents and whether the visual audit measures it, about 35 at most", its content
is the thirteen-bullet list Behaviour 7 gives, and "The frontend profile's token rule points at the
visual profile, and no other frontend profile rule changes"; ticket FVS-02 criterion 2.

Seams: skills/implement/profiles/frontend-visual.md, whose rules are the left-margin list items under
its "##" sections (bundle); skills/implement/profiles/frontend.md, section "Components and the design
system". Ruling 1 in the ledger: a mistake is found by `prevents` or `mistake`, an audit mark by
`audit` or `measur`. Ruling 2: "about 35 at most" is at most 35. Ruling 4: "no other frontend rule
changes" is checked through the proxy that no other frontend rule names the visual profile.
"""

import pytest

# One case per Behaviour 7 bullet. Each marker is a tuple of patterns that one unit of the profile
# matches together; every marker of a case is found. Values are the spec's literals.
BEHAVIOUR_7 = {
    "start-from-the-token-set": [
        (r"\btoken set\b", r"\bbefore\b|\bfirst\b"),
        (r"\bno token set\b|\bwithout a token set\b", r"\bfoundation\b"),
    ],
    "spacing": [
        (r"\bspac", r"\bscale\b"),
        (r"\bgroups?\b", r"\binside\b|\bwithin\b", r"\bbetween\b"),
        (r"\bheadings?\b", r"\babove\b", r"\bbelow\b"),
        (r"\bmargins?\b", r"\bparent\b"),
    ],
    "hierarchy": [
        (r"\bspatial thesis\b",),
        (r"\bdominant\b",),
        (r"\bprimary action\b",),
        (r"\bsecondary\b",),
        (r"\bweight\b", r"\bcolou?r\b", r"\bsize\b"),
        (r"\b(three|3)\b", r"\bsizes\b"),
    ],
    "type": [
        (r"\b1\.2\b",),
        (r"\b1\.25\b",),
        (r"\b1\.333\b",),
        (r"\bline[- ]height\b", r"\b1\.5\b"),
        (r"\b30\s*px\b", r"\b1\.1\b", r"\b1\.25\b"),
        (r"\b60\s*(to|-)\s*75\b", r"\bcharacters\b|\bch\b"),
        (r"\bfix\w*", r"\bheights?\b", r"\btext[- ]?box"),
    ],
    "state-matrix": [
        (r"\bloading\b", r"\bempty\b", r"\berror\b", r"\bpopulated\b"),
        (r"\bhover\b", r"\bfocus-visible\b", r"\bactive\b", r"\bdisabled\b"),
        (r"\bempty state\b", r"\bmessage\b", r"\baction\b"),
        (r"\bloading\b", r"\bempty\b", r"\bnever\b|\bnot\b|\bnor\b"),
    ],
    "surface-purpose": [
        (r"\boperate\b", r"\bpersuade\b", r"\bread\b"),
        (r"\bfrontend-design\b", r"\bpersuade\b"),
    ],
    "operator-density": [
        (r"\bcomfortable\b", r"\bcompact\b"),
        (r"\bsticky\b",),
        (r"\bfilter",),
        (r"\bside panel\b", r"\bmodal\b"),
        (r"\btabular\b", r"\bright\b"),
    ],
    "surface-details": [
        (r"\bradius\b", r"\bpadding\b"),
        (r"\bshadows?\b", r"\belevation\b"),
        (r"\bborders?\b", r"\bstructure\b"),
    ],
    "refuse-list": [
        (r"\bgradient",),
        (r"\bpurple\b|\bindigo\b",),
        (r"\bcards?\b",),
        (r"\beyebrow\b",),
        (r"\bemoji\b",),
        (r"\bbadges?\b",),
        (r"\bmarketing\b",),
        (r"\btoken set\b|\breference\b", r"\binstead\b"),
    ],
    "logical-properties": [
        (r"\blogical properties\b|\binline[- ]start\b",),
    ],
    "screens-table-row": [
        (r"\bScreens\b", r"\btable\b|\brow\b"),
    ],
    "audit-exception": [
        (r"\bexceptions?\b", r"\bselector\b", r"\bcheck\b", r"\breason\b"),
    ],
    "audit-before-the-report": [
        (r"\baudit\b", r"\breport\b", r"\bbefore\b"),
    ],
}

MISTAKE = r"\bprevents?\b|\bmistakes?\b"
AUDIT_MARK = r"\baudit\w*\b|\bmeasur\w*"
VISUAL_PROFILE = r"frontend-visual\b|\bvisual profile\b"


@pytest.mark.parametrize("item", sorted(BEHAVIOUR_7), ids=sorted(BEHAVIOUR_7))
def test_visual_profile_covers_behaviour_7_item(visual_profile_units, unit_matches, item):
    missing = [marker for marker in BEHAVIOUR_7[item] if not unit_matches(visual_profile_units, *marker)]

    assert missing == [], f"the visual profile lacks the Behaviour 7 `{item}` rule parts {missing}"


def test_every_visual_profile_rule_states_the_mistake_it_prevents(visual_profile_rules, matching):
    assert visual_profile_rules != [], "the visual profile has no rules under its `##` sections"

    assert [rule for rule in visual_profile_rules if not matching([rule], MISTAKE)] == []


def test_every_visual_profile_rule_marks_whether_the_audit_measures_it(visual_profile_rules, matching):
    assert visual_profile_rules != [], "the visual profile has no rules under its `##` sections"

    assert [rule for rule in visual_profile_rules if not matching([rule], AUDIT_MARK)] == []


def test_visual_profile_holds_at_most_35_rules(visual_profile_rules):
    assert visual_profile_rules != [], "the visual profile has no rules under its `##` sections"

    assert len(visual_profile_rules) <= 35, f"the visual profile holds {len(visual_profile_rules)} rules"


def test_frontend_token_rule_points_at_the_visual_profile(frontend_token_units, matching):
    assert matching(frontend_token_units, r"\btokens?\b", VISUAL_PROFILE) != [], (
        "the frontend profile's token rule does not point at the visual profile"
    )


def test_no_other_frontend_rule_names_the_visual_profile(frontend_rules_outside_token_section, matching):
    assert frontend_rules_outside_token_section != [], "the frontend profile has no rules outside its token section"

    assert matching(frontend_rules_outside_token_section, VISUAL_PROFILE) == []
