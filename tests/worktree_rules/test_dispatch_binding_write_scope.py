"""The dispatch binding alone decides an implementer's write scope; the shell's folder never does.

Spec dispatch-binding-and-test-edits, Behaviour 1 to 9 and 29, Failure 23 to 26, and the data flow
"An implementer's file write"; ticket DBT-01, criteria 1 to 6.

The seam is skills/implement-tests/hooks/guard-implementer-tests.py, a PreToolUse hook, run with
the hook JSON on stdin and the shell's folder as cwd. A deny is a JSON object on stdout; an allow
prints nothing (worktree_rules conftest). The dispatch journal is written by journal.py in hook
mode, fed the events of the shared event model (tests/hook_event_model.py).

The world: a main checkout with worktree fix-143-a on branch fix/143-a and worktree fix-146-b on
branch fix/146-b, ledgers 143.md and 146.md in the implement working folder whose headers name
those branches, ledger 147.md naming a branch no worktree holds, and ledger 148.md naming no
branch. A ticket orchestrator was dispatched from the main thread and itself dispatched
implementers A (143), B (146), C (147) and D (148): a nested dispatch, so only their start events
are journaled while they run, and each binding comes from its transcript. The transcript of an
agent is <dir of transcript_path>/<session_id>/subagents/agent-<agent_id>.jsonl, the location
Claude Code documents (ledger, Rulings), and its first line is the user message carrying the
dispatch prompt "Ledger: <absolute ledger>".
"""

import gzip
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

REPO = Path(__file__).resolve().parents[2]
IMPLEMENTER_GUARD = REPO / "skills" / "implement-tests" / "hooks" / "guard-implementer-tests.py"
JOURNAL_HOOK = REPO / "skills" / "recover" / "hooks" / "journal.py"

SESSION_ID = "dispatch-binding-test-session"
ORCHESTRATOR = ("aorch188", "ticket-orchestrator")
ORCHESTRATOR_PROMPT = "Ticket: #143\nRun the chain for this ticket to ship ready."
IMPLEMENTER_A = "aimpl143"
IMPLEMENTER_B = "aimpl146"
IMPLEMENTER_C = "aimpl147"
IMPLEMENTER_D = "aimpl148"
HAND_DISPATCHED = "aimplhand"
HAND_PROMPT = "Fix the typo in src/app.py."

ALLOWED = (0, "allow")
REFUSED = (0, "deny")


def _load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


model = _load(REPO / "tests" / "hook_event_model.py", "dispatch_binding_event_model")


def _ledger(directory, ticket, branch_line):
    path = directory / f"{ticket}.md"
    path.write_text(
        f"# implement #{ticket}\n\nStatus: in progress\nTicket: #{ticket}\n{branch_line}", encoding="utf-8"
    )
    return path


def ledger_prompt(ledger, ticket):
    """The implementer's dispatch prompt, naming its ledger by absolute path."""
    return f"Ledger: {ledger}\nImplement ticket {ticket}."


def agent_transcript(world, agent_id):
    """Where Claude Code keeps a subagent's transcript, beside the session's transcript."""
    return world.projects / SESSION_ID / "subagents" / f"agent-{agent_id}.jsonl"


def _transcript_text(agent_id, prompt, later):
    first = {"type": "user", "isSidechain": True, "agentId": agent_id, "message": {"role": "user", "content": prompt}}
    rest = [
        {
            "type": "assistant",
            "isSidechain": True,
            "agentId": agent_id,
            "message": {"role": "assistant", "content": [{"type": "text", "text": text}]},
        }
        for text in later
    ]
    return "".join(json.dumps(entry) + "\n" for entry in [first, *rest])


def write_transcript(world, agent_id, prompt, later=()):
    """The agent's transcript: the dispatch prompt first, then `later` messages of the agent."""
    path = agent_transcript(world, agent_id)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(_transcript_text(agent_id, prompt, later), encoding="utf-8")
    return path


def write_compressed_transcript(world, agent_id, prompt):
    """The agent's transcript gzip-compressed: its raw bytes no longer hold the ledger line."""
    path = agent_transcript(world, agent_id)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(gzip.compress(_transcript_text(agent_id, prompt, ()).encode("utf-8")))
    return path


