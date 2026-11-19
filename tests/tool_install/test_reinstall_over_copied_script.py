"""Reinstalling a tool that an earlier version installed from a copied script.

Spec merge-epf3-tools, Behaviour 12: installing a tool that was installed from copied scripts
replaces the old hook entries with the new ones and deletes the copied script. The tool's config
file stays, so options the user set earlier survive.

  Given wsl-notify installed from a copied script with custom options, when it is reinstalled, then
  each wired hook event runs the script in the tools folder once, the copied script is gone, and
  the options are unchanged.

  Given input-cap installed from a copied script with a custom height, when it is reinstalled, then
  its hook runs the script in the tools folder once, the copied script is gone, and the height is
  unchanged.

The reinstall passes no options. Config shapes from the captured dry runs (ledger, Bundle round 1):
wsl-notify {"events": {"input", "stop"}, "sound", "debounce_seconds", "clear_on_answer"}, and
input-cap {"max_height"}. With input and stop on, the captured dry run wires Notification,
PreToolUse(AskUserQuestion), Stop, UserPromptSubmit, PostToolUse(AskUserQuestion), PostToolBatch and
PermissionRequest (#119).
"""

import json
from collections import Counter

import pytest

CUSTOM_HEIGHT = "200px"


@pytest.fixture
def input_cap_config(home):
    return home / ".local" / "share" / "claude-input-cap" / "config.json"


@pytest.fixture
def wsl_notify_copied_install(checkout, load_tool, copied_install, wsl_notify_options):
    """wsl-notify as an earlier install left it, with options set against the defaults."""
    install = load_tool(checkout, "wsl-notify")
    copied_install("wsl-notify")
    return install


@pytest.fixture
def input_cap_copied_install(checkout, load_tool, copied_install, input_cap_config):
    """input-cap as an earlier install left it, with a custom height."""
    install = load_tool(checkout, "input-cap")
    copied_install("input-cap")
    input_cap_config.write_text(json.dumps({"max_height": CUSTOM_HEIGHT}), encoding="utf-8")
    return install


def test_wsl_notify_reinstall_deletes_the_copied_script(home, wsl_notify_copied_install, run_main):
    run_main(wsl_notify_copied_install)

    assert (home / ".local" / "share" / "claude-wsl-notify" / "notify.py").exists() is False


def test_wsl_notify_reinstall_leaves_no_hook_running_the_copied_script(
    home, wsl_notify_copied_install, run_main, read_settings, hook_commands
):
    copy = f"{home}/.local/share/claude-wsl-notify/notify.py"

    run_main(wsl_notify_copied_install)

    assert [pair for pair in hook_commands(read_settings()) if copy in pair[1]] == []


def test_wsl_notify_reinstall_wires_each_event_once_to_the_checkout_script(
    checkout, wsl_notify_copied_install, run_main, read_settings, hook_commands
):
    script = f"{checkout}/tools/wsl-notify/hook/notify.py"

    run_main(wsl_notify_copied_install)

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


def test_wsl_notify_reinstall_keeps_the_custom_options(
    wsl_notify_copied_install, wsl_notify_config, run_main
):
    run_main(wsl_notify_copied_install)

    assert json.loads(wsl_notify_config.read_text(encoding="utf-8")) == {
        "events": {"input": True, "stop": True},
        "sound": False,
        "debounce_seconds": 5,
        "clear_on_answer": True,
    }


def test_input_cap_reinstall_deletes_the_copied_script(home, input_cap_copied_install, run_main):
    run_main(input_cap_copied_install)

    assert (home / ".local" / "share" / "claude-input-cap" / "patch.py").exists() is False


def test_input_cap_reinstall_wires_one_hook_to_the_checkout_script(
    checkout, input_cap_copied_install, run_main, read_settings, hook_commands
):
    run_main(input_cap_copied_install)

    assert hook_commands(read_settings()) == [
        ("SessionStart", f"python3 {checkout}/tools/input-cap/patch.py 2>/dev/null || true")
    ]


def test_input_cap_reinstall_keeps_the_custom_height(input_cap_copied_install, run_main):
    run_main(input_cap_copied_install)

    assert input_cap_copied_install.patch.configured_max_height() == CUSTOM_HEIGHT
