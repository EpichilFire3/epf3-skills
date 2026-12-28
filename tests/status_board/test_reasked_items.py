"""An item asked again: still the message that first asked it, and a dismissed one stays closed.

Seam: records.py's hook mode and `dismiss`, read back through `records.py list`.

Spec upstream-adoption, Behaviour 37 (the next answer's block opens the rest again, each with the message
that first asked it; a dismissed item stays closed when a later answer repeats it) and Behaviour 39 (the
full message, whatever the session said afterwards).
"""

import pytest

DATABASE = "Which database should the service use?"
STAGING = "Send me the staging URL."

FIRST = f"""The schema is ready, and here is the whole reasoning behind both questions.

**Open for you**
1. {DATABASE}
   - Postgres
   - SQLite
2. {STAGING}"""

REPEATED = f"""The background run finished green.

**Open for you**
1. {DATABASE}
   - Postgres
   - SQLite
2. {STAGING}"""

ONLY_STAGING = f"""Postgres it is.

**Open for you**
1. {STAGING}"""

LONG = "\n".join(["The start of a long report.", "x" * 20000, FIRST])

WAKE = "<task-notification>\n<status>completed</status>\n</task-notification>"


def _asked(board):
    return [(item["text"], item["message"]) for row in board.blocked() for item in row["items"]]


def test_repeated_item_keeps_the_message_that_first_asked_it(board, session):
    shop = session()
    shop.answer(FIRST)
    shop.prompt(WAKE)

    shop.answer(REPEATED)

    assert _asked(board) == [(DATABASE, FIRST), (STAGING, FIRST)]


def test_item_left_unanswered_opens_again_with_its_first_message(board, session):
    shop = session()
    shop.answer(FIRST)
    shop.prompt("Postgres")

    shop.answer(ONLY_STAGING)

    assert _asked(board) == [(STAGING, FIRST)]


@pytest.mark.parametrize(
    "prompt", [pytest.param(WAKE, id="after-a-wake"), pytest.param("Go on", id="after-a-reply")]
)
def test_dismissed_item_stays_closed_when_repeated(board, session, prompt):
    shop = session()
    shop.answer(FIRST)
    board.dismiss(shop.id)
    shop.prompt(prompt)

    shop.answer(REPEATED)

    assert _asked(board) == []


def test_new_item_after_a_dismissal_opens(board, session):
    shop = session()
    shop.answer(ONLY_STAGING)
    board.dismiss(shop.id)

    shop.answer(FIRST)

    assert _asked(board) == [(DATABASE, FIRST)]


def test_long_message_is_kept_whole(board, session):
    session().answer(LONG)

    assert _asked(board) == [(DATABASE, LONG), (STAGING, LONG)]
