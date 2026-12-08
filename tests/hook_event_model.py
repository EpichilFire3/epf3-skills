"""The one shared model of the hook inputs Claude Code sends and of the orders it sends them in.

Spec dispatch-binding-and-test-edits, Behaviour 19 to 21; ticket DBT-01. Every test that feeds a
hook script takes its hook inputs from here. A hook input (any object carrying `hook_event_name`)
built anywhere else under tests/ fails tests/hook_inputs/test_hook_inputs_come_from_the_model.py.

Loaded by path, the way the conftests load each other; pytest does not collect it.

The event orders the harness produces (Behaviour 19):

- main_thread_background_dispatch: SubagentStart for the child, then the PostToolUse of the main
  thread's Agent call (a background dispatch returns at launch), then the child's tool calls.
- nested_dispatch: a dispatch made by a subagent. SubagentStart for the child, the child's tool
  calls, SubagentStop when the child ends, and only then the PostToolUse of the parent's Agent call.
- turn_end_on_background_shell: the agent's Bash call run in the background, then a SubagentStop
  at that turn end with the task still pending, before the agent's work is done.
"""


def hook_input(event, session, folder, **fields):
    """One hook input of `event` as Claude Code sends it, in session `session` with the shell in
    `folder`. The one place a hook input is built; `fields` may override session_id and cwd."""
    return {"hook_event_name": event, "session_id": session, "cwd": str(folder), **fields}


def subagent_start(session_id, cwd, agent_id, agent_type, **fields):
    """SubagentStart: the harness started agent `agent_id`."""
    return hook_input("SubagentStart", session_id, cwd, agent_id=agent_id, agent_type=agent_type, **fields)


def subagent_stop(session_id, cwd, agent_id, agent_type, **fields):
    """SubagentStop: agent `agent_id` ended a turn."""
    return hook_input("SubagentStop", session_id, cwd, agent_id=agent_id, agent_type=agent_type, **fields)


def tool_call(session_id, cwd, tool_name, tool_input, **fields):
    """PreToolUse: a tool call about to run; an agent's call carries its agent_id and agent_type."""
    return hook_input("PreToolUse", session_id, cwd, tool_name=tool_name, tool_input=tool_input, **fields)


def tool_returned(session_id, cwd, tool_name, tool_input, tool_response, **fields):
    """PostToolUse: a tool call that returned `tool_response`."""
    return hook_input(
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
    return hook_input("SessionStart", session_id, cwd, source=source, **fields)


def prompt_submitted(session_id, cwd, prompt, **fields):
    """UserPromptSubmit: the user submitted `prompt`."""
    return hook_input("UserPromptSubmit", session_id, cwd, prompt=prompt, **fields)


def _agent_call(child, prompt, background):
    agent_id, agent_type = child
    tool_input = {"subagent_type": agent_type, "description": f"{agent_type} {agent_id}", "prompt": prompt}
    tool_input.update({True: {"run_in_background": True}, False: {}}[background])
    return tool_input


def main_thread_background_dispatch(session_id, cwd, child, prompt, child_calls=()):
    """The main thread dispatches `child` (agent_id, agent_type) in the background: the returned
    event lands before the child's first tool call."""
    agent_id, agent_type = child
    return [
        subagent_start(session_id, cwd, agent_id, agent_type),
        tool_returned(session_id, cwd, "Agent", _agent_call(child, prompt, True), {"agentId": agent_id}),
        *child_calls,
    ]


def nested_dispatch(session_id, cwd, parent, child, prompt, child_calls=(), last_message="Done."):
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
            last_assistant_message=last_message,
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


def turn_end_on_background_shell(session_id, cwd, agent, command, task_id, last_message="Waiting on the run."):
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
            last_assistant_message=last_message,
            background_tasks=[task_id],
            session_crons=[],
        ),
    ]
