"""Harness for the typed slash commands hook: skills/setup-skills/hooks/typed-commands.py.

Ticket #172. The hook is a Claude Code UserPromptSubmit hook, run as `python3 <script>` with the
hook input JSON on stdin (`prompt`, `cwd`, `session_id`, `hook_event_name`); CLAUDE_PROJECT_DIR
names the project root. Context is added by printing
{"hookSpecificOutput": {"hookEventName": "UserPromptSubmit", "additionalContext": "<text>"}}.
Installed skills are the directories under <project>/.claude/skills/, each with a SKILL.md.

Each test gets its own temporary project with two installed skills, `ship` and `recover`, and a
temporary home, so no real skill folder answers. The project is named by CLAUDE_PROJECT_DIR, by the
input's `cwd` and by the process's working directory alike. EPF3_HOOKS is unset, so the hook is on.
"""

import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
HOOK = REPO / "skills" / "setup-skills" / "hooks" / "typed-commands.py"
INSTALLED_SKILLS = ("ship", "recover")
SESSION = "sess-172"


def load_event_model():
    """tests/hook_event_model.py, the shared model every hook input is taken from (spec
    dispatch-binding-and-test-edits, Behaviour 19 to 21), loaded by path."""
    spec = importlib.util.spec_from_file_location("typed_commands_event_model", REPO / "tests" / "hook_event_model.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


event_model = load_event_model()


@pytest.fixture
def project(tmp_path):
    root = tmp_path / "project"
    for name in INSTALLED_SKILLS:
        folder = root / ".claude" / "skills" / name
        folder.mkdir(parents=True)
        (folder / "SKILL.md").write_text(
            f"---\nname: {name}\ndescription: The {name} skill.\n---\n\n# {name}\n",
            encoding="utf-8",
        )
    return root.resolve()


@pytest.fixture
def hook_env(tmp_path, project):
    home = tmp_path / "home"
    home.mkdir()
    environment = {key: value for key, value in os.environ.items() if key != "EPF3_HOOKS"}
    environment.update({"HOME": str(home), "CLAUDE_PROJECT_DIR": str(project)})
    return environment


@pytest.fixture
def run_hook(project, hook_env):
    """Run typed-commands.py with `stdin_text` on stdin; `extra_env` adds environment variables."""

    def run(stdin_text, **extra_env):
        return subprocess.run(
            [sys.executable, str(HOOK)],
            cwd=str(project),
            input=stdin_text,
            env={**hook_env, **extra_env},
            capture_output=True,
            text=True,
            check=False,
            timeout=60,
        )

    return run


@pytest.fixture
def submit(project, run_hook):
    """The user submits `prompt`: the UserPromptSubmit input as Claude Code sends it."""

    def send(prompt, **extra_env):
        payload = event_model.prompt_submitted(SESSION, project, prompt)
        return run_hook(json.dumps(payload), **extra_env)

    return send
