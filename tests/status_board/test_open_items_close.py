"""What closes an open item, and what does not.

Seam: records.py's hook mode and `dismiss`, read back through `records.py list`.

Spec upstream-adoption, Behaviour 37: a session's items close when the user replies in it or dismisses its
row; a permission item closes when the user grants or denies the prompt; a background task that wakes the
session closes nothing. The prompts that start a turn nobody typed, and the transcript lines a refusal
leaves, are Claude Code's own (ledger, Bundle, Externals).
"""

import pytest

DATABASE = "Which database should the service use?"
STAGING = "Send me the staging URL."

QUESTIONS = f"""The schema is ready.

**Open for you**
1. {DATABASE}
   - Postgres
   - SQLite
2. {STAGING}"""

REJECTED = {
    "type": "tool_result",
    "tool_use_id": "toolu_1",
    "is_error": True,
    "content": "The user doesn't want to proceed with this tool use. The tool use was rejected.",
}
INTERRUPTED = {"type": "text", "text": "[Request interrupted by user for tool use]"}

SUBAGENT = {"agent_id": "a1b2", "agent_type": "implementer"}


@pytest.fixture
def asking(session):
    """A session whose last answer left two questions open."""
    shop = session()
    shop.answer(QUESTIONS)
    return shop


@pytest.fixture
def awaiting_permission(session):
    """A running session stopped at a permission prompt."""
    shop = session()
    shop.live("busy")
    shop.ask_permission()
    return shop


@pytest.mark.parametrize(
    "prompt",
    [
        pytest.param("Postgres, and staging.example.test", id="answer"),
        pytest.param("What does <task-notification> mean in your log?", id="mentions-a-wake-marker"),
    ],
)
def test_user_reply_closes_every_item(board, asking, prompt):
    asking.prompt(prompt)

    assert board.items() == []


@pytest.mark.parametrize(
    "prompt",
    [
        pytest.param("<task-notification>\n<status>completed</status>\n</task-notification>", id="task"),
        pytest.param('<agent-message from="a1b2">Done.</agent-message>', id="agent"),
        pytest.param('<cross-session-message from="s-blog">Merged.</cross-session-message>', id="other-session"),
        pytest.param("[SYSTEM NOTIFICATION] A background task finished.", id="system"),
    ],
)
def test_background_wake_leaves_the_items_open(board, asking, prompt):
    asking.prompt(prompt)

    assert board.items() == [DATABASE, STAGING]


def test_scheduled_prompt_leaves_the_items_open(board, session):
    shop = session()
    shop.answer(QUESTIONS, crons=["Check the nightly build"])

    shop.prompt("Check the nightly build")

    assert board.items() == [DATABASE, STAGING]


def test_reply_after_a_wake_without_the_block_leaves_the_items_open(board, asking):
    asking.prompt("<task-notification>\n<status>completed</status>\n</task-notification>")

    asking.answer("The background run finished green.")

    assert board.items() == [DATABASE, STAGING]


def test_dismissing_a_row_closes_it(board, asking):
    board.dismiss(asking.id)

    assert board.items() == []


def test_dismissing_a_row_leaves_other_sessions_open(board, asking, session):
    session("s-blog", "blog", "Pick the theme").answer(QUESTIONS)

    board.dismiss(asking.id)

    assert board.blocked_sessions() == ["s-blog"]


def test_granted_permission_closes(board, awaiting_permission):
    awaiting_permission.tools_returned()

    assert board.blocked() == []


@pytest.mark.parametrize(
    "block", [pytest.param(REJECTED, id="rejected"), pytest.param(INTERRUPTED, id="interrupted")]
)
def test_refused_permission_closes(board, awaiting_permission, block):
    awaiting_permission.refuse(block)

    assert board.blocked() == []


def test_refusal_before_the_prompt_leaves_it_open(board, awaiting_permission):
    awaiting_permission.refuse(REJECTED, timestamp="2001-01-01T00:00:00.000Z")

    assert board.blocked_sessions() == [awaiting_permission.id]


def test_refused_subagent_permission_closes(board, session):
    shop = session()
    shop.live("busy")
    shop.ask_permission(**SUBAGENT)

    shop.refuse(REJECTED, agent="a1b2")

    assert board.blocked() == []


def test_subagent_permission_stays_open_when_the_main_thread_goes_on(board, session):
    shop = session()
    shop.live("busy")
    shop.ask_permission(**SUBAGENT)

    shop.tools_returned()

    assert board.blocked_sessions() == [shop.id]
