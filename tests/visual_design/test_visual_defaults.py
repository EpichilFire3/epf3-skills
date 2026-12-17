"""The default token values sit apart from the visual profile and are read only without a token set.

Expected values come from the spec frontend-visual-suite technical constraint on the default token
values ("held apart from the visual profile and read only when the repo has no token set: spacing 4,
8, 12, 16, 24, 32, 48, 64, 96 px; type 12, 14, 16, 18, 20, 24, 30, 36, 48, 60 px with body 16; OKLCH
colour with a neutral ramp of 9 to 11 steps tinted toward the brand hue, one brand ramp and three
status ramps, named by role (text, text-muted, surface, surface-raised, border, accent, danger), no
pure black; dark mode as a second set of values under the same names; contrast at WCAG 2.2 AA (4.5:1
text, 3:1 large text, control borders, focus rings and icons); motion of 100 ms for small feedback,
200 to 300 ms for larger changes, 400 ms at most, off under reduced motion; targets of at least 24 by
24 CSS px; one font family and one accent, chosen once"), Behaviour 3 (the visual defaults' restrained
default: "a system font stack, a neutral ramp, one accent") and ticket FVS-02 criterion 3.

Seams: skills/implement/profiles/frontend-visual-defaults.md; skills/implement/profiles/frontend-visual.md;
skills/implement/worker.md, step "Load the profiles.". Ruling 3 in the ledger: each scale value is
checked present, not the list's written form. Ruling 6: "does not carry" is checked by three
distinctive runs of default values.
"""

import re

import pytest

# A number not part of a longer number or a decimal; a full stop ending a sentence is allowed after it.
NUMBER = r"(?<![\d.]){}(?!\d|\.\d)"

SCALES = {
    "spacing": ["4", "8", "12", "16", "24", "32", "48", "64", "96"],
    "type": ["12", "14", "16", "18", "20", "24", "30", "36", "48", "60"],
}

# Each marker is a tuple of patterns that one unit of the defaults file matches together.
DEFAULT_VALUES = {
    "body-16": [(r"\bbody\b", NUMBER.format("16"))],
    "oklch": [(r"\boklch\b",)],
    "neutral-ramp-9-to-11-steps": [(r"\bneutral\b", r"\b9\s*(to|-)\s*11\b")],
    "brand-and-three-status-ramps": [(r"\bbrand\b", r"\bramps?\b"), (r"\bstatus\b", r"\b(three|3)\b")],
    "colour-roles": [
        (r"\btext\b",),
        (r"\btext-muted\b",),
        (r"\bsurface\b",),
        (r"\bsurface-raised\b",),
        (r"\bborder\b",),
        (r"\baccent\b",),
        (r"\bdanger\b",),
    ],
    "no-pure-black": [(r"\bpure black\b|#000\b", r"\b(no|not|never|avoid\w*)\b")],
    "dark-mode-same-names": [(r"\bdark\b", r"\bsame\b[^.]*\bnames?\b|\bsecond set\b")],
    "contrast-wcag-2-2-aa": [(r"\bWCAG 2\.2\b", r"\bAA\b"), (r"\b4\.5:1\b",), (r"\b3:1\b",)],
    "motion": [
        (r"\b100\s*ms\b",),
        (r"\b200\s*(to|-)\s*300\s*ms\b",),
        (r"\b400\s*ms\b",),
        (r"\breduced[- ]motion\b",),
    ],
    "targets-24-by-24": [(r"\b24\s*(by|x)\s*24\b",)],
    "one-font-family-and-one-accent": [
        (r"\b(one|single)\b[^.]*\bfont family\b|\bfont family\b[^.]*\b(one|single)\b",),
        (r"\b(one|single)\b[^.]*\baccent\b",),
    ],
    "system-font-stack": [(r"\bsystem(-ui)?\b[^.]*\bfont|\bsystem-ui\b",)],
}

# Runs of default values the visual profile does not carry.
NOT_IN_PROFILE = {
    "spacing-scale": r"\b48\D{1,8}64\D{1,8}96\b",
    "type-scale": r"\b14\D{1,8}16\D{1,8}18\b",
    "motion-ceiling": r"\b400\s*ms\b",
}

DEFAULTS_FILE = r"frontend-visual-defaults|\bvisual defaults\b"
NO_TOKEN_SET = r"\bno token set\b|\bwithout a token set\b|\bno tokens\b|\bhas no tokens?\b|\blacks a token set\b"


@pytest.mark.parametrize("scale", sorted(SCALES), ids=sorted(SCALES))
def test_visual_defaults_hold_the_scale(defaults_text, scale):
    missing = [value for value in SCALES[scale] if not re.search(NUMBER.format(value), defaults_text)]

    assert missing == [], f"the visual defaults lack the {scale} values {missing}"


@pytest.mark.parametrize("value", sorted(DEFAULT_VALUES), ids=sorted(DEFAULT_VALUES))
def test_visual_defaults_hold_the_default_value(defaults_units, unit_matches, value):
    missing = [marker for marker in DEFAULT_VALUES[value] if not unit_matches(defaults_units, *marker)]

    assert missing == [], f"the visual defaults lack `{value}`: {missing}"


@pytest.mark.parametrize("run", sorted(NOT_IN_PROFILE), ids=sorted(NOT_IN_PROFILE))
def test_visual_profile_does_not_carry_the_default_values(visual_profile_units, matching, run):
    assert visual_profile_units != [], "the visual profile is empty"

    assert matching(visual_profile_units, NOT_IN_PROFILE[run]) == []


def test_visual_defaults_are_read_only_without_a_token_set(visual_profile_units, load_step_sentences, unit_matches):
    assert unit_matches(visual_profile_units + load_step_sentences, DEFAULTS_FILE, NO_TOKEN_SET), (
        "neither the visual profile nor the load step reads the visual defaults only when the repo has no token set"
    )
