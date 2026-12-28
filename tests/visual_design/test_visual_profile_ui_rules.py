"""The visual profile holds the later UI rules, and the motion guide names a library for each project.

Expected values come from spec upstream-adoption, Behaviour 24 (the eight bullets the visual profile gains)
and Behaviour 25 ("A motion guide names Motion for React projects and anime.js for the rest."), and ticket
#219, criterion 10. Seams: skills/implement/profiles/frontend-visual.md and motion.md. Each marker is a
tuple of patterns that one unit matches together, built from the spec's own words.
"""

import pytest

BEHAVIOUR_24 = {
    "text-and-terms": [
        (r"\btext\b", r"\bact\b", r"\bwithout\b"),
        (r"\bfact\b", r"\bonce\b"),
        (r"\bterm\b", r"\bconcept\b"),
    ],
    "button-names": [
        (r"\bbuttons?\b", r"\bnames?\b", r"\baction\b"),
        (r"\bseparators?\b",),
        (r"\bsparkles?\b",),
    ],
    "badges-and-tiles": [
        (r"\bbadges?\b", r"\bexceptions?\b"),
        (r"\btiles?\b", r"\bfigures?\b"),
    ],
    "rows-and-modals": [
        (r"\brows?\b", r"\bclick"),
        (r"\bmodals?\b.*\bmodals?\b",),
    ],
    "tab-and-filters-in-the-url": [
        (r"\btabs?\b", r"\bfilters?\b", r"\bURL\b"),
    ],
    "one-skeleton": [
        (r"\bskeletons?\b", r"\blayout\b"),
    ],
    "options-before-a-redesign": [
        (r"\bredesign", r"\b(?:three|3)\b", r"\bstructur"),
    ],
    "empty-state-action": [
        (r"\bempty state\b", r"\baction\b", r"\badd\b"),
    ],
}

LIBRARIES = [
    pytest.param([r"(?-i:\bMotion\b)", r"\bReact\b"], id="motion_for_react"),
    pytest.param([r"\banime\.js\b", r"\b(?:rest|others?|else|elsewhere|without React|not React)\b"], id="anime_js_for_the_rest"),
]


@pytest.mark.parametrize("item", sorted(BEHAVIOUR_24), ids=sorted(BEHAVIOUR_24))
def test_visual_profile_covers_behaviour_24_item(visual_profile_units, unit_matches, item):
    missing = [marker for marker in BEHAVIOUR_24[item] if not unit_matches(visual_profile_units, *marker)]

    assert missing == [], f"the visual profile lacks the Behaviour 24 `{item}` rule parts {missing}"


@pytest.mark.parametrize("library", LIBRARIES)
def test_motion_guide_names_the_library_for_each_project(motion_guide_units, unit_matches, library):
    assert unit_matches(motion_guide_units, *library)


def test_visual_profile_points_at_the_motion_guide(visual_profile_units, unit_matches):
    assert unit_matches(visual_profile_units, r"\bmotion\.md\b|\bmotion guide\b")
