"""What the board's page shows, and what its rows let the user do.

Seam: the HTML the extension gives the editor, shown in Chromium with data in the shape `records.py list`
prints, read as visible text and as the messages the page posts (ledger, Bundle).

Spec upstream-adoption, Behaviour 38 to 41, Failure 60 and 61. The titles, projects and messages here hold
no digits, so a number on the page is the board's own count.
"""

import re

import pytest

# The page's clock is pinned to this second (page_driver.py), so no row has an age to show.
ASKED = 1800000000

FULL_MESSAGE = """The first paragraph names the risk of each choice.

The middle paragraph names who is affected.

The last paragraph names the cost of waiting."""


def _question(options):
    return {"kind": "question", "text": "Where should the cache live?", "options": options, "message": FULL_MESSAGE}


PERMISSION = {"kind": "permission", "text": "Bash: make deploy", "options": [], "message": FULL_MESSAGE}


def _session(project):
    return {
        "session": f"s-{project}",
        "title": f"Work on {project}",
        "project": project,
        "folder": f"/projects/{project}",
        "ipc": "",
    }


def _blocked(project, need, item):
    return {**_session(project), "need": need, "asked": ASKED, "items": [item]}


def _data(blocked=(), working=(), skipped=0):
    return {"blocked": list(blocked), "working": list(working), "skipped": skipped}


def test_blocked_rows_come_before_working_rows_under_their_counts(run_page):
    shown = run_page(
        _data(
            blocked=[
                _blocked("shopfront", "one question", _question([])),
                _blocked("bloghost", "one question", _question([])),
            ],
            working=[_session("docshelf"), _session("apigate"), _session("infralab")],
        )
    )["text"]

    order = re.findall(r"shopfront|bloghost|docshelf|apigate|infralab", shown)
    assert list(dict.fromkeys(order))[:2] == ["shopfront", "bloghost"]
    assert set(order[order.index("bloghost") :]) >= {"docshelf", "apigate", "infralab"}
    above_blocked, rest = shown.split("shopfront", 1)
    between = re.split(r"docshelf|apigate|infralab", rest.split("bloghost", 1)[1], maxsplit=1)[0]
    assert re.findall(r"\b2\b", above_blocked) == ["2"]
    assert re.findall(r"\b3\b", between) == ["3"]


def test_empty_board_reads_nothing_needs_you_and_lists_sessions_at_work(run_page):
    shown = run_page(_data(working=[_session("docshelf")]))["text"]

    assert "Nothing needs you" in shown
    assert "docshelf" in shown


def test_page_shows_how_many_records_were_skipped(run_page):
    shown = run_page(_data(working=[_session("docshelf")], skipped=4))["text"]

    assert re.findall(r"\b4\b", shown) == ["4"]


def test_selecting_a_row_shows_the_whole_first_message(run_page):
    data = _data(blocked=[_blocked("shopfront", "one question", _question(["In memory", "On disk"]))])

    shown = run_page(data, select="one question")["text"]

    assert [line for line in FULL_MESSAGE.split("\n\n") if line not in shown] == []


def test_answering_a_row_posts_the_picked_option(run_page):
    row = _blocked("shopfront", "one question", _question(["In memory", "On disk"]))

    posted = run_page(_data(blocked=[row]), select="one question", pick="On disk", press_all=True)["posted"]

    answers = [message for message in posted if message["type"] == "open" and message.get("reply")]
    assert {message["row"]["session"] for message in answers} == {"s-shopfront"}
    assert [message["reply"] for message in answers if "On disk" not in message["reply"]] == []


@pytest.mark.parametrize(
    "item", [pytest.param(PERMISSION, id="permission"), pytest.param(_question([]), id="question-without-options")]
)
def test_row_without_options_has_no_answer_action(run_page, item):
    row = _blocked("shopfront", "one thing", item)

    posted = run_page(_data(blocked=[row]), select="one thing", press_all=True)["posted"]

    assert {message["type"] for message in posted} == {"open", "dismiss"}
    assert [message for message in posted if message.get("reply")] == []


def test_page_takes_its_colours_from_the_theme(page_html):
    style = "\n".join(re.findall(r"<style[^>]*>(.*?)</style>", page_html, re.DOTALL))
    outside_theme = re.sub(r"var\([^()]*\)", "", style)

    assert "var(--vscode-" in style
    assert re.findall(r":[^;{}]*(#[0-9a-fA-F]{3,8}\b|\b(?:rgb|hsl)a?\()", outside_theme) == []
