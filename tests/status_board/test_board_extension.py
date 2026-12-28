"""What the board's extension does with a row: answer, open, dismiss.

Seam: tools/status-board/extension/extension.js run under node with a stand-in for the editor's own
`vscode` module, over the real records.py in a temporary home (ledger, Bundle). The stand-in records what
the extension asked of the editor. `claude-vscode.editor.open` is Claude Code's own command: it opens a
session and types a prompt in without sending it.

Spec upstream-adoption, Behaviour 38, 40, 42 and 43. The notification tool is not installed in these homes.
"""

import json
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]

WINDOW = "/run/user/1000/vscode-ipc-this-window.sock"
OTHER_WINDOW = "/run/user/1000/vscode-ipc-other-window.sock"
OPEN_SESSION = "claude-vscode.editor.open"

QUESTION = """The draft is ready.

**Open for you**
1. Where should the cache live?
   - In memory
   - On disk"""

READY = {"message": {"type": "ready"}, "until": ["posted"]}


@pytest.fixture
def shop(session):
    """A session of this machine with one question open, titled "Pick the database"."""
    made = session()
    made.answer(QUESTION)
    return made


@pytest.fixture
def row(board, shop):
    """Its row on the board, held by the window the extension runs in."""
    return {**board.blocked()[0], "ipc": WINDOW}


def _open(row, reply, *until):
    return {"message": {"type": "open", "row": row, "reply": reply}, "until": list(until)}


def _opened(seen):
    """(session, typed-in text) of each session the extension opened."""
    return [
        (call["args"][0], (call["args"] + [None, None])[1] or "")
        for call in seen["commands"]
        if call["command"] == OPEN_SESSION
    ]


def test_answer_with_the_tab_closed_opens_the_session_with_the_reply_typed_in(run_extension, shop, row):
    seen = run_extension(READY, _open(row, "On disk", "commands"), folders=[shop.folder])

    assert (_opened(seen), seen["clipboard"]) == ([(shop.id, "On disk")], [])


def test_answer_with_the_tab_open_copies_the_reply_and_says_to_paste_it(run_extension, shop, row):
    tab = {"label": "Pick the database", "viewType": "mainThreadWebview-claudeVSCodePanel"}

    seen = run_extension(
        READY, _open(row, "On disk", "clipboard", "infos", "commands"), folders=[shop.folder], tabs=[tab]
    )

    assert seen["clipboard"] == ["On disk"]
    assert [session for session, _ in _opened(seen)] == [shop.id]
    assert ["paste" in text.lower() for text in seen["infos"]] == [True]


def test_opening_a_row_in_this_window_opens_its_session(run_extension, shop, row):
    seen = run_extension(READY, _open(row, "", "commands"), folders=[shop.folder])

    assert (_opened(seen), seen["clipboard"]) == ([(shop.id, "")], [])


def test_opening_a_row_of_another_window_opens_its_folder(run_extension, board, shop, row):
    here = board.home / "projects" / "blog"
    here.mkdir(parents=True)

    seen = run_extension(
        READY, _open({**row, "ipc": OTHER_WINDOW}, "On disk", "commands"), folders=[here]
    )

    folders = [call["args"][0]["fsPath"] for call in seen["commands"] if call["command"] == "vscode.openFolder"]
    request = json.loads((board.records.parent / "request.json").read_text(encoding="utf-8"))
    assert folders == [str(shop.folder)]
    assert (request["session"], request["reply"]) == (shop.id, "On disk")


def test_window_asked_for_a_session_opens_it_with_the_reply(run_extension, shop):
    request = {
        "session": shop.id,
        "title": "Pick the database",
        "folder": str(shop.folder),
        "ipc": WINDOW,
        "reply": "On disk",
    }

    seen = run_extension(READY, {"request": request, "until": ["commands"]}, folders=[shop.folder])

    assert _opened(seen) == [(shop.id, "On disk")]


def test_board_lists_the_same_open_items_as_records_list(run_extension, board, shop, session):
    session("s-blog", "blog", "Blog title").answer(QUESTION)

    seen = run_extension(READY, folders=[shop.folder])

    listed = board.blocked()
    assert [row["session"] for row in listed] == ["s-blog", "s-shop"]
    assert seen["posted"][-1]["blocked"] == listed


def test_dismissing_on_the_board_closes_the_row(run_extension, board, shop):
    dismiss = {"message": {"type": "dismiss", "session": shop.id}, "until": ["cleared"]}

    run_extension(READY, dismiss, folders=[shop.folder])

    assert board.blocked() == []


def test_view_sits_in_the_right_sidebar():
    manifest = json.loads(
        (REPO / "tools" / "status-board" / "extension" / "package.json").read_text(encoding="utf-8")
    )

    contributes = manifest["contributes"]
    assert [box["id"] for box in contributes["viewsContainers"]["secondarySidebar"]] == ["claudeStatusBoard"]
    assert [view["id"] for view in contributes["views"]["claudeStatusBoard"]] == ["claudeStatusBoard.view"]