def journal(world, events):
    """Feed hook events to journal.py in hook mode, from the main checkout, in order."""
    env = dict(os.environ)
    env["CLAUDE_PROJECT_DIR"] = str(world.main)
    env.pop("CLAUDE_PID", None)
    for event in events:
        subprocess.run(
            [sys.executable, str(JOURNAL_HOOK)],
            input=json.dumps(event),
            cwd=str(world.main),
            env=env,
            capture_output=True,
            text=True,
            check=False,
            timeout=60,
        )


def _tool_input(tool_name, target):
    shapes = {
        "Write": lambda: {"file_path": str(target), "content": "written under test\n"},
        "Edit": lambda: {"file_path": str(target), "old_string": "VALUE = 1", "new_string": "VALUE = 2"},
        "Bash": lambda: {"command": str(target), "description": "shell call under test"},
    }
    return shapes[tool_name]()


@pytest.fixture
def write_as(hook_env):
    """Run the implementer guard on one tool call by implementer `agent_id`, the main thread's shell
    in `shell`, in a session whose project is the main checkout; returns the finished process."""

    def write(world, agent_id, target, shell, tool_name="Write", script=IMPLEMENTER_GUARD):
        event = model.tool_call(
            SESSION_ID,
            shell,
            tool_name,
            _tool_input(tool_name, target),
            agent_id=agent_id,
            agent_type="implementer",
            transcript_path=str(world.transcript_path),
        )
        env = dict(os.environ)
        env["CLAUDE_PROJECT_DIR"] = str(world.main)
        return subprocess.run(
            [sys.executable, str(script)],
            input=json.dumps(event),
            cwd=str(shell),
            env=env,
            capture_output=True,
            text=True,
            check=False,
            timeout=60,
        )

    return write


@pytest.fixture
def binding_world(tmp_path, main_checkout, add_worktree, paths_module):
    """Worktrees fix-143-a and fix-146-b, ledgers 143 to 148 in the implement working folder, the
    session's transcript under a Claude projects folder, and a folder outside every checkout."""
    main = main_checkout
    w143 = add_worktree(main, "fix-143-a", "fix/143-a")
    w146 = add_worktree(main, "fix-146-b", "fix/146-b")
    implement_dir = Path(paths_module.get_work_dir(str(main), "implement"))
    implement_dir.mkdir(parents=True)
    projects = tmp_path / "claude-projects" / "-main-checkout"
    projects.mkdir(parents=True)
    transcript_path = projects / f"{SESSION_ID}.jsonl"
    transcript_path.write_text(json.dumps({"type": "user", "message": {"role": "user", "content": "go"}}) + "\n")
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    return SimpleNamespace(
        main=main,
        w143=w143,
        w146=w146,
        implement_dir=implement_dir,
        ledger143=_ledger(implement_dir, "143", "Branch: fix/143-a\n"),
        ledger146=_ledger(implement_dir, "146", "Branch: fix/146-b\n"),
        ledger147=_ledger(implement_dir, "147", "Branch: fix/147-gone\n"),
        ledger148=_ledger(implement_dir, "148", ""),
        sidecar143=implement_dir / "143.workers",
        sidecar146=implement_dir / "146.workers",
        projects=projects,
        transcript_path=transcript_path,
        elsewhere=elsewhere,
    )


@pytest.fixture
def orchestrated(binding_world):
    """The ticket orchestrator, dispatched from the main thread, has dispatched implementers A, B, C
    and D (nested dispatches, only their start events journaled), each with its transcript; and an
    implementer was dispatched by hand from the main thread with a prompt naming no ledger."""
    world = binding_world
    journal(world, model.main_thread_dispatch(SESSION_ID, world.main, ORCHESTRATOR, ORCHESTRATOR_PROMPT))
    journal(world, model.main_thread_dispatch(SESSION_ID, world.main, (HAND_DISPATCHED, "implementer"), HAND_PROMPT))
    for agent_id in (IMPLEMENTER_A, IMPLEMENTER_B, IMPLEMENTER_C, IMPLEMENTER_D):
        # A nested dispatch that has not ended: its start event is the order's first event, and the
        # returned event lands only once the child ends.
        nested = model.nested_dispatch(
            SESSION_ID, world.main, ORCHESTRATOR, (agent_id, "implementer"), "Implement the ticket."
        )
        journal(world, nested[:1])
    write_transcript(world, IMPLEMENTER_A, ledger_prompt(world.ledger143, 143))
    write_transcript(world, IMPLEMENTER_B, ledger_prompt(world.ledger146, 146))
    write_transcript(world, IMPLEMENTER_C, ledger_prompt(world.ledger147, 147))
    write_transcript(world, IMPLEMENTER_D, ledger_prompt(world.ledger148, 148))
    return world


