"""Uninstalling restores the stock binary byte for byte and removes the SessionStart hook.

Seams: `python3 tools/weekly-warning/install.py` to arrange an installed tool with a patched binary,
then `python3 tools/weekly-warning/uninstall.py` (ledger, Bundle, Seams). Both run from a temporary
main checkout, since a real install refuses a linked worktree (conftest.py).

Ticket #121, acceptance criterion 3: given a patched binary, when uninstall.py runs, then the
binary is byte-identical to stock and the hook is gone from ~/.claude/settings.json. install.py
docstring: install patches every native version found now and wires patch.py as a SessionStart hook
in ~/.claude/settings.json. uninstall.py docstring: restores the stock gate in every native version
and removes our SessionStart hook from ~/.claude/settings.json.
"""


def test_uninstall_restores_the_binary_byte_for_byte(add_version, checkout, run_tool):
    binary = add_version("2.1.322")
    stock = binary.read_bytes()
    run_tool("install", root=checkout)

    run_tool("uninstall", root=checkout)

    assert binary.read_bytes() == stock


def test_uninstall_leaves_only_the_users_other_hook_in_settings(
    add_version,
    checkout,
    run_tool,
    write_settings_json,
    read_settings,
    hook_commands,
    other_group,
    other_command,
):
    add_version("2.1.322")
    write_settings_json({"hooks": {"PreToolUse": [other_group]}})
    run_tool("install", root=checkout)

    run_tool("uninstall", root=checkout)

    assert hook_commands(read_settings()) == [("PreToolUse", other_command)]
