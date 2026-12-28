"""The recording hook never stops a session, and its records stay private to the user and the machine.

Seam: records.py's hook mode and `list`, run as a program.

Spec upstream-adoption, Failure 62 (when the hook fails, the session goes on and that row is missing) and
the technical constraints (hooks fail open; one record per session, on this machine, readable only by the
user). Ticket UA-04, criterion 13: nothing is sent off the machine.
"""

import stat

import pytest

QUESTION = """The draft is ready.

**Open for you**
1. Which title should the page carry?"""

# Python loads a module of this name at start-up; it notes every connection the program tries to open.
WATCHER = """
import os
import sys


def note(text):
    log = os.open(os.environ["BOARD_NETWORK_LOG"], os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
    os.write(log, (text + "\\n").encode())
    os.close(log)


def watch(event, args):
    if event in ("socket.connect", "socket.getaddrinfo", "socket.sendto"):
        note(event)


note("watching")
sys.addaudithook(watch)
"""


@pytest.mark.parametrize(
    "stdin_text",
    [
        pytest.param("", id="empty-stdin"),
        pytest.param("not json at all", id="not-json"),
        pytest.param('{"session_id": "s-shop", ', id="truncated-object"),
        pytest.param("[]", id="array-not-object"),
        pytest.param("{}", id="no-keys"),
    ],
)
def test_hook_exits_0_on_input_it_cannot_use(board, stdin_text):
    result = board.run(stdin=stdin_text)

    assert (result.returncode, board.blocked()) == (0, [])


def test_hook_exits_0_when_it_cannot_write(board, session):
    """A file stands where the folder of the records belongs."""
    shop = session()
    (board.home / ".local").mkdir()
    (board.home / ".local" / "state").write_text("in the way", encoding="utf-8")

    result = shop.answer(QUESTION)

    assert result.returncode == 0


def test_failed_record_leaves_the_other_rows(board, session):
    """A folder stands where one session's record belongs, so only that record cannot be written."""
    shop = session()
    blog = session("s-blog", "blog", "Blog title")
    (board.records / f"{shop.id}.json").mkdir(parents=True)

    codes = [shop.answer(QUESTION).returncode, blog.answer(QUESTION).returncode]

    assert (codes, board.blocked_sessions()) == ([0, 0], ["s-blog"])


def test_record_is_readable_only_by_the_user(board, session):
    shop = session()

    shop.answer(QUESTION)

    mode = stat.S_IMODE((board.records / f"{shop.id}.json").stat().st_mode)
    assert oct(mode & 0o077) == "0o0"


@pytest.mark.parametrize(
    "act",
    [
        pytest.param(lambda shop, board: shop.answer(QUESTION), id="recording"),
        pytest.param(lambda shop, board: board.run("list"), id="listing"),
    ],
)
def test_recording_and_listing_open_no_connection(board, session, tmp_path, monkeypatch, act):
    shop = session()
    shop.answer(QUESTION)
    watcher = tmp_path / "watcher"
    watcher.mkdir()
    (watcher / "sitecustomize.py").write_text(WATCHER, encoding="utf-8")
    log = tmp_path / "network.log"
    monkeypatch.setenv("PYTHONPATH", str(watcher))
    monkeypatch.setenv("BOARD_NETWORK_LOG", str(log))

    result = act(shop, board)

    assert (result.returncode, set(log.read_text(encoding="utf-8").splitlines())) == (0, {"watching"})
