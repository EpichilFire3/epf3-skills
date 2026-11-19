"""An installed tool's hooks run its script straight from the tools folder of the main checkout.

Spec merge-epf3-tools, Behaviour 10: an installed tool's hook commands run its scripts directly from
the tools folder of the main checkout. Given an installed tool, when a change to one of its hook
scripts reaches the main checkout, then the next hook event runs the changed script with no
reinstall. Data flow "Hook event": Claude Code reads the matching command from the user's settings,
and the command runs the tool's script from the tools folder of the main checkout. Behaviour 11:
installing sets up the hook wiring in the user's Claude Code settings.

Surface bundle: input-cap's HOOK_CMD is "python3 <HOOK_PATH> 2>/dev/null || true" with HOOK_PATH
<tool folder>/patch.py; wsl-notify's hook script is <tool folder>/hook/notify.py; weekly-warning
(#121, patch.py module docstring) wires <tool folder>/patch.py, run in place from the tools folder of
the main checkout, as a SessionStart hook.
"""

import pytest

TOOLS = ["wsl-notify", "input-cap", "weekly-warning"]

# Each tool's hook script relative to the checkout, and an event the tool wires it to.
HOOK_SCRIPTS = {
    "wsl-notify": ("tools", "wsl-notify", "hook", "notify.py"),
    "input-cap": ("tools", "input-cap", "patch.py"),
    "weekly-warning": ("tools", "weekly-warning", "patch.py"),
}
HOOK_EVENTS = {
    "wsl-notify": "Notification",
    "input-cap": "SessionStart",
    "weekly-warning": "SessionStart",
}

CHANGED_SCRIPT = (
    "import os\n"
    "import pathlib\n"
    "pathlib.Path(os.environ['HOME'], 'hook-ran.txt').write_text('the changed script ran')\n"
)


@pytest.mark.parametrize("tool", TOOLS, ids=TOOLS)
def test_next_hook_event_runs_the_changed_script_with_no_reinstall(
    tool, home, checkout, load_tool, run_main, read_settings, hook_commands, run_hook
):
    run_main(load_tool(checkout, tool))
    script = checkout.joinpath(*HOOK_SCRIPTS[tool])
    script.write_text(CHANGED_SCRIPT, encoding="utf-8")
    command = [
        command
        for event, command in hook_commands(read_settings())
        if event == HOOK_EVENTS[tool] and str(script) in command
    ][0]

    run_hook(command)

    assert (home / "hook-ran.txt").read_text(encoding="utf-8") == "the changed script ran"


def test_input_cap_install_wires_its_hook_to_patch_py_in_the_checkout_tools_folder(
    checkout, load_tool, run_main, read_settings, hook_commands
):
    install = load_tool(checkout, "input-cap")

    run_main(install)

    assert hook_commands(read_settings()) == [
        ("SessionStart", f"python3 {checkout}/tools/input-cap/patch.py 2>/dev/null || true")
    ]


def test_wsl_notify_install_wires_its_hooks_to_notify_py_in_the_checkout_tools_folder(
    checkout, load_tool, run_main, read_settings, hook_commands
):
    install = load_tool(checkout, "wsl-notify")
    script = f"{checkout}/tools/wsl-notify/hook/notify.py"

    run_main(install)

    commands = hook_commands(read_settings())
    assert [command for _, command in commands if script not in command] == []
    assert "Notification" in {event for event, _ in commands}
