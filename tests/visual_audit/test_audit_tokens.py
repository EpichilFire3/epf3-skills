"""The token set: learned from the design doc, resolved in the browser, classed by axis.

Expected values come from spec frontend-visual-suite Behaviour 20: given a Tokens table, the set is its
names, each resolved by the browser on the rendered page and classed by the table's axis; given none, a
custom property on the page root that resolves to a colour is a colour token whatever its name (#208), and
the others are classed by name (space, gap or pad as spacing; font-size or text as type; radius as
radius); a Tokens table name the page resolves to no value is a measured finding; an unlocked Tailwind
spacing multiplier is reported as "spacing scale not locked" once, and that report is advisory.

Fixture values: the Tokens table's space names resolve to 4, 8, 12 (calc(var(--space-xs) * 3)), 16 and
32 px, its type names to 16, 20 and 24 px (fixtures/theme.css). fixtures/roots.html declares --space-a 8,
--gap-b 12, --pad-c 20, --font-size-base 16, --text-y 22, --radius-soft 6, --ring-width 13, which is no
colour and carries none of the words, and four colours, --paper among them, a light-dark() value under a
name that says nothing of colour. Runs (conftest.py): states_run, roots_run (no design doc), ghost_run (a
Tokens table naming --space-ghost, which the page never defines), clean_run (`--spacing: 0.25rem` on the
root, Tailwind v4's multiplier).
"""

import re

import pytest

SPACE_AND_TYPE_VALUES = {4.0, 8.0, 12.0, 16.0, 20.0, 24.0, 32.0}


def test_off_scale_padding_expects_the_space_axis_of_the_tokens_table(states_run):
    expected = [states_run.numbers(f.expected) & SPACE_AND_TYPE_VALUES for f in states_run.naming("padding", "home-pad")]

    assert expected != [], states_run.describe()
    assert all(sorted(found) == [4.0, 8.0, 12.0, 16.0, 32.0] for found in expected), states_run.describe()


def test_tokens_table_axis_keeps_a_type_value_off_the_space_scale(states_run):
    assert states_run.naming("padding", "axis-pad") != [], states_run.describe()


def test_audit_resolves_a_calc_token_in_the_browser(states_run):
    assert states_run.naming("padding", "calc-pad") == [], states_run.describe()


@pytest.mark.parametrize(
    ("check", "element"),
    [
        pytest.param("padding", "root-pad-on", id="pad-as-spacing"),
        pytest.param("gap", "root-gap-on", id="gap-as-spacing"),
        pytest.param("font-size", "root-font-on", id="text-as-type"),
        pytest.param("border-radius", "root-radius-on", id="radius-as-radius"),
    ],
)
def test_root_custom_properties_are_classed_by_name(roots_run, check, element):
    assert roots_run.naming(check, element) == [], roots_run.describe()


@pytest.mark.parametrize(
    "element",
    [
        pytest.param("root-type-as-space", id="type-name-used-as-padding"),
        pytest.param("root-unclassed", id="name-with-no-axis-word"),
    ],
)
def test_root_custom_property_outside_the_axis_is_off_scale(roots_run, element):
    assert roots_run.naming("padding", element) != [], roots_run.describe()


def test_root_colour_is_a_token_whatever_its_name(roots_run):
    assert roots_run.naming("background-color", "root-colour-by-value") == [], roots_run.describe()


def test_colour_on_no_root_property_is_off_scale(roots_run):
    assert roots_run.naming("background-color", "root-colour-off") != [], roots_run.describe()


def test_tokens_table_name_with_no_value_is_a_measured_finding(ghost_run):
    assert [f for f in ghost_run.findings() if "--space-ghost" in f.line] != [], ghost_run.describe()


def test_unlocked_spacing_multiplier_is_reported_once(clean_run):
    reported = [line for line in clean_run.report.splitlines() if re.search(r"spacing scale not locked", line, re.IGNORECASE)]

    assert len(reported) == 1, clean_run.describe()