# Behaviour 1: B's own scope, written while the main thread's shell sits in ticket 143's worktree.
OWN_SCOPE = {
    "own-worktree-source": lambda world: world.w146 / "src" / "app.py",
    "own-ledger": lambda world: world.ledger146,
    "own-sidecar": lambda world: world.sidecar146,
}


@pytest.mark.parametrize("case", sorted(OWN_SCOPE), ids=sorted(OWN_SCOPE))
def test_transcript_bound_implementer_writes_its_own_scope_while_the_shell_sits_in_another_worktree(
    write_as, verdict, orchestrated, case
):
    world = orchestrated

    result = write_as(world, IMPLEMENTER_B, OWN_SCOPE[case](world), world.w143)

    assert verdict(result) == ALLOWED


def test_implementer_write_in_another_tickets_worktree_is_denied_naming_the_path(
    write_as, verdict, refusal_reason, orchestrated
):
    world = orchestrated
    path = str(world.w146 / "src" / "app.py")

    result = write_as(world, IMPLEMENTER_A, path, world.w143)

    assert (verdict(result), path in refusal_reason(result)) == (REFUSED, True)


# Behaviour 2 (another ticket's worktree, ledger, sidecar) and Behaviour 3 (no other path), the
# main thread's shell in the main checkout.
OUTSIDE_FROM_MAIN = {
    "other-worktree": ("Edit", lambda world: world.w143 / "src" / "app.py"),
    "other-ledger": ("Write", lambda world: world.ledger143),
    "other-sidecar": ("Write", lambda world: world.sidecar143),
    "main-checkout-source": ("Write", lambda world: world.main / "src" / "app.py"),
    "outside-every-checkout": ("Write", lambda world: world.elsewhere / "notes.txt"),
}


@pytest.mark.parametrize("case", sorted(OUTSIDE_FROM_MAIN), ids=sorted(OUTSIDE_FROM_MAIN))
def test_implementer_write_outside_its_scope_from_the_main_checkout_is_denied_naming_the_path(
    write_as, verdict, refusal_reason, orchestrated, case
):
    world = orchestrated
    tool_name, target = OUTSIDE_FROM_MAIN[case]
    path = str(target(world))

    result = write_as(world, IMPLEMENTER_B, path, world.main, tool_name)

    assert (verdict(result), path in refusal_reason(result)) == (REFUSED, True)


@pytest.fixture
def returned_world(binding_world):
    """B dispatched from the main thread in the background, its returned line naming ledger 146
    journaled before its first write, while its transcript names ledger 143."""
    world = binding_world
    journal(
        world,
        model.main_thread_dispatch(
            SESSION_ID, world.main, (IMPLEMENTER_B, "implementer"), ledger_prompt(world.ledger146, 146)
        ),
    )
    write_transcript(world, IMPLEMENTER_B, ledger_prompt(world.ledger143, 143))
    return world


def test_implementer_bound_by_its_returned_dispatch_line_ignores_its_transcript(write_as, verdict, returned_world):
    world = returned_world

    result = write_as(world, IMPLEMENTER_B, world.w146 / "src" / "app.py", world.main)

    assert verdict(result) == ALLOWED


def test_transcript_binding_still_allows_own_worktree_after_the_transcript_is_gone(write_as, verdict, orchestrated):
    world = orchestrated
    write_as(world, IMPLEMENTER_B, world.w146 / "src" / "app.py", world.w143)
    agent_transcript(world, IMPLEMENTER_B).unlink()

    result = write_as(world, IMPLEMENTER_B, world.w146 / "src" / "other.py", world.w143)

    assert verdict(result) == ALLOWED


def test_transcript_binding_still_denies_another_worktree_after_the_transcript_is_gone(
    write_as, verdict, orchestrated
):
    world = orchestrated
    write_as(world, IMPLEMENTER_B, world.w146 / "src" / "app.py", world.w143)
    agent_transcript(world, IMPLEMENTER_B).unlink()

    result = write_as(world, IMPLEMENTER_B, world.w143 / "src" / "app.py", world.w143)

    assert verdict(result) == REFUSED


