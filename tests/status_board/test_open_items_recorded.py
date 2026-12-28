"""What makes an open item, and what its row says.

Seam: records.py's hook mode (Stop, PermissionRequest) read back through `records.py list`.

Spec upstream-adoption, Behaviour 36: the "Open for you" block and a permission prompt are the only two
things that make an open item, and a turn that ends without the block asks nothing. Behaviour 38: the row
shows the project and what is needed, such as "7 questions".
"""

import pytest

TWO_ITEMS = """The schema is ready and the tests pass.

**Open for you**
1. Which database should the service use?
   - Postgres
   - SQLite
2. Send me the staging URL."""

SEVEN_ITEMS = """Seven choices are left.

**Open for you**
1. Which database?
2. Which region?
3. Which domain?
4. Which licence?
5. Which logo?
6. Which currency?
7. Which release day?"""

OTHER_SCRIPT = """One choice is left.

**Open for you**
1. D\u00e9ployer \u00e0 \u6771\u4eac ou \u00e0 Z\u00fcrich ?
   - \u6771\u4eac
   - Z\u00fcrich"""


def test_block_items_are_listed_with_their_options(board, session):
    session().answer(TWO_ITEMS)

    items = [(item["kind"], item["text"], item["options"]) for row in board.blocked() for item in row["items"]]
    assert items == [
        ("question", "Which database should the service use?", ["Postgres", "SQLite"]),
        ("question", "Send me the staging URL.", []),
    ]


@pytest.mark.parametrize(
    "message",
    [
        pytest.param("The schema is ready. Should I use Postgres or SQLite?", id="question-in-prose"),
        pytest.param("All merged. Nothing is open for you now.\n\n1. Schema\n2. Tests", id="block-name-in-prose"),
    ],
)
def test_turn_without_the_block_asks_nothing(board, session, message):
    session().answer(message)

    assert board.blocked() == []


def test_permission_prompt_is_an_open_item_without_options(board, session):
    shop = session()
    shop.live("busy")

    shop.ask_permission()

    items = [(item["kind"], item["options"]) for row in board.blocked() for item in row["items"]]
    assert items == [("permission", [])]


def test_item_in_another_script_is_listed_as_written(board, session):
    session().answer(OTHER_SCRIPT)

    items = [(item["text"], item["options"]) for row in board.blocked() for item in row["items"]]
    assert items == [
        ("D\u00e9ployer \u00e0 \u6771\u4eac ou \u00e0 Z\u00fcrich ?", ["\u6771\u4eac", "Z\u00fcrich"]),
    ]


def test_seven_questions_read_as_7_questions(board, session):
    session().answer(SEVEN_ITEMS)

    assert [row["need"] for row in board.blocked()] == ["7 questions"]


def test_row_shows_the_sessions_project_and_title(board, session):
    """The title is the user's own, not one generated after it: the label the session's tab carries."""
    shop = session(title="First generated title")
    shop.write_line({"type": "custom-title", "customTitle": "Shop database", "sessionId": shop.id})
    shop.write_line({"type": "ai-title", "aiTitle": "Later generated title", "sessionId": shop.id})

    shop.answer(TWO_ITEMS)

    rows = [(row["project"], row["title"], row["folder"]) for row in board.blocked()]
    assert rows == [("shop", "Shop database", str(shop.folder))]
