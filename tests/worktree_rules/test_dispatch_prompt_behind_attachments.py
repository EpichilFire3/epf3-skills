"""The implementer's write guard finds the dispatch prompt behind the entries the harness puts first.

Ticket 223, criteria 1, 3 and 4: Claude Code 2.1.357 writes attachment entries ahead of the dispatch
prompt in a subagent's transcript. "The guard finds the dispatch prompt wherever the transcript puts
it. A ledger the agent reads or quotes later still never binds it."

The seam is skills/implement-tests/hooks/guard-implementer-tests.py, a PreToolUse hook, run with the
hook JSON on stdin. The world (worktrees fix-143-a and fix-146-b, their ledgers, a ticket
orchestrator that dispatched implementer B with ledger 146, and an implementer dispatched by hand
with a prompt naming no ledger) is that of test_dispatch_binding_write_scope.py, loaded by path;
its transcripts open with the prompt, which covers criterion 2.
"""

import importlib.util
import json
from pathlib import Path

import pytest


def _load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


scope = _load(Path(__file__).with_name("test_dispatch_binding_write_scope.py"), "prompt_position_binding_world")

# The sibling's fixtures, re-exported for this file.
write_as = scope.write_as
binding_world = scope.binding_world
orchestrated = scope.orchestrated

ALLOWED = (0, "allow")
REFUSED = (0, "deny")

BOUND = scope.IMPLEMENTER_B
UNBOUND = scope.HAND_DISPATCHED


def attachment(kind, text):
    return {"type": "attachment", "isSidechain": True, "attachment": {"type": kind, "prompt": text}}


def user(content, **fields):
    return {"type": "user", "isSidechain": True, "message": {"role": "user", "content": content}, **fields}


def assistant(text):
    return {
        "type": "assistant",
        "isSidechain": True,
        "message": {"role": "assistant", "content": [{"type": "text", "text": text}]},
    }


def write_entries(world, agent_id, entries):
    """The agent's transcript, one JSON object per line, in the order given."""
    path = scope.agent_transcript(world, agent_id)
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = [json.dumps({**entry, "agentId": agent_id}) + "\n" for entry in entries]
    path.write_text("".join(lines), encoding="utf-8")


QUEUED = attachment("queued_command", "A note from the harness.")
ENVIRONMENT = attachment("environment", "Linux")
META = user("Context written by the harness.", isMeta=True)

# What stands ahead of the prompt, and the tool that writes.
AHEAD_OF_THE_PROMPT = {
    "one-attachment-write": ([QUEUED], "Write"),
    "one-attachment-edit": ([QUEUED], "Edit"),
    "several-attachments-write": ([QUEUED, QUEUED, ENVIRONMENT], "Write"),
    "attachment-then-meta-entry-write": ([QUEUED, META], "Write"),
}


@pytest.mark.parametrize("case", sorted(AHEAD_OF_THE_PROMPT), ids=sorted(AHEAD_OF_THE_PROMPT))
def test_implementer_whose_prompt_follows_other_entries_writes_in_its_worktree(write_as, verdict, orchestrated, case):
    world = orchestrated
    ahead, tool_name = AHEAD_OF_THE_PROMPT[case]
    write_entries(world, BOUND, [*ahead, user(scope.ledger_prompt(world.ledger146, 146)), META, ENVIRONMENT])

    result = write_as(world, BOUND, world.w146 / "src" / "app.py", world.main, tool_name)

    assert verdict(result) == ALLOWED


def test_ledger_in_an_attachment_ahead_of_the_prompt_does_not_replace_the_prompts_ledger(
    write_as, verdict, orchestrated
):
    world = orchestrated
    other = attachment("queued_command", scope.ledger_prompt(world.ledger143, 143))
    write_entries(world, BOUND, [other, user(scope.ledger_prompt(world.ledger146, 146))])

    result = write_as(world, BOUND, world.w146 / "src" / "app.py", world.main)

    assert verdict(result) == ALLOWED


# An entry after the prompt that names ledger 146. The write goes to ticket 146's worktree, which
# only a binding taken from that entry would allow.
LATER_ENTRY = {
    "assistant-text": assistant,
    "tool-result": lambda text: user([{"type": "tool_result", "tool_use_id": "toolu_read", "content": text}]),
    "meta-entry": lambda text: user(text, isMeta=True),
    "attachment": lambda text: attachment("queued_command", text),
}


@pytest.mark.parametrize("case", sorted(LATER_ENTRY), ids=sorted(LATER_ENTRY))
def test_later_ledger_does_not_bind_an_implementer_whose_prompt_behind_attachments_names_none(
    write_as, verdict, orchestrated, case
):
    world = orchestrated
    later = LATER_ENTRY[case](scope.ledger_prompt(world.ledger146, 146))
    write_entries(world, UNBOUND, [QUEUED, user(scope.HAND_PROMPT), later])

    result = write_as(world, UNBOUND, world.w146 / "src" / "app.py", world.main)

    assert verdict(result) == REFUSED


def test_ledger_in_an_attachment_binds_no_implementer_without_a_prompt_entry(write_as, verdict, orchestrated):
    world = orchestrated
    write_entries(world, UNBOUND, [attachment("queued_command", scope.ledger_prompt(world.ledger146, 146))])

    result = write_as(world, UNBOUND, world.w146 / "src" / "app.py", world.main)

    assert verdict(result) == REFUSED


OUTSIDE_THE_ALLOWED_PATHS = {
    "other-worktree": lambda world: world.w143 / "src" / "app.py",
    "other-ledger": lambda world: world.ledger143,
    "other-sidecar": lambda world: world.sidecar143,
    "main-checkout-source": lambda world: world.main / "src" / "app.py",
    "outside-every-checkout": lambda world: world.elsewhere / "notes.txt",
    "test-path-in-own-worktree": lambda world: world.w146 / "tests" / "test_app.py",
}


@pytest.mark.parametrize("case", sorted(OUTSIDE_THE_ALLOWED_PATHS), ids=sorted(OUTSIDE_THE_ALLOWED_PATHS))
def test_implementer_whose_prompt_follows_attachments_is_denied_outside_its_allowed_paths(
    write_as, verdict, refusal_reason, orchestrated, case
):
    world = orchestrated
    write_entries(world, BOUND, [QUEUED, user(scope.ledger_prompt(world.ledger146, 146))])
    path = str(OUTSIDE_THE_ALLOWED_PATHS[case](world))

    result = write_as(world, BOUND, path, world.main)

    assert (verdict(result), path in refusal_reason(result)) == (REFUSED, True)