def test_implementer_resuming_after_a_turn_end_on_a_background_shell_keeps_its_binding(
    write_as, verdict, orchestrated
):
    world = orchestrated
    write_as(world, IMPLEMENTER_B, world.w146 / "src" / "app.py", world.w143)
    journal(
        world,
        model.background_shell_stop(
            SESSION_ID, world.w146, (IMPLEMENTER_B, "implementer"), "pytest -q", "bg-task-146"
        ),
    )
    agent_transcript(world, IMPLEMENTER_B).unlink()

    result = write_as(world, IMPLEMENTER_B, world.w146 / "src" / "other.py", world.w143)

    assert verdict(result) == ALLOWED


@pytest.fixture
def quoting_world(orchestrated):
    """B's transcript: its dispatch prompt names ledger 146; later, a file it read and a message it
    wrote quote ledger 143."""
    world = orchestrated
    write_transcript(
        world,
        IMPLEMENTER_B,
        ledger_prompt(world.ledger146, 146),
        later=[
            f"I read the other ticket's notes:\n{ledger_prompt(world.ledger143, 143)}",
            f"Ledger: {world.ledger143}",
        ],
    )
    return world


def test_transcript_binding_is_the_dispatch_prompts_ledger_not_a_later_quote(write_as, verdict, quoting_world):
    world = quoting_world

    result = write_as(world, IMPLEMENTER_B, world.w146 / "src" / "app.py", world.main)

    assert verdict(result) == ALLOWED


def test_later_quote_of_another_ledger_in_the_transcript_grants_no_scope(write_as, verdict, quoting_world):
    world = quoting_world

    result = write_as(world, IMPLEMENTER_B, world.w143 / "src" / "app.py", world.main)

    assert verdict(result) == REFUSED


def test_bound_implementer_write_to_a_test_path_in_its_worktree_is_denied(write_as, verdict, orchestrated):
    world = orchestrated

    result = write_as(world, IMPLEMENTER_B, world.w146 / "tests" / "test_app.py", world.main)

    assert verdict(result) == REFUSED


# Failure 23 and 24: the hand-dispatched implementer has no binding (its returned line names no
# ledger), for each state of its transcript. The compressed one names ledger 143, which would bind
# it to the shell's ticket if its raw text held the line.
UNBOUND = {
    "no-transcript": lambda world: None,
    "prompt-names-no-ledger": lambda world: write_transcript(world, HAND_DISPATCHED, HAND_PROMPT),
    "transcript-is-a-directory": lambda world: agent_transcript(world, HAND_DISPATCHED).mkdir(parents=True),
    "transcript-compressed": lambda world: write_compressed_transcript(
        world, HAND_DISPATCHED, ledger_prompt(world.ledger143, 143)
    ),
}


@pytest.mark.parametrize("case", sorted(UNBOUND), ids=sorted(UNBOUND))
def test_unbound_implementer_write_inside_the_shells_worktree_is_denied(write_as, verdict, orchestrated, case):
    world = orchestrated
    UNBOUND[case](world)

    result = write_as(world, HAND_DISPATCHED, world.w143 / "src" / "app.py", world.w143)

    assert verdict(result) == REFUSED


UNBOUND_TARGETS = {
    "shell-worktree-source": lambda world: world.w143 / "src" / "app.py",
    "shell-ticket-ledger": lambda world: world.ledger143,
    "shell-ticket-sidecar": lambda world: world.sidecar143,
}


@pytest.mark.parametrize("case", sorted(UNBOUND_TARGETS), ids=sorted(UNBOUND_TARGETS))
def test_unbound_implementer_every_write_is_denied(write_as, verdict, orchestrated, case):
    world = orchestrated
    write_transcript(world, HAND_DISPATCHED, HAND_PROMPT)

    result = write_as(world, HAND_DISPATCHED, UNBOUND_TARGETS[case](world), world.w143)

    assert verdict(result) == REFUSED


def test_unbound_implementer_deny_reason_names_the_fix(write_as, refusal_reason, orchestrated):
    world = orchestrated
    write_transcript(world, HAND_DISPATCHED, HAND_PROMPT)

    reason = refusal_reason(write_as(world, HAND_DISPATCHED, world.w143 / "src" / "app.py", world.w143))

    assert (
        bool(re.search(r"no dispatch", reason, re.IGNORECASE)),
        "/implement" in reason,
        "setup-skills" in reason,
    ) == (True, True, True)


