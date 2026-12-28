"""The one shared model of the hook inputs Claude Code sends and of the orders it sends them in.

Spec dispatch-binding-and-test-edits, Behaviour 19 to 21; ticket DBT-01. Every test that feeds a
hook script takes its hook inputs from here. A hook input (any object carrying `hook_event_name`)
built anywhere else under tests/ fails tests/hook_inputs/test_hook_inputs_come_from_the_model.py.

Loaded by path, the way the conftests load each other; pytest does not collect it.

The event orders the harness produces (Behaviour 19) are exposed as scenario builders, each a list
of events in the order the harness sends them. No generic builder is public: a conftest cannot
sequence events of its own choosing, and a still-running child is a prefix of its scenario.

- main_thread_dispatch: SubagentStart for the child, then the PostToolUse of the main thread's
  Agent call (a background dispatch returns at launch), then the child's tool calls.
- nested_dispatch: a dispatch made by a subagent. SubagentStart for the child, the child's tool
  calls, SubagentStop when the child ends, and only then the PostToolUse of the parent's Agent call.
- background_shell_stop: the agent's Bash call run in the background, then a SubagentStop at that
  turn end with the task still pending, before the agent's work is done.

The single-event builders (tool_call, subagent_stop, session_start, prompt_submitted and the
others) make the one input a hook script is fed on its own: a guard's tool call, a session start,
a prompt.
"""


def _hook_input(event, session, folder, **fields):
    return {"hook_event_name": event, "session_id": session, "cwd": str(folder), **fields}


def subagent_start(session_id, cwd, agent_id, agent_type, **fields):
    """SubagentStart: the harness started agent `agent_id`."""
    return _hook_input("SubagentStart", session_id, cwd, agent_id=agent_id, agent_type=agent_type, **fields)


def subagent_stop(session_id, cwd, agent_id, agent_type, **fields):
    """SubagentStop: agent `agent_id` ended a turn."""
    return _hook_input("SubagentStop", session_id, cwd, agent_id=agent_id, agent_type=agent_type, **fields)


def tool_call(session_id, cwd, tool_name, tool_input, **fields):
    """PreToolUse: a tool call about to run; an agent's call carries its agent_id and agent_type."""
    return _hook_input("PreToolUse", session_id, cwd, tool_name=tool_name, tool_input=tool_input, **fields)


def tool_returned(session_id, cwd, tool_name, tool_input, tool_response, **fields):
    """PostToolUse: a tool call that returned `tool_response`."""
    return _hook_input(
        "PostToolUse",
        session_id,
        cwd,
        tool_name=tool_name,
        tool_input=tool_input,
        tool_response=tool_response,
        **fields,
    )


def session_start(session_id, cwd, source, **fields):
    """SessionStart from `source` (startup, resume, clear, compact)."""
    return _hook_input("SessionStart", session_id, cwd, source=source, **fields)


def prompt_submitted(session_id, cwd, prompt, **fields):
    """UserPromptSubmit: the user submitted `prompt`."""
    return _hook_input("UserPromptSubmit", session_id, cwd, prompt=prompt, **fields)


def permission_requested(session_id, cwd, tool_name, tool_input, **fields):
    """PermissionRequest: the user is asked to allow a tool call; an agent's carries its agent_id."""
    return _hook_input("PermissionRequest", session_id, cwd, tool_name=tool_name, tool_input=tool_input, **fields)


def tool_batch_returned(session_id, cwd, **fields):
    """PostToolBatch: the tool calls of one step have all returned."""
    return _hook_input("PostToolBatch", session_id, cwd, **fields)


def turn_ended(session_id, cwd, last_assistant_message, background_tasks=(), session_crons=(), **fields):
    """Stop: the main thread ended its turn with `last_assistant_message`."""
    return _hook_input(
        "Stop",
        session_id,
        cwd,
        last_assistant_message=last_assistant_message,
        background_tasks=list(background_tasks),
        session_crons=list(session_crons),
        **fields,
    )


def _agent_call(child, prompt, background):
    agent_id, agent_type = child
    tool_input = {"subagent_type": agent_type, "description": f"{agent_type} {agent_id}", "prompt": prompt}
    tool_input.update({True: {"run_in_background": True}, False: {}}[background])
    return tool_input


def main_thread_dispatch(session_id, cwd, child, prompt, child_calls=()):
    """The main thread dispatches `child` (agent_id, agent_type) in the background: the returned
    event lands before the child's first tool call."""
    agent_id, agent_type = child
    return [
        subagent_start(session_id, cwd, agent_id, agent_type),
        tool_returned(session_id, cwd, "Agent", _agent_call(child, prompt, True), {"agentId": agent_id}),
        *child_calls,
    ]


def nested_dispatch(session_id, cwd, parent, child, prompt, child_calls=()):
    """Subagent `parent` (agent_id, agent_type) dispatches `child`: start, the child's tool calls,
    the child's stop, and the returned event only once the child ends."""
    parent_id, parent_type = parent
    agent_id, agent_type = child
    return [
        subagent_start(session_id, cwd, agent_id, agent_type),
        *child_calls,
        subagent_stop(
            session_id,
            cwd,
            agent_id,
            agent_type,
            last_assistant_message="Done.",
            background_tasks=[],
            session_crons=[],
        ),
        tool_returned(
            session_id,
            cwd,
            "Agent",
            _agent_call(child, prompt, False),
            {"agentId": agent_id},
            agent_id=parent_id,
            agent_type=parent_type,
        ),
    ]


def background_shell_stop(session_id, cwd, agent, command, task_id):
    """Agent `agent` (agent_id, agent_type) starts `command` in the background and ends its turn
    waiting on it: the stop event fires with the task still pending."""
    agent_id, agent_type = agent
    return [
        tool_returned(
            session_id,
            cwd,
            "Bash",
            {"command": command, "run_in_background": True},
            {"backgroundTaskId": task_id},
            agent_id=agent_id,
            agent_type=agent_type,
        ),
        subagent_stop(
            session_id,
            cwd,
            agent_id,
            agent_type,
            last_assistant_message="Waiting on the run.",
            background_tasks=[task_id],
            session_crons=[],
        ),
    ]
