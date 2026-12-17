"""A spec for work that adds or changes UI has a `## Visual design` section.

Expected values come from spec frontend-visual-suite, Behaviour 4 ("Given a ledger whose design adds
or changes UI, when the spec is written, then it carries a `## Visual design` section naming the
surface purpose, the density, the personas that apply, the direction anchor, and the token set
described by role, never by file; and every screen's states appear as Behaviour or Failure items.
Given a design with no UI, the section is absent."), the technical constraint "The spec's `## Visual
design` section names tokens by role, never by file", and ticket FVS-02 criterion 10.

Seam: skills/to-spec/SKILL.md, sections "Process" and "The spec" (the template). Ruling 8 in the
ledger: the heading's position in the template is not asserted.
"""

import re

import pytest

SECTION_NAMES = {
    "surface-purpose": (r"\bpurpose\b",),
    "density": (r"\bdensity\b",),
    "personas": (r"\bpersonas?\b",),
    "direction-anchor": (r"\banchor\b|\bdirection\b",),
    "tokens-by-role": (r"\btokens?\b|\btoken set\b", r"\broles?\b"),
}


def test_spec_template_has_a_visual_design_section(to_spec_lines):
    headings = [line for line in to_spec_lines if re.match(r"^\s*##\s+Visual design\s*$", line, re.IGNORECASE)]

    assert headings != [], "to-spec's spec template carries no `## Visual design` heading"


@pytest.mark.parametrize("name", sorted(SECTION_NAMES), ids=sorted(SECTION_NAMES))
def test_visual_design_section_names(spec_visual_design_units, unit_matches, name):
    assert unit_matches(spec_visual_design_units, *SECTION_NAMES[name]), (
        f"to-spec's Visual design section does not name `{name}`"
    )


def test_visual_design_section_names_tokens_never_by_file(spec_visual_design_units, sentences_in, unit_matches, negation):
    sentences = sentences_in(spec_visual_design_units)

    assert unit_matches(sentences, r"\bfiles?\b|\bpaths?\b", negation), (
        "to-spec's Visual design section does not rule out naming tokens by file"
    )


def test_screen_states_are_behaviour_or_failure_items(to_spec_units, sentences_in, unit_matches):
    sentences = sentences_in(to_spec_units)

    assert unit_matches(sentences, r"\bstates\b", r"\bscreens?\b", r"\bBehaviour\b", r"\bFailure\b"), (
        "to-spec does not write every screen's states as Behaviour or Failure items"
    )


def test_visual_design_section_is_absent_without_ui(spec_visual_design_units, unit_matches, negation):
    # The absence rule sits in the template block under the heading or in a Process unit that names the
    # section; one unit says UI and a negation word together (not split into sentences, since the
    # template's one block separates the two clauses with a semicolon).
    assert unit_matches(spec_visual_design_units, r"\bUI\b", negation), (
        "to-spec does not leave the Visual design section out of a design with no UI"
    )
