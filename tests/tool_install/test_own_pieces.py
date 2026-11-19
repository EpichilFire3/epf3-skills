"""Installing a tool from the tools folder still sets up its own pieces outside the repository.

Spec merge-epf3-tools, Behaviour 11: installing a tool sets up everything that lives outside the
repository: hook wiring in the user's Claude Code settings, and for each tool its own pieces
(wsl-notify's helper extension and Windows registry entry, input-cap's CSS patch). Behaviour 14:
what each tool does for the user does not change.

The registry and the editor are external boundaries, faked in conftest.py: the registry entry is
read from the fake Windows side, the helper extension from the fake VS Code server's extensions
folder. Surface (ledger, Bundle round 1): AUMID 'ClaudeCode.Notify', registered under
HKCU:\\SOFTWARE\\Classes\\AppUserModelId with DisplayName 'Claude Code' (PS_REGISTER); EXT_ID
'epichilfire3.claude-session-focus'; input-cap's cap sits between BEGIN '/* claude-input-cap:begin */'
and END '/* claude-input-cap:end */' in a build's webview/index.css, with the configured
max-height, default 'min(120px, 25vh)'. input-cap's hook re-applies the cap so a build installed by
a later extension update is capped too.
"""

BEGIN = "/* claude-input-cap:begin */"
END = "/* claude-input-cap:end */"
DEFAULT_MAX_HEIGHT = "min(120px, 25vh)"


def test_wsl_notify_install_registers_the_toast_identity(checkout, load_tool, run_main, windows):
    install = load_tool(checkout, "wsl-notify")

    run_main(install)

    assert windows.registry == {
        "HKCU:\\SOFTWARE\\Classes\\AppUserModelId\\ClaudeCode.Notify": {"DisplayName": "Claude Code"}
    }


def test_wsl_notify_install_puts_the_helper_extension_into_vs_code(
    checkout, vscode, load_tool, run_main
):
    install = load_tool(checkout, "wsl-notify")

    run_main(install)

    helper = [
        folder.name
        for folder in (vscode / "extensions").iterdir()
        if folder.name.startswith("epichilfire3.claude-session-focus-")
    ]
    assert len(helper) == 1


def test_input_cap_install_caps_the_chat_input_in_the_claude_code_build(
    checkout, vscode, load_tool, run_main
):
    stylesheet = vscode / "extensions" / "anthropic.claude-code-2.1.327-linux-x64" / "webview" / "index.css"
    install = load_tool(checkout, "input-cap")

    run_main(install)

    css = stylesheet.read_text(encoding="utf-8")
    assert css.count(BEGIN) == 1
    assert DEFAULT_MAX_HEIGHT in css[css.index(BEGIN) : css.index(END)]


def test_input_cap_hook_caps_a_build_installed_after_the_install(
    checkout, vscode, load_tool, run_main, read_settings, hook_commands, add_claude_code_build, run_hook
):
    run_main(load_tool(checkout, "input-cap"))
    stylesheet = add_claude_code_build("2.1.328")
    command = [command for event, command in hook_commands(read_settings()) if event == "SessionStart"][0]

    run_hook(command)

    css = stylesheet.read_text(encoding="utf-8")
    assert css.count(BEGIN) == 1
    assert DEFAULT_MAX_HEIGHT in css[css.index(BEGIN) : css.index(END)]
