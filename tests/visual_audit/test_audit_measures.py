"""What the audit measures on a rendered screen.

Expected values come from spec frontend-visual-suite Behaviour 21: an off-scale value is any padding,
margin, gap, font size, text colour, background colour, border colour or border radius not in the token
set for its axis, allowing zero, auto, inherited values, with a 0.5 px tolerance; horizontal overflow;
overlapping boxes (two text-bearing or interactive elements in normal flow whose boxes intersect, or text
clipped by another element; fixed, sticky and absolutely positioned elements and elements that start
their own stacking context are not checked); text contrast below WCAG 2.2 AA, 4.5:1 or 3:1 for large
text; pointer targets smaller than 24 by 24 CSS px, with WCAG 2.5.8's spacing exception; accessibility
violations. Check names are the script docstring's: padding, margin, gap, font-size, text-color,
background-color, border-color, border-radius, overflow, overlap, contrast, target-size, a11y.

The space axis of the fixture theme is 4, 8, 12 (through calc), 16 and 32 px; the type axis 16, 20 and
24 px. #8a8a8a on white is about 3.45:1. Runs (conftest.py): states_run, whose index screen is
fixtures/home.html; clean_run, a clean page with an unlocked `--spacing`, a stress overflow and nothing
measured.
"""

import pytest

OFF_SCALE = [
    pytest.param("padding", "home-pad", id="padding"),
    pytest.param("margin", "off-margin", id="margin"),
    pytest.param("gap", "off-gap", id="gap"),
    pytest.param("font-size", "off-font", id="font-size"),
    pytest.param("text-color", "off-text", id="text-color"),
    pytest.param("background-color", "off-bg", id="background-color"),
    pytest.param("border-color", "off-border", id="border-color"),
    pytest.param("border-radius", "off-radius", id="border-radius"),
    pytest.param("padding", "tol-out", id="padding-past-tolerance"),
]

ON_SCALE = [
    pytest.param("padding", "on-scale", id="space-token"),
    pytest.param("padding", "tol-in", id="half-pixel-tolerance"),
    pytest.param("margin", "centred", id="auto-margin"),
]


@pytest.mark.parametrize(("check", "element"), OFF_SCALE)
def test_audit_reports_an_off_scale_value(states_run, check, element):
    assert states_run.naming(check, element) != [], states_run.describe()


@pytest.mark.parametrize(("check", "element"), ON_SCALE)
def test_audit_allows_a_value_on_the_scale(states_run, check, element):
    assert states_run.naming(check, element) == [], states_run.describe()


def test_audit_reports_horizontal_overflow(states_run):
    assert [f for f in states_run.findings() if f.check == "overflow"] != [], states_run.describe()


def test_audit_reports_overlapping_text_in_normal_flow(states_run):
    assert states_run.naming("overlap", "overlap-a", "overlap-b") != [], states_run.describe()


def test_audit_reports_text_clipped_by_another_element(states_run):
    assert states_run.naming("overlap", "clip-box", "clip-text") != [], states_run.describe()


@pytest.mark.parametrize(
    "pair",
    [
        pytest.param(("abs-badge", "under-abs"), id="absolutely-positioned"),
        pytest.param(("ctx-layer", "under-ctx"), id="own-stacking-context"),
    ],
)
def test_audit_skips_overlap_for_positioned_and_stacking_context_elements(states_run, pair):
    assert states_run.naming("overlap", *pair) == [], states_run.describe()


def test_audit_reports_text_contrast_below_four_and_a_half_to_one(states_run):
    assert states_run.naming("contrast", "low-contrast") != [], states_run.describe()


def test_audit_accepts_large_text_above_three_to_one(states_run):
    assert states_run.naming("contrast", "large-contrast") == [], states_run.describe()


def test_contrast_finding_expects_four_and_a_half_to_one(states_run):
    limits = [states_run.numbers(f.expected) for f in states_run.naming("contrast", "low-contrast")]

    assert limits != [], states_run.describe()
    assert all(4.5 in found for found in limits), states_run.describe()


@pytest.mark.parametrize(
    "pair",
    [pytest.param(("tiny-a", "tiny-b"), id="16px"), pytest.param(("near-a", "near-b"), id="23px")],
)
def test_audit_reports_adjacent_targets_smaller_than_24_px(states_run, pair):
    assert states_run.naming("target-size", *pair) != [], states_run.describe()


@pytest.mark.parametrize(
    "targets",
    [pytest.param(("big-a", "big-b"), id="24px-adjacent"), pytest.param(("lone-tiny",), id="16px-spaced-apart")],
)
def test_audit_accepts_targets_at_24_px_or_spaced_apart(states_run, targets):
    assert states_run.naming("target-size", *targets) == [], states_run.describe()


def test_target_size_finding_expects_24_px(states_run):
    limits = [states_run.numbers(f.expected) for f in states_run.naming("target-size", "tiny-a", "tiny-b")]

    assert limits != [], states_run.describe()
    assert all(24.0 in found for found in limits), states_run.describe()


def test_audit_reports_an_accessibility_violation(states_run):
    assert states_run.naming("a11y", "no-alt") != [], states_run.describe()


def test_clean_page_with_advisories_measures_nothing(clean_run):
    assert clean_run.returncode == 0, clean_run.describe()
