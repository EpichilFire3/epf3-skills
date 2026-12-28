"""The tester script reports the faults planted in a local page.

Expected values come from ticket #219, criterion 5 ("Given a local page with planted faults, when the
tester script is run against it, then the faults are reported"), spec upstream-adoption, Behaviour 47 (one
tester "types odd or very long input", one "goes back, reloads and double-clicks"), and the script's
contract in the Bundle: every action prints the page's address and "an uncaught error, a console error, a
response of 400 or more, a failed request". The planted messages and paths are fixtures/preview.py's.
"""

import pytest

PLANTED = [
    pytest.param("/throws.html", ["planted-uncaught-fault"], id="uncaught_error"),
    pytest.param("/console.html", ["planted-console-fault"], id="console_error"),
    pytest.param("/rejected.html", ["/api/rejected", r"\b400\b"], id="response_of_400"),
    pytest.param("/dropped.html", ["/api/hangs-up"], id="failed_request"),
]

# The fault shows only when the page really gets the double click, the reload or all 5000 characters.
BEHIND_AN_ACTION = [
    pytest.param(["dblclick", "#twice"], "planted-double-click-fault", id="double_click"),
    pytest.param(["reload"], "planted-reload-fault", id="reload"),
    pytest.param(["type", "#box", "x", "--repeat", "5000"], "planted-long-input-fault", id="very_long_input"),
]


@pytest.mark.parametrize("path, fault", PLANTED)
def test_planted_fault_is_reported(visit, lines_with, path, fault):
    output = visit(path)

    assert lines_with(output, *fault) != [], f"no line reports {fault}:\n{output}"


def test_sound_request_is_not_reported_as_a_fault(visit, lines_with):
    output = visit("/sound.html")

    assert lines_with(output, r"/sound\.html") != [], f"the page's address is not printed:\n{output}"
    assert lines_with(output, "/api/fine") == []


@pytest.mark.parametrize("action, fault", BEHIND_AN_ACTION)
def test_fault_behind_a_persona_action_is_reported(act, action, fault):
    opened = act("persona", "open", "/acts.html")

    output = act("persona", *action) + "\n" + act("persona", "look")

    assert fault not in opened
    assert fault in output


def test_back_returns_to_the_page_before(act, lines_with):
    act("persona", "open", "/page-one.html")
    act("persona", "open", "/page-two.html")

    output = act("persona", "back")

    assert lines_with(output, r"/page-one\.html") != [], f"back does not print the page before:\n{output}"
