"""The visual reviewer's definition: its pin, its tools, what it reads and what it returns.

Expected values come from spec frontend-visual-suite, Behaviour 13 ("it reads up to 24 images in
this order: the default state's first viewport of every screen at each width, then the tiles the
report flags, then the first viewport of every other state; past 24 it reads no more, and the
blurred copies do not count toward the cap. It checks them against the design doc and the visual
profile; and returns a `VISUAL REVIEW #<n>` block. Each finding names the screen, width, state and
tile, gives a severity hint (High, Medium or Nitpick), and states the problem in one line, not a
fix ... With nothing to report it returns `approved`."), Behaviour 14 ("Given a diff that adds a
route and no Screens table row for it, when the visual reviewer reads the diff package, then it
reports the missing row as a finding."), the technical constraint "The visual reviewer is a
pipeline role pinned to opus, with read-only file tools whose read shows images; it never renders,
runs code or fixes.", and ticket #206 criteria 5 and 7.

Seam: agents/visual-reviewer.md (bundle). Ruling 1 in the ledger: the role is named
`visual-reviewer`. The read-only file tools are Read, Grep and Glob; Read is the one whose read
shows images.
"""

import re

import pytest

READ_ONLY_FILE_TOOLS = {"Read", "Grep", "Glob"}
OTHER_FAMILIES = ["sonnet", "haiku", "fable"]
NEGATION = r"\b(?:no|not|never|nor|don't|doesn't|excluded?|outside)\b"

# Plain negations of counting: "do not count", "without counting", "don't count", "excluded".
BLUR_NEGATION = (
    r"\b(?:no|not|never|nor|without|neither|excluded?|outside)\b|\b\w+n['\u2019]t\b"
)


def with_headings(found):
    """Each unit with the nearest heading above it in front, so a section's title counts as naming."""
    heading = ""
    out = []
    for unit in found:
        if unit.startswith("#"):
            heading = unit
            out.append(unit)
        else:
            out.append(f"{heading} {unit}")
    return out


# The order Behaviour 13 gives: default state's first viewports, then flagged tiles, then the first
# viewport of every other state.
READING_ORDER = (
    r"(?:\bdefault\b.{0,160}?\bfirst viewports?\b|\bfirst viewports?\b.{0,160}?\bdefault\b)"
    r".{0,800}?\bflag\w*"
    r".{0,800}?\bother\b[^.;]{0,40}?\bstates?\b"
)


def test_visual_reviewer_definition_is_named_visual_reviewer(visual_reviewer_frontmatter):
    assert visual_reviewer_frontmatter.get("name") == "visual-reviewer"


def test_visual_reviewer_definition_is_pinned_to_opus(visual_reviewer_frontmatter):
    model = str(visual_reviewer_frontmatter.get("model") or "")

    assert "opus" in model.lower(), f"model is {model!r}, not an opus pin"


@pytest.mark.parametrize("other", OTHER_FAMILIES, ids=OTHER_FAMILIES)
def test_visual_reviewer_definition_names_no_other_family(visual_reviewer_frontmatter, other):
    model = str(visual_reviewer_frontmatter.get("model") or "")

    assert other not in model.lower(), f"model is {model!r}, which names {other}"


def test_visual_reviewer_definition_grants_read(visual_reviewer_frontmatter):
    assert "Read" in visual_reviewer_frontmatter["tools"]


def test_visual_reviewer_definition_grants_only_read_only_file_tools(visual_reviewer_frontmatter):
    granted = set(visual_reviewer_frontmatter["tools"])

    assert granted - READ_ONLY_FILE_TOOLS == set(), f"tools beyond Read, Grep and Glob: {sorted(granted)}"


def test_visual_reviewer_reads_at_most_24_images(visual_reviewer_units, unit_matches):
    assert unit_matches(visual_reviewer_units, r"\b24\b", r"\b(?:images?|tiles?|screenshots?)\b"), (
        "agents/visual-reviewer.md sets no cap of 24 images"
    )


