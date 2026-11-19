"""A tool's hooks are wired exactly once however it was installed, and uninstall removes them all.

Spec merge-epf3-tools, Behaviour 13: a tool recognises its own hook entries by the identifier used
by earlier installs or by its location in the tools folder. Given a tool installed under either
form, when it is installed again, then its hooks are wired exactly once. When it is uninstalled,
then none of its hook entries remain.

Surface bundle: MARKER 'claude-wsl-notify' / 'claude-input-cap' (the earlier identifier, part of
the copied script's path), TOOL_DIR_MARKER '/tools/wsl-notify/' / '/tools/input-cap/'. strip_ours
removes entries in place and drops the groups, events and hooks key that empty (as the sibling
tests in tests/shared_settings_file assert); entries of anyone else stay. With wsl-notify's input
and stop options on, the captured dry run wires Notification, PreToolUse(AskUserQuestion), Stop,
UserPromptSubmit, PostToolUse(AskUserQuestion), PostToolBatch and PermissionRequest (#119).

weekly-warning (#121): install.py wires patch.py, run in place from its folder in the main checkout,
as a SessionStart hook in ~/.claude/settings.json; uninstall.py removes that hook (both module
docstrings). Its exact hook command is not in the surface, so its reinstall test checks the event
and the script path only. It has no earlier copied-script install.
"""

import copy
from collections import Counter

import pytest

TOOLS = ["wsl-notify", "input-cap", "weekly-warning"]
COPIED_SCRIPT_TOOLS = ["wsl-notify", "input-cap"]

WSL_NOTIFY_IN_TOOLS_FOLDER = {
    "type": "command",
    "command": "python3 /home/someone/projects/epf3-skills/tools/wsl-notify/hook/notify.py 2>/dev/null || true",
    "async": True,
}
WSL_NOTIFY_COPIED = {
    "type": "command",
    "command": "python3 /home/someone/.local/share/claude-wsl-notify/notify.py 2>/dev/null || true",
    "async": True,
}
INPUT_CAP_IN_TOOLS_FOLDER = {
    "type": "command",
    "command": "python3 /home/someone/projects/epf3-skills/tools/input-cap/patch.py 2>/dev/null || true",
    "timeout": 15,
}
INPUT_CAP_COPIED = {
    "type": "command",
    "command": "python3 /home/someone/.local/share/claude-input-cap/patch.py 2>/dev/null || true",
    "timeout": 15,
}
OTHER = {"type": "command", "command": "/home/someone/bin/format-on-save.sh"}


def test_input_cap_installed_again_wires_its_hook_once(
    checkout, load_tool, run_main, read_settings, hook_commands
):
    install = load_tool(checkout, "input-cap")
    run_main(install)

    run_main(install)

    assert hook_commands(read_settings()) == [
        ("SessionStart", f"python3 {checkout}/tools/input-cap/patch.py 2>/dev/null || true")
    ]


def test_wsl_notify_installed_again_wires_each_event_once(
    checkout, load_tool, run_main, wsl_notify_options, read_settings, hook_commands
):
    install = load_tool(checkout, "wsl-notify")
    script = f"{checkout}/tools/wsl-notify/hook/notify.py"
    run_main(install)

    run_main(install)

    wired = Counter(event for event, command in hook_commands(read_settings()) if script in command)
    assert wired == {
        "Notification": 1,
        "PreToolUse": 1,
        "Stop": 1,
        "UserPromptSubmit": 1,
        "PostToolUse": 1,
        "PostToolBatch": 1,
        "PermissionRequest": 1,
    }


def test_weekly_warning_installed_again_wires_its_hook_once(
    checkout, load_tool, run_main, read_settings, hook_commands
):
    install = load_tool(checkout, "weekly-warning")
    script = f"{checkout}/tools/weekly-warning/patch.py"
    run_main(install)

    run_main(install)

    wired = [(event, script in command) for event, command in hook_commands(read_settings())]
    assert wired == [("SessionStart", True)]


@pytest.mark.parametrize("tool", TOOLS, ids=TOOLS)
def test_uninstall_after_a_checkout_install_leaves_none_of_its_hook_entries(
    tool,
    checkout,
    load_tool,
    run_main,
    write_settings_json,
    read_settings,
    hook_commands,
    other_group,
    other_command,
):
    write_settings_json({"hooks": {"PreToolUse": [other_group]}})
    run_main(load_tool(checkout, tool))
    uninstall = load_tool(checkout, tool, "uninstall")

    run_main(uninstall)

    assert hook_commands(read_settings()) == [("PreToolUse", other_command)]


