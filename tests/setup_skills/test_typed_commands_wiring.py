"""setup.py wires the typed slash commands hook, and a re-run of setup is idempotent.

Ticket #172, acceptance criterion 7: "`setup.py` wires the hook; a re-run of setup is idempotent."
The hook is a UserPromptSubmit hook, "installed by `setup-skills` with the other hooks". The seam is
write_settings(repo, common, py, manifest) from the surface bundle: it writes
<repo>/.claude/settings.local.json, whose top-level `hooks` key maps an event name to a list of
matcher groups, each `{"matcher"?: str, "hooks": [{"type": "command", "timeout": int, "command": str}]}`.
A hook script at repo-relative path <rel> is called as `"<py>" "$CLAUDE_PROJECT_DIR/<rel>"`.

The installed location of the hook scripts is the one the skills installer's session-brief entry
uses (tests/shared_settings_file/test_hook_removal.py):
"$CLAUDE_PROJECT_DIR/.claude/skills/setup-skills/hooks/session-brief.py". So typed-commands.py is
called as "$CLAUDE_PROJECT_DIR/.claude/skills/setup-skills/hooks/typed-commands.py".

`repo` is a temporary directory (`.claude/` need not exist), `common` a writable temporary
directory standing in for the git common dir, `manifest` a plain dict, `{}` for a fresh install.
A re-run passes the manifest the first run left, as setup would read it back.
"""

import importlib.util
import json
from pathlib import Path

import pytest

SETUP_PATH = Path(__file__).resolve().parents[2] / "skills" / "setup-skills" / "setup.py"
_spec = importlib.util.spec_from_file_location("epf3_setup_skills_setup_typed_wiring", SETUP_PATH)
setup = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(setup)

OTHER = {"type": "command", "command": "/home/someone/bin/format-on-save.sh"}
OTHER_SETTINGS = {
    "permissions": {"allow": ["Bash(ls)"]},
    "hooks": {"PreToolUse": [{"matcher": "Bash", "hooks": [OTHER]}]},
}

TYPED_COMMANDS_PYTHON3 = (
    '"python3" "$CLAUDE_PROJECT_DIR/.claude/skills/setup-skills/hooks/typed-commands.py"'
)


def _typed_commands_entries(settings):
    """(event, type, command) for every hook entry whose command names typed-commands.py."""
    return [
        (event, entry.get("type"), entry.get("command"))
        for event, groups in settings.get("hooks", {}).items()
        for group in groups
        for entry in group.get("hooks", [])
        if "typed-commands.py" in entry.get("command", "")
    ]


def _read_settings(repo):
    return json.loads((repo / ".claude" / "settings.local.json").read_text(encoding="utf-8"))


@pytest.fixture
def repo(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    (tmp_path / "home").mkdir()
    root = tmp_path / "repo"
    root.mkdir()
    return root


@pytest.fixture
def common(tmp_path):
    folder = tmp_path / "git-common"
    folder.mkdir()
    return folder


def _prepare(repo, state):
    """Lay out the repo's .claude folder as `state` names it."""
    if state == "claude_folder_empty":
        (repo / ".claude").mkdir()
    if state == "settings_with_another_hook":
        (repo / ".claude").mkdir()
        (repo / ".claude" / "settings.local.json").write_text(
            json.dumps(OTHER_SETTINGS, indent=2), encoding="utf-8"
        )


@pytest.mark.parametrize(
    ("py", "expected_command"),
    [
        (
            "python3",
            '"python3" "$CLAUDE_PROJECT_DIR/.claude/skills/setup-skills/hooks/typed-commands.py"',
        ),
        (
            "python",
            '"python" "$CLAUDE_PROJECT_DIR/.claude/skills/setup-skills/hooks/typed-commands.py"',
        ),
        (
            "/opt/py 3/bin/python3",
            '"/opt/py 3/bin/python3" "$CLAUDE_PROJECT_DIR/.claude/skills/setup-skills/hooks/typed-commands.py"',
        ),
    ],
    ids=["python3", "python", "absolute_path_with_space"],
)
def test_setup_wires_the_typed_commands_hook_once_as_a_user_prompt_submit_command(
    repo, common, py, expected_command
):
    setup.write_settings(repo, common, py, {})

    assert _typed_commands_entries(_read_settings(repo)) == [
        ("UserPromptSubmit", "command", expected_command)
    ]


@pytest.mark.parametrize(
    "state",
    ["no_claude_folder", "claude_folder_empty", "settings_with_another_hook"],
)
def test_setup_wires_the_typed_commands_hook_whatever_the_settings_file_held(repo, common, state):
    _prepare(repo, state)

    setup.write_settings(repo, common, "python3", {})

    assert _typed_commands_entries(_read_settings(repo)) == [
        ("UserPromptSubmit", "command", TYPED_COMMANDS_PYTHON3)
    ]


@pytest.mark.parametrize(
    "state",
    ["no_claude_folder", "settings_with_another_hook"],
)
def test_a_rerun_of_setup_leaves_the_settings_file_unchanged(repo, common, state):
    _prepare(repo, state)
    manifest = {}
    setup.write_settings(repo, common, "python3", manifest)
    after_first_run = _read_settings(repo)

    setup.write_settings(repo, common, "python3", manifest)

    assert _read_settings(repo) == after_first_run


def test_a_rerun_of_setup_keeps_exactly_one_typed_commands_entry(repo, common):
    manifest = {}
    setup.write_settings(repo, common, "python3", manifest)

    setup.write_settings(repo, common, "python3", manifest)

    assert _typed_commands_entries(_read_settings(repo)) == [
        ("UserPromptSubmit", "command", TYPED_COMMANDS_PYTHON3)
    ]