# Failure 25: C's ledger names a branch no worktree holds; D's ledger names no branch.
NO_WORKTREE_OWN_FILES = {
    "gone-branch-ledger": (IMPLEMENTER_C, lambda world: world.ledger147),
    "gone-branch-sidecar": (IMPLEMENTER_C, lambda world: world.implement_dir / "147.workers"),
    "no-branch-ledger": (IMPLEMENTER_D, lambda world: world.ledger148),
    "no-branch-sidecar": (IMPLEMENTER_D, lambda world: world.implement_dir / "148.workers"),
}


@pytest.mark.parametrize("case", sorted(NO_WORKTREE_OWN_FILES), ids=sorted(NO_WORKTREE_OWN_FILES))
def test_binding_without_a_worktree_leaves_ledger_and_sidecar_writable(write_as, verdict, orchestrated, case):
    world = orchestrated
    agent_id, target = NO_WORKTREE_OWN_FILES[case]

    result = write_as(world, agent_id, target(world), world.w143)

    assert verdict(result) == ALLOWED


@pytest.mark.parametrize("agent_id", [IMPLEMENTER_C, IMPLEMENTER_D], ids=["gone-branch", "no-branch"])
def test_binding_without_a_worktree_denies_other_writes_saying_no_worktree_was_found(
    write_as, verdict, refusal_reason, orchestrated, agent_id
):
    world = orchestrated

    result = write_as(world, agent_id, world.w143 / "src" / "app.py", world.w143)

    assert (verdict(result), bool(re.search(r"no worktree", refusal_reason(result), re.IGNORECASE))) == (
        REFUSED,
        True,
    )


# Behaviour 9: one case per kind of deny the guard gives.
DENIES = {
    "out-of-scope": (IMPLEMENTER_B, lambda world: world.w143 / "src" / "app.py", lambda world: world.main),
    "no-binding": (HAND_DISPATCHED, lambda world: world.w143 / "src" / "app.py", lambda world: world.w143),
    "no-worktree": (IMPLEMENTER_C, lambda world: world.w143 / "src" / "app.py", lambda world: world.main),
    "test-path": (IMPLEMENTER_B, lambda world: world.w146 / "tests" / "test_app.py", lambda world: world.main),
}


@pytest.mark.parametrize("case", sorted(DENIES), ids=sorted(DENIES))
def test_every_deny_reason_names_the_path_and_says_the_implementer_reports_blocked(
    write_as, refusal_reason, orchestrated, case
):
    world = orchestrated
    agent_id, target, shell = DENIES[case]
    path = str(target(world))

    reason = refusal_reason(write_as(world, agent_id, path, shell(world)))

    assert (path in reason, bool(re.search(r"\bblocked\b", reason, re.IGNORECASE))) == (True, True)


def test_guard_that_cannot_load_its_dependencies_refuses_the_call(write_as, verdict, returned_world, tmp_path):
    world = returned_world
    lone = tmp_path / "lone" / "skills" / "implement-tests" / "hooks" / IMPLEMENTER_GUARD.name
    lone.parent.mkdir(parents=True)
    shutil.copy(IMPLEMENTER_GUARD, lone)

    result = write_as(world, IMPLEMENTER_B, world.w146 / "src" / "app.py", world.main, script=lone)

    # Either refusal form of a PreToolUse hook: a deny object, or exit 2 with nothing on stdout.
    assert verdict(result) in [REFUSED, (2, "allow")]


def test_guard_lets_an_unbound_implementers_shell_call_through(write_as, verdict, orchestrated):
    world = orchestrated

    result = write_as(world, HAND_DISPATCHED, f"echo note > {world.w143}/notes.txt", world.w143, "Bash")

    assert verdict(result) == ALLOWED


# Technical constraint "Only the dispatch prompt's ledger line binds. Rules out a later quotation of
# another ledger in the transcript changing the binding", with Failure 23 and 24: the hand-dispatched
# implementer's prompt names no ledger, and later entries of its transcript name ticket 146's.
def _later_entries(ledger):
    quoted = {
        "type": "assistant",
        "isSidechain": True,
        "message": {"role": "assistant", "content": [{"type": "text", "text": f"Ledger: {ledger}\nFound it."}]},
    }
    read = {
        "type": "assistant",
        "isSidechain": True,
        "message": {
            "role": "assistant",
            "content": [{"type": "tool_use", "name": "Read", "input": {"file_path": str(ledger)}}],
        },
    }
    return {"quoted-message": [quoted], "read-tool-use": [read], "both": [quoted, read]}


