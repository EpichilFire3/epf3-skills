"""The profiles, the bundle's runner row and the glossary-facing text name radius, wide and full runs.

Expected values come from ticket RR-06 "What to build" (the pytest and jest test profiles, the
surface bundle's runner row and the glossary-facing skill text name radius, wide and full runs
instead of focused and full), spec rerun-radius, Behaviour 14 (a radius run is serial), and the
vocabulary of docs/CONTEXT.md, "## Suite runs" (Radius run, Wide run, Full run).

The seams are the Commands table of skills/implement-tests/profiles/python-pytest.md and
typescript-jest.md (a row is named by its Step cell), the Runner row of
skills/implement-tests/surface-bundle.md's "What the bundle carries" table, and the whole of
skills/run-tests/triager-prompt.md and agents/test-author.md.
"""

import re

import pytest

PROFILE_NAMES = ["pytest", "jest"]

RADIUS = r"\bradius\b"
FOCUSED = r"\bfocus\w*"
FOCUSED_RUN = r"\bfocused run"
SLOT_WORKERS = r"EPF3_SLOTS|\bepf3-slot\s+--slots\b"
XDIST_FLAG = r"(?<![\w-])(-n|--numprocesses)(\s+|=)"


@pytest.mark.parametrize("profile", PROFILE_NAMES)
@pytest.mark.parametrize(
    "kind",
    [pytest.param(r"\bradius\b", id="radius"), pytest.param(r"\bfull\b", id="full")],
)
def test_profile_commands_table_has_a_run_row_of_each_kind(profile, kind, profile_steps):
    steps = profile_steps(profile)

    assert [step for step in steps if re.search(kind, step, re.IGNORECASE)] != [], (
        f"the {profile} profile's Commands table has no row whose Step names {kind!r}; its steps are {steps!r}"
    )


@pytest.mark.parametrize("profile", PROFILE_NAMES)
def test_profile_commands_table_names_no_focused_run(profile, profile_steps):
    steps = profile_steps(profile)

    assert [step for step in steps if re.search(FOCUSED, step, re.IGNORECASE)] == [], (
        f"the {profile} profile's Commands table still names a focused run: {steps!r}"
    )


@pytest.mark.parametrize("profile", PROFILE_NAMES)
def test_radius_command_takes_no_slots_or_slot_worker_count(profile, profile_rows_named):
    radius = profile_rows_named(profile, RADIUS)
    assert radius != [], f"the {profile} profile's Commands table has no radius row"

    parallel = [row for row in radius if re.search(SLOT_WORKERS, row)]

    assert parallel == [], f"a radius command in the {profile} profile declares slots or reads EPF3_SLOTS"


def test_pytest_radius_command_passes_no_xdist_worker_flag(profile_rows_named):
    radius = profile_rows_named("pytest", RADIUS)
    assert radius != [], "the pytest profile's Commands table has no radius row"

    parallel = [row for row in radius if re.search(XDIST_FLAG, row)]

    assert parallel == [], "a radius pytest command passes -n"


@pytest.mark.parametrize(
    "kind",
    [pytest.param(r"\bradius\b", id="radius"), pytest.param(r"\bwide\b", id="wide")],
)
def test_surface_bundle_runner_row_names_the_run_kind(kind, runner_row):
    assert re.search(kind, runner_row, re.IGNORECASE), (
        f"the surface bundle's Runner row does not name {kind!r}: {runner_row!r}"
    )


def test_surface_bundle_runner_row_names_no_focused_run(runner_row):
    assert runner_row != "", "surface-bundle.md's 'What the bundle carries' table has no Runner row"

    assert re.search(FOCUSED, runner_row, re.IGNORECASE) is None, (
        f"the surface bundle's Runner row still names a focused run: {runner_row!r}"
    )


@pytest.mark.parametrize("name", ["triager", "author"])
def test_glossary_facing_text_names_no_focused_run(name, glossary_file_units):
    found = glossary_file_units(name)
    assert found != [], f"the {name} file has no text to read"

    focused = [unit for unit in found if re.search(FOCUSED_RUN, unit, re.IGNORECASE)]

    assert focused == [], f"the {name} file still names a focused run: {focused!r}"


def test_test_author_names_the_radius_run(glossary_file_units, unit_matches):
    assert unit_matches(glossary_file_units("author"), r"\bradius run\b"), (
        "agents/test-author.md does not name the radius run its `existing` tests join"
    )
