"""Uninstalling restores a patched binary to stock, byte for byte.

Seams: `python3 tools/weekly-warning/patch.py` (hook mode) to arrange a patched binary, then
`python3 tools/weekly-warning/uninstall.py` (ledger, Bundle, Seams), both run from this checkout.

Ticket #121, acceptance criterion 3: given a patched binary, when uninstall.py runs, then the
binary is byte-identical to stock and the hook is gone from ~/.claude/settings.json. uninstall.py
docstring: restores the stock warning gate in every native Claude Code version. The hook half of
the criterion is tested with the other tools' installers in
tests/tool_install/test_hook_wiring_once.py.
"""


def test_uninstall_restores_the_binary_byte_for_byte(add_version, run_patch, run_tool):
    binary = add_version("2.1.322")
    stock = binary.read_bytes()
    run_patch()

    run_tool("uninstall")

    assert binary.read_bytes() == stock
