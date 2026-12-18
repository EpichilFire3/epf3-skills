"""The report's finding lines and the screenshots in the output folder.

Expected values come from spec frontend-visual-suite Behaviour 17 (every row in each state at 375, 768
and 1440 px wide) and Behaviour 22 (the report lists `<check> <selector> measured <value> expected <set
or limit> <tile>`; the output holds every screen in each state at each width as viewport-height tiles at
device scale 1, none over 1568 px on the long edge, plus one blurred copy of each first viewport), and
the technical constraint that rules out one tall full-page capture.

At device scale 1 a tile of a 375 px wide render is 375 px wide. fixtures/home.html pads #home-pad 13 px
at 375, 17 px at 768 and 19 px at 1440 (media queries at 600 and 1000 px). fixtures/tall.html is over
5000 px tall, so at most 1568 px per tile takes at least four tiles per width. fixtures/roots.html fits
in one viewport, so its one screen in one state gives a tile and a blurred copy per width.

Runs (conftest.py): states_run, clean_run (tall.html), roots_run (roots.html), look_alike_routes_run
(roots.html at four routes).
"""

from pathlib import Path

WIDTHS = [375, 768, 1440]


def test_audit_renders_each_width(states_run):
    measured = set().union(*(states_run.numbers(f.measured) for f in states_run.naming("padding", "home-pad")))

    assert sorted(measured & {13.0, 17.0, 19.0}) == [13.0, 17.0, 19.0], states_run.describe()


def test_finding_line_names_a_tile_in_the_output_folder(states_run):
    written = {name for name, _, _ in states_run.tiles()}
    lines = states_run.naming("padding", "home-pad")
    named = [
        [Path(token).name for token in finding.expected.split() if token.endswith(".png")] for finding in lines
    ]

    message = f"tiles named {named}, written {sorted(written)}\n{states_run.describe()}"

    assert lines != [], message
    assert all(set(tiles) & written for tiles in named), message


def test_tiles_are_at_the_three_audit_widths(clean_run):
    widths = {width for _, width, _ in clean_run.tiles()}

    assert sorted(widths & set(WIDTHS)) == WIDTHS, f"png widths {sorted(widths)}"


def test_no_tile_is_over_1568_px_on_the_long_edge(clean_run):
    over = [(name, width, height) for name, width, height in clean_run.tiles() if max(width, height) > 1568]

    assert over == []


def test_tall_page_is_cut_into_viewport_height_tiles(clean_run):
    tiles = clean_run.tiles()
    counts = {width: len([name for name, tile_width, _ in tiles if tile_width == width]) for width in WIDTHS}

    assert [width for width in WIDTHS if counts[width] < 4] == [], f"pngs per width {counts}"


def test_each_render_has_a_blurred_copy_beside_its_tile(roots_run):
    assert len(roots_run.tiles()) >= 6, f"pngs {roots_run.tiles()}\n{roots_run.describe()}"


def test_screens_with_look_alike_routes_keep_their_own_tiles(look_alike_routes_run):
    tiles_and_blurs = 4 * len(WIDTHS) * 2

    assert len(look_alike_routes_run.tiles()) == tiles_and_blurs, look_alike_routes_run.describe()