@pytest.mark.parametrize("tool", COPIED_SCRIPT_TOOLS, ids=COPIED_SCRIPT_TOOLS)
def test_uninstall_after_a_copied_script_install_leaves_none_of_its_hook_entries(
    tool, checkout, load_tool, run_main, copied_install, read_settings, hook_commands, other_command
):
    copied_install(tool, with_other=True)
    uninstall = load_tool(checkout, tool, "uninstall")

    run_main(uninstall)

    assert hook_commands(read_settings()) == [("PreToolUse", other_command)]


@pytest.mark.parametrize(
    ("given", "expected"),
    [
        (
            {"hooks": {"Notification": [{"hooks": [WSL_NOTIFY_IN_TOOLS_FOLDER]}]}},
            {},
        ),
        (
            {"hooks": {"Stop": [{"hooks": [WSL_NOTIFY_IN_TOOLS_FOLDER, OTHER]}]}},
            {"hooks": {"Stop": [{"hooks": [OTHER]}]}},
        ),
        (
            {
                "hooks": {
                    "Notification": [{"hooks": [WSL_NOTIFY_COPIED]}],
                    "Stop": [{"hooks": [WSL_NOTIFY_IN_TOOLS_FOLDER]}],
                    "PreToolUse": [{"matcher": "Bash", "hooks": [OTHER]}],
                }
            },
            {"hooks": {"PreToolUse": [{"matcher": "Bash", "hooks": [OTHER]}]}},
        ),
        (
            {
                "hooks": {
                    "SessionStart": [{"hooks": [INPUT_CAP_IN_TOOLS_FOLDER]}],
                    "Notification": [{"hooks": [WSL_NOTIFY_IN_TOOLS_FOLDER]}],
                }
            },
            {"hooks": {"SessionStart": [{"hooks": [INPUT_CAP_IN_TOOLS_FOLDER]}]}},
        ),
    ],
    ids=[
        "only_tools_folder_entry_drops_hooks_key",
        "tools_folder_entry_beside_other_in_one_group",
        "both_forms_in_several_events",
        "input_cap_tools_folder_entry_stays",
    ],
)
def test_wsl_notify_strip_ours_recognises_entries_in_the_tools_folder(
    repo_root, load_tool, given, expected
):
    install = load_tool(repo_root, "wsl-notify")
    settings = copy.deepcopy(given)

    result = install.strip_ours(settings)

    assert result == expected


@pytest.mark.parametrize(
    ("given", "expected"),
    [
        (
            {"hooks": {"SessionStart": [{"hooks": [INPUT_CAP_IN_TOOLS_FOLDER]}]}},
            {},
        ),
        (
            {"hooks": {"SessionStart": [{"hooks": [OTHER, INPUT_CAP_IN_TOOLS_FOLDER]}]}},
            {"hooks": {"SessionStart": [{"hooks": [OTHER]}]}},
        ),
        (
            {
                "hooks": {
                    "SessionStart": [
                        {"hooks": [INPUT_CAP_COPIED]},
                        {"hooks": [INPUT_CAP_IN_TOOLS_FOLDER]},
                        {"matcher": "startup", "hooks": [OTHER]},
                    ]
                }
            },
            {"hooks": {"SessionStart": [{"matcher": "startup", "hooks": [OTHER]}]}},
        ),
        (
            {
                "hooks": {
                    "SessionStart": [{"hooks": [INPUT_CAP_IN_TOOLS_FOLDER]}],
                    "Notification": [{"hooks": [WSL_NOTIFY_IN_TOOLS_FOLDER]}],
                }
            },
            {"hooks": {"Notification": [{"hooks": [WSL_NOTIFY_IN_TOOLS_FOLDER]}]}},
        ),
    ],
    ids=[
        "only_tools_folder_entry_drops_hooks_key",
        "tools_folder_entry_beside_other_in_one_group",
        "both_forms_beside_other_group",
        "wsl_notify_tools_folder_entry_stays",
    ],
)
def test_input_cap_strip_ours_recognises_entries_in_the_tools_folder(
    repo_root, load_tool, given, expected
):
    install = load_tool(repo_root, "input-cap")
    settings = copy.deepcopy(given)

    result = install.strip_ours(settings)

    assert result == expected