def write_prompt_without_ledger_then(world, case):
    """The hand-dispatched implementer's transcript: a prompt naming no ledger, then entries naming
    ledger 146 (`case`: a quoted message, a Read tool_use input, or both)."""
    first = {
        "type": "user",
        "isSidechain": True,
        "agentId": HAND_DISPATCHED,
        "message": {"role": "user", "content": HAND_PROMPT},
    }
    path = agent_transcript(world, HAND_DISPATCHED)
    path.parent.mkdir(parents=True, exist_ok=True)
    entries = [first, *_later_entries(world.ledger146)[case]]
    path.write_text("".join(json.dumps(entry) + "\n" for entry in entries), encoding="utf-8")
    return path


LATER_ENTRY_CASES = ["quoted-message", "read-tool-use", "both"]


@pytest.mark.parametrize("case", LATER_ENTRY_CASES, ids=LATER_ENTRY_CASES)
def test_later_ledger_in_the_transcript_does_not_bind_an_implementer_whose_prompt_names_none(
    write_as, verdict, refusal_reason, orchestrated, case
):
    world = orchestrated
    write_prompt_without_ledger_then(world, case)

    result = write_as(world, HAND_DISPATCHED, world.w143 / "src" / "app.py", world.w143)

    assert (verdict(result), bool(re.search(r"no dispatch", refusal_reason(result), re.IGNORECASE))) == (
        REFUSED,
        True,
    )


@pytest.mark.parametrize("case", LATER_ENTRY_CASES, ids=LATER_ENTRY_CASES)
def test_no_binding_is_recorded_from_a_later_ledger_in_the_transcript(
    write_as, verdict, orchestrated, paths_module, case
):
    world = orchestrated
    write_prompt_without_ledger_then(world, case)
    write_as(world, HAND_DISPATCHED, world.w143 / "src" / "app.py", world.w143)
    agent_transcript(world, HAND_DISPATCHED).unlink()

    result = write_as(world, HAND_DISPATCHED, world.w146 / "src" / "app.py", world.w143)

    journal_file = Path(paths_module.get_work_dir(str(world.main), "dispatch")) / f"{SESSION_ID}.jsonl"
    assert (verdict(result), "146.md" in journal_file.read_text(encoding="utf-8")) == (REFUSED, False)


# Behaviour 1: "The shell's folder never decides it." The hook input's cwd is a folder outside every
# checkout, or inside a different repo; the session's project is the main checkout.
SHELL_FOLDERS = ["outside-every-checkout", "another-repo"]


@pytest.fixture
def shell_folders(binding_world, make_main):
    """The folders the main thread's shell may sit in, apart from the checkouts of the project."""
    return {"outside-every-checkout": binding_world.elsewhere, "another-repo": make_main("another-repo")}


@pytest.mark.parametrize("shell", SHELL_FOLDERS, ids=SHELL_FOLDERS)
@pytest.mark.parametrize("case", sorted(OWN_SCOPE), ids=sorted(OWN_SCOPE))
def test_transcript_bound_implementer_writes_its_own_scope_whatever_folder_the_shell_sits_in(
    write_as, verdict, orchestrated, shell_folders, shell, case
):
    world = orchestrated

    result = write_as(world, IMPLEMENTER_B, OWN_SCOPE[case](world), shell_folders[shell])

    assert verdict(result) == ALLOWED


@pytest.mark.parametrize("shell", SHELL_FOLDERS, ids=SHELL_FOLDERS)
def test_journal_bound_implementer_writes_its_worktree_whatever_folder_the_shell_sits_in(
    write_as, verdict, returned_world, shell_folders, shell
):
    world = returned_world

    result = write_as(world, IMPLEMENTER_B, world.w146 / "src" / "app.py", shell_folders[shell])

    assert verdict(result) == ALLOWED


@pytest.mark.parametrize("shell", SHELL_FOLDERS, ids=SHELL_FOLDERS)
def test_implementer_write_in_another_tickets_worktree_is_denied_whatever_folder_the_shell_sits_in(
    write_as, verdict, refusal_reason, orchestrated, shell_folders, shell
):
    world = orchestrated
    path = str(world.w143 / "src" / "app.py")

    result = write_as(world, IMPLEMENTER_B, path, shell_folders[shell])

    assert (verdict(result), path in refusal_reason(result)) == (REFUSED, True)