def test_visual_reviewer_reads_images_in_the_spec_order(visual_reviewer_text):
    assert re.search(READING_ORDER, visual_reviewer_text, re.IGNORECASE), (
        "agents/visual-reviewer.md does not read the default state's first viewports, then the "
        "flagged tiles, then the first viewport of every other state"
    )


def test_visual_reviewer_does_not_count_blurred_copies(
    visual_reviewer_units, sentence_units, unit_matches
):
    assert unit_matches(
        sentence_units(visual_reviewer_units),
        r"\bblur\w*",
        r"\b(?:count\w*|cap|toward|towards|24)\b",
        BLUR_NEGATION,
    ), "agents/visual-reviewer.md does not leave the blurred copies out of the cap"


def test_visual_reviewer_judges_against_the_design_doc_and_the_visual_profile(
    visual_reviewer_frontmatter, visual_reviewer_units, unit_matches
):
    description = str(visual_reviewer_frontmatter.get("description") or "")
    inputs = " ".join(
        unit
        for unit in with_headings(visual_reviewer_units)
        if re.match(r"#+\s*inputs\b", unit, re.IGNORECASE)
    )
    judging = r"\b(?:check\w*|judg\w*|against|compar\w*|review\w*)\b"
    sources = [r"\bdesign doc\b", r"\bvisual profile\b"]

    def source_is_judged(source):
        return unit_matches(visual_reviewer_units + [description], source, judging)

    both_in_one_place = unit_matches(
        visual_reviewer_units + [description, inputs], *sources
    ) and unit_matches(visual_reviewer_units + [description], judging)

    assert all(source_is_judged(source) for source in sources) or both_in_one_place, (
        "agents/visual-reviewer.md does not check the images against the design doc and the visual profile"
    )


def test_visual_reviewer_returns_a_visual_review_block(visual_reviewer_body):
    assert "VISUAL REVIEW #<n>" in visual_reviewer_body


def test_visual_reviewer_finding_names_screen_width_state_and_tile(
    visual_reviewer_units, unit_matches
):
    assert unit_matches(
        visual_reviewer_units,
        r"\bscreens?\b",
        r"\bwidths?\b",
        r"\bstates?\b",
        r"\btiles?\b",
    ), "agents/visual-reviewer.md has no finding shape naming screen, width, state and tile"


def test_visual_reviewer_finding_gives_a_high_medium_or_nitpick_hint(
    visual_reviewer_units, unit_matches
):
    assert unit_matches(
        visual_reviewer_units,
        r"(?-i:\bHigh\b)",
        r"(?-i:\bMedium\b)",
        r"(?-i:\bNitpick\b)",
    ), "agents/visual-reviewer.md gives no High, Medium or Nitpick severity hint"


def test_visual_reviewer_finding_states_the_problem_in_one_line_not_a_fix(
    visual_reviewer_units, unit_matches
):
    in_context = with_headings(visual_reviewer_units)

    assert unit_matches(visual_reviewer_units, r"\bone[- ]line\b|\bsingle line\b"), (
        "agents/visual-reviewer.md does not state each problem in one line"
    )
    assert unit_matches(in_context, r"\bfix(?:es)?\b", NEGATION), (
        "agents/visual-reviewer.md does not say a finding is not a fix"
    )


def test_visual_reviewer_returns_approved_with_nothing_to_report(visual_reviewer_units, unit_matches):
    assert unit_matches(visual_reviewer_units, r"`approved`|\bapproved\b"), (
        "agents/visual-reviewer.md does not return `approved` with nothing to report"
    )


def test_visual_reviewer_reports_a_new_route_with_no_screens_row(visual_reviewer_units, unit_matches):
    assert unit_matches(
        visual_reviewer_units,
        r"(?-i:\bScreens\b)",
        r"\broutes?\b",
        r"\b(?:rows?|findings?)\b",
    ), "agents/visual-reviewer.md does not report a new route with no Screens table row"
