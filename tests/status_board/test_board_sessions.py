"""Which sessions the board lists, in which group and order, and which it leaves out.

Seam: `records.py list` over the records its hook mode wrote and the entries Claude Code keeps for live
processes.

Spec upstream-adoption, Behaviour 38 (every project, blocked first, newest first, one row per session),
Behaviour 45 (still working: a live session with a turn running or background work unfinished) and
Failure 61 (an unreadable record is skipped and counted; a session whose transcript is gone is dropped).
"""

import os

import pytest

QUESTION = """The draft is ready.

**Open for you**
1. Which title should the page carry?"""

NO_QUESTION = "Started. I will report when it ends."


def test_blocked_sessions_of_every_project_are_listed_newest_first(board, session):
    """The order asked (blog, shop, atlas) is neither the order of the names nor its reverse."""
    session("s-blog", "blog", "Blog title").answer(QUESTION)
    session("s-shop", "shop", "Shop title").answer(QUESTION)
    session("s-atlas", "atlas", "Atlas title").answer(QUESTION)

    rows = [(row["session"], row["project"]) for row in board.blocked()]
    assert rows == [("s-atlas", "atlas"), ("s-shop", "shop"), ("s-blog", "blog")]


def test_blocked_session_still_busy_has_one_row(board, session):
    shop = session()
    shop.answer(QUESTION, tasks=["running"])
    shop.live("busy")

    listed = board.list()

    assert [row["session"] for row in listed["blocked"] + listed["working"]] == [shop.id]
    assert [row["session"] for row in listed["blocked"]] == [shop.id]


def test_session_with_a_running_turn_is_listed_as_working(board, session):
    shop = session(title="Build the cart")
    shop.start()
    shop.live("busy")
    shop.prompt("Build the cart")

    rows = [(row["session"], row["project"], row["title"]) for row in board.list()["working"]]
    assert rows == [("s-shop", "shop", "Build the cart")]


@pytest.mark.parametrize(
    ("status", "task"),
    [
        pytest.param("idle", "running", id="task-running"),
        pytest.param("idle", "pending", id="task-pending"),
        pytest.param("shell", "running", id="shell-running"),
    ],
)
def test_session_with_unfinished_background_work_is_listed_as_working(board, session, status, task):
    shop = session()
    shop.live(status)

    shop.answer(NO_QUESTION, tasks=[task])

    assert board.working_sessions() == [shop.id]


@pytest.mark.parametrize(
    "tasks", [pytest.param([], id="no-task"), pytest.param(["completed"], id="task-completed")]
)
def test_session_with_nothing_running_is_not_listed_as_working(board, session, tasks):
    shop = session()
    shop.live("idle")

    shop.answer("All done.", tasks=tasks)

    assert board.working_sessions() == []


@pytest.mark.parametrize(
    ("status", "tasks"),
    [pytest.param("busy", [], id="turn-running"), pytest.param("idle", ["running"], id="task-running")],
)
def test_session_whose_process_is_gone_is_not_listed_as_working(board, session, gone_process, status, tasks):
    shop = session()
    shop.answer(NO_QUESTION, tasks=tasks)

    shop.process(*gone_process, status)

    assert board.working_sessions() == []


def test_session_whose_pid_belongs_to_another_process_is_not_listed_as_working(board, session):
    shop = session()
    shop.answer(NO_QUESTION, tasks=["running"])

    shop.process(os.getpid(), "1", "busy")

    assert board.working_sessions() == []


@pytest.mark.parametrize(
    "content",
    [
        pytest.param("", id="empty"),
        pytest.param('{"session": "s-bad", "items": [', id="cut-short"),
        pytest.param("[]", id="not-a-record"),
    ],
)
def test_unreadable_record_is_skipped_and_counted(board, session, content):
    session().answer(QUESTION)
    (board.records / "s-bad.json").write_text(content, encoding="utf-8")

    listed = board.list()

    assert ([row["session"] for row in listed["blocked"]], listed["skipped"]) == (["s-shop"], 1)


def test_session_whose_transcript_is_gone_is_dropped(board, session):
    gone = session()
    gone.answer(QUESTION)
    session("s-blog", "blog", "Blog title").answer(QUESTION)

    gone.transcript.unlink()

    listed = board.list()
    assert ([row["session"] for row in listed["blocked"]], listed["skipped"]) == (["s-blog"], 0)
