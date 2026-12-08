"""The shared event model holds the event orders the harness really produces.

Spec dispatch-binding-and-test-edits, Behaviour 19: the model holds at least a main-thread
background dispatch (the dispatch-returned event lands before the child's first tool call), a
nested dispatch made by a subagent (a start event, the child's tool calls, and the
dispatch-returned event only once the child ends), and a turn ending while the agent waits on a
background shell (a stop event fires at that turn end, before the agent's work is done). Ticket
DBT-01, criterion 7.

Each test reads one scenario as the list of (event name, tool name) pairs it yields, in order.
"""

SESSION = "event-model-session"
CWD = "/repo"
ORCHESTRATOR = ("aorch188", "ticket-orchestrator")
IMPLEMENTER = ("aimpl188", "implementer")


def _shape(events):
    return [(event["hook_event_name"], event.get("tool_name"), event.get("agent_id")) for event in events]


def test_main_thread_background_dispatch_returns_before_the_childs_first_tool_call(event_model):
    child_call = event_model.tool_call(
        SESSION, CWD, "Write", {"file_path": "/repo/a.py", "content": "x\n"}, agent_id="aimpl188", agent_type="implementer"
    )

    events = event_model.main_thread_background_dispatch(SESSION, CWD, IMPLEMENTER, "Ledger: x", [child_call])

    assert _shape(events) == [
        ("SubagentStart", None, "aimpl188"),
        ("PostToolUse", "Agent", None),
        ("PreToolUse", "Write", "aimpl188"),
    ]


def test_nested_dispatch_returns_only_after_the_child_ends(event_model):
    child_call = event_model.tool_call(
        SESSION, CWD, "Write", {"file_path": "/repo/a.py", "content": "x\n"}, agent_id="aimpl188", agent_type="implementer"
    )

    events = event_model.nested_dispatch(SESSION, CWD, ORCHESTRATOR, IMPLEMENTER, "Ledger: x", [child_call])

    assert _shape(events) == [
        ("SubagentStart", None, "aimpl188"),
        ("PreToolUse", "Write", "aimpl188"),
        ("SubagentStop", None, "aimpl188"),
        ("PostToolUse", "Agent", "aorch188"),
    ]


def test_turn_ending_on_a_background_shell_stops_with_the_task_pending(event_model):
    events = event_model.turn_end_on_background_shell(SESSION, CWD, IMPLEMENTER, "pytest -q", "bg-task-1")

    assert [(event["hook_event_name"], event.get("background_tasks")) for event in events] == [
        ("PostToolUse", None),
        ("SubagentStop", ["bg-task-1"]),
    ]
