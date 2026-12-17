"""Off-scale values set on the page's body are measured like any other element's.

Expected values come from spec frontend-visual-suite Behaviour 21 (it reports as an off-scale value any
padding, margin, gap, font size, text colour, background colour, border colour or border radius not in the
token set for its axis). Check names are the script docstring's.

Runs (conftest.py): body_off_run, whose body (id page-body, fixtures/body-off.html) carries 13 px padding,
margin, gap, font size and radius, colour #123456, background #fafafa and border colour #abcdef, none of
them a token of the fixture theme; body_on_run, whose body (fixtures/body-on.html) carries a token of the
right axis for each of the same properties. A finding is on the body when its selector names page-body as
a whole token or its last compound is the body element.
"""

import re

import pytest

CHECKS = [
    pytest.param(check, id=check)
    for check in (
        "padding",
        "margin",
        "gap",
        "font-size",
        "text-color",
        "background-color",
        "border-color",
        "border-radius",
    )
]

_BODY_ID = re.compile(r"(?<![\w-])page-body(?![\w-])")
_BODY_LAST = re.compile(r"(?:^|[\s>+~])body(?![\w-])[^\s>+~]*$")


def _on_body(run, check):
    return [
        f
        for f in run.findings()
        if f.check == check and (_BODY_ID.search(f.selector) or _BODY_LAST.search(f.selector.strip()))
    ]


@pytest.mark.parametrize("check", CHECKS)
def test_off_scale_value_on_the_body_is_reported(body_off_run, check):
    assert _on_body(body_off_run, check) != [], body_off_run.describe()


@pytest.mark.parametrize("check", CHECKS)
def test_on_scale_value_on_the_body_is_not_reported(body_on_run, check):
    assert _on_body(body_on_run, check) == [], body_on_run.describe()
