"""A hook test that builds a hook input itself fails the suite.

Spec dispatch-binding-and-test-edits, Behaviour 20: "A hook test that builds a hook input itself
(any input carrying a hook event name) instead of taking it from the shared model fails the suite.
The check is on where the input was built, not on which event names it uses, so a hand-built
sequence of valid names in the wrong order fails too." Behaviour 21: every existing hook test takes
its hook inputs from the shared model. Ticket DBT-01, criterion 7.

The lint reads each test source as a syntax tree (conftest.py); the model, tests/hook_event_model.py,
is the one file allowed to build a hook input.
"""

from pathlib import Path

REPO = Path(__file__).resolve().parents[2]

# Valid event names, in an order the harness never produces for a nested dispatch: the returned
# PostToolUse before the child's start.
HAND_BUILT_DICTS = '''
def send_events(send):
    send({"hook_event_name": "PostToolUse", "session_id": "s", "cwd": "/repo", "tool_name": "Agent"})
    send({"hook_event_name": "SubagentStart", "session_id": "s", "cwd": "/repo", "agent_id": "a1"})
'''

HAND_BUILT_KEYWORDS = '''
def start_event():
    return dict(hook_event_name="SubagentStart", session_id="s", cwd="/repo", agent_id="a1")
'''

FROM_THE_MODEL = '''
def send_events(send, model):
    for event in model.nested_dispatch("s", "/repo", ("p1", "ticket-orchestrator"), ("a1", "implementer"), "Ledger: x"):
        send(event)
    if event["hook_event_name"] == "PostToolUse":
        send(event)
'''


def test_lint_flags_a_hand_built_hook_input_with_valid_event_names(hand_built):
    lines = hand_built(HAND_BUILT_DICTS)

    assert lines == [3, 4]


def test_lint_flags_a_hand_built_hook_input_given_as_keywords(hand_built):
    lines = hand_built(HAND_BUILT_KEYWORDS)

    assert lines == [3]


def test_lint_passes_a_hook_input_taken_from_the_model(hand_built):
    lines = hand_built(FROM_THE_MODEL)

    assert lines == []


def test_no_hook_test_builds_a_hook_input_itself(hand_built, python_sources):
    offenders = [
        (relative, line)
        for relative in python_sources
        for line in hand_built((REPO / relative).read_text(encoding="utf-8"))
    ]

    assert offenders == []
