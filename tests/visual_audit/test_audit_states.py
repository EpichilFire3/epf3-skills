"""Reaching each state of a Screens row, and rendering a settled page.

Expected values come from spec frontend-visual-suite Behaviour 18 (each render waits for network idle,
with animations and transitions disabled), Behaviour 19 (the default state needs no rule; a url state
renders at that url; an interception rule answers matching requests with an empty list, an error status,
or holds them open for loading; a state with no way is reported as not reached, a measured finding),
Failure 5 (that state blocks like any other) and Failure 6 (an interception does not change a page the
server renders).

Every note the list page shows carries an off-scale 13 px padding, so the state a render reached is a
padding finding naming that note's id: #empty-note for an empty list, #error-note for an error status,
#loading-note while the request is held, #filtered-note at ?filter=on, #item-0 once the API's answer,
sent one second after the request, has rendered.

Runs (conftest.py): states_run (index, list and ssr rows), unreached_run (a clean screen whose row lists
a state, offline, with no way to reach it).
"""

import re

import pytest

STATE_NOTES = [
    pytest.param("empty-note", id="empty"),
    pytest.param("error-note", id="error"),
    pytest.param("loading-note", id="loading"),
    pytest.param("filtered-note", id="url"),
]


def test_audit_renders_the_default_state_with_no_rule(states_run):
    assert states_run.naming("padding", "home-pad") != [], states_run.describe()


@pytest.mark.parametrize("note", STATE_NOTES)
def test_audit_renders_each_state_the_way_its_row_names(states_run, note):
    assert states_run.naming("padding", note) != [], states_run.describe()


def test_audit_measures_data_that_arrives_after_load(states_run):
    assert states_run.naming("padding", "item-0") != [], states_run.describe()


def test_audit_leaves_a_server_rendered_page_unchanged_by_an_interception(states_run):
    assert states_run.naming("padding", "ssr-list") != [], states_run.describe()


@pytest.mark.parametrize(
    "element",
    [pytest.param("animated-box", id="animation"), pytest.param("transition-box", id="transition")],
)
def test_audit_disables_animations_and_transitions_before_measuring(states_run, element):
    assert states_run.naming("padding", element) == [], states_run.describe()


def test_audit_reports_a_state_with_no_way_as_not_reached(unreached_run):
    reported = [
        line
        for line in unreached_run.report.splitlines()
        if re.search(r"not[ -]reached", line, re.IGNORECASE) and re.search(r"\boffline\b", line)
    ]

    assert reported != [], unreached_run.describe()


def test_not_reached_state_blocks_the_run(unreached_run):
    assert unreached_run.returncode == 1, unreached_run.describe()
