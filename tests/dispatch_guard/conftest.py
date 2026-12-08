"""Harness for the dispatch guard, skills/setup-skills/hooks/guard-dispatch.py.

Spec two-level-orchestration, Behaviour 18 to 22, Failure 29 and 36. The seam is the PreToolUse
hook: `python3 guard-dispatch.py` with the hook input JSON on stdin. It prints one JSON object
whose hookSpecificOutput.permissionDecision is "deny" to refuse, or nothing to allow, and exits 0
either way. The caller's level is the hook input's `agent_type`: absent on the main thread, the
caller's agent type inside a subagent.

Each test builds a temporary repo root where every existing check passes: the checkout's agent
definitions copied into .claude/agents (the pins), stand-ins for the guarded roles' hook scripts
under .claude/skills, and a trust record for the root in a temporary CLAUDE_CONFIG_DIR. HOME,
XDG_STATE_HOME and EPF3_CLEANROOM_HOME point at empty temporary folders, so no test reads or
writes the real ones. A test that wants one check to fail removes that one piece.
"""

import importlib.util
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]


def _load_event_model():
    """tests/hook_event_model.py, the shared model every hook input is taken from (spec
    dispatch-binding-and-test-edits, Behaviour 19 to 21), loaded by path."""
    spec = importlib.util.spec_from_file_location("dispatch_guard_event_model", REPO / "tests" / "hook_event_model.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


event_model = _load_event_model()
GUARD = REPO / "skills" / "setup-skills" / "hooks" / "guard-dispatch.py"
AGENTS = REPO / "agents"
SESSION_ID = "dispatch-guard-test-session"
TICKET = "128"

# Guarded role -> the hook scripts that must exist under <root>/.claude/skills (bundle).
GUARD_SCRIPTS = {
    "implementer": ("implement-tests/hooks/guard-implementer-tests.py",),
    "test-author": (
        "implement-tests/hooks/guard-test-author.py",
        "implement-tests/hooks/check-test-hygiene.py",
    ),
    "debugger": ("diagnose/hooks/check-debug-tags.py",),
}

# Ruling in the ledger: the ticket's pipeline ledgers, each an existing file under the root.
LEDGER_STAGES = ("implement", "implement-tests", "run-tests", "ship")

# Ticket #180 (ER-04) spec, Behaviour 1: the working root is `.epf3/` at the top of the main checkout, one
# working folder per skill, named without a leading dot.
WORKING_ROOT = ".epf3"


def _write_trust(config_dir, root, state):
    """Write <config_dir>/.claude.json for one trust state, or remove it for "no_config_file"."""
    record = config_dir / ".claude.json"
    records = {
        "accepted": {"projects": {str(root): {"hasTrustDialogAccepted": True}}},
        "declined": {"projects": {str(root): {"hasTrustDialogAccepted": False}}},
        "no_project_entry": {"projects": {}},
    }
    record.unlink(missing_ok=True)
    if state in records:
        record.write_text(json.dumps(records[state]), encoding="utf-8")


@pytest.fixture
def claude_config(tmp_path):
    path = tmp_path / "claude-config"
    path.mkdir()
    return path.resolve()


@pytest.fixture
def project(tmp_path, monkeypatch, claude_config):
    """A repo root where every existing dispatch check passes."""
    root = tmp_path / "repo"
    root.mkdir()
    root = root.resolve()

    agents = root / ".claude" / "agents"
    agents.mkdir(parents=True)
    for definition in AGENTS.glob("*.md"):
        if definition.name.lower() != "readme.md":
            shutil.copy2(definition, agents / definition.name)

    for scripts in GUARD_SCRIPTS.values():
        for relative in scripts:
            script = root / ".claude" / "skills" / relative
            script.parent.mkdir(parents=True, exist_ok=True)
            script.write_text("# installed guard script stand-in\n", encoding="utf-8")

    _write_trust(claude_config, root, "accepted")

    for name in ("home", "state", "cleanroom"):
        (tmp_path / name).mkdir()
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "state"))
    monkeypatch.setenv("EPF3_CLEANROOM_HOME", str(tmp_path / "cleanroom"))
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(claude_config))
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(root))
    monkeypatch.setenv("PYTHONDONTWRITEBYTECODE", "1")
    return root


@pytest.fixture
def trust(project, claude_config):
    """Set the project's trust record: "accepted", "declined", "no_project_entry" or "no_config_file"."""

    def set_state(state):
        _write_trust(claude_config, project, state)

    return set_state


@pytest.fixture
def remove_guard_script(project):
    """Delete one installed hook script, given as a path relative to <root>/.claude/skills."""

    def remove(relative):
        (project / ".claude" / "skills" / relative).unlink()

    return remove


@pytest.fixture
def ledgers(project):
    """The ticket's pipeline ledgers, written as existing files; returns their absolute paths."""
    paths = []
    for stage in LEDGER_STAGES:
        path = project / WORKING_ROOT / stage / f"{TICKET}.md"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(f"# {stage} #{TICKET}\n\nStatus: in progress\n", encoding="utf-8")
        paths.append(path)
    return paths


@pytest.fixture
def ledger_prompt(ledgers):
    """A dispatch prompt that names every pipeline ledger of the ticket by absolute path."""
    named = ", ".join(str(path) for path in ledgers)
    return f"Ticket #{TICKET}. Read the ledgers {named} and carry on from the recorded stage."


@pytest.fixture
def run_guard(project):
    """Run the guard on one dispatch; returns the finished process.

    target None leaves subagent_type out (the default agent); caller None leaves agent_type out
    (the main thread); model None leaves model out.
    """

    def run(target, prompt, caller=None, model=None, tool_name="Agent"):
        tool_input = {"description": "dispatch under test", "prompt": prompt}
        if target is not None:
            tool_input["subagent_type"] = target
        if model is not None:
            tool_input["model"] = model
        caller_fields = {} if caller is None else {"agent_type": caller}
        hook_input = event_model.tool_call(SESSION_ID, project, tool_name, tool_input, **caller_fields)
        return subprocess.run(
            [sys.executable, str(GUARD)],
            input=json.dumps(hook_input),
            cwd=str(project),
            capture_output=True,
            text=True,
            check=False,
            timeout=60,
        )

    return run


def _hook_output(result):
    text = result.stdout.strip()
    return json.loads(text)["hookSpecificOutput"] if text else {}


@pytest.fixture
def verdict():
    """(exit code, decision): the printed permissionDecision, or "allow" when nothing was printed."""

    def read(result):
        return result.returncode, _hook_output(result).get("permissionDecision", "allow")

    return read


@pytest.fixture
def refusal_reason():
    """The printed permissionDecisionReason, or "" when nothing was printed."""

    def read(result):
        return _hook_output(result).get("permissionDecisionReason", "")

    return read
