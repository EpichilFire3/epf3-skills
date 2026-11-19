"""A tool's installer run from a linked worktree refuses a real install; --dry-run still works there.

Spec merge-epf3-tools, Failure 40: a tool's installer run directly from a linked worktree's copy of
the tool refuses a real install and changes nothing, because the hooks would point at a folder that
later disappears. The installer's --dry-run option still works there. Technical constraint: hook
commands must not point into a linked worktree.

The spec gives no exit status or message for the refusal, so "changes nothing" is observed as the
home folder (settings, data folders) left exactly as it was. The installer runs with the linked
worktree's tool folder as its working directory too. "--dry-run still works" is observed as the
dry-run plan line for the hook wiring, as captured from each installer run with --dry-run in a
linked worktree (ledger, Bundle round 1).

weekly-warning (#121): install.py docstring, a real install from a linked worktree is refused. It
has no earlier copied-script install, and its dry-run plan line is not captured, so it runs only
the fresh-home case.
"""

import pytest

TOOLS = ["wsl-notify", "input-cap", "weekly-warning"]
COPIED_SCRIPT_TOOLS = ["wsl-notify", "input-cap"]


@pytest.mark.parametrize("tool", TOOLS, ids=TOOLS)
def test_real_install_from_a_linked_worktree_leaves_a_fresh_home_empty(
    tool, linked_worktree, load_tool, run_main, home_contents, monkeypatch
):
    install = load_tool(linked_worktree, tool)
    monkeypatch.chdir(linked_worktree / "tools" / tool)

    run_main(install)

    assert home_contents() == {}


@pytest.mark.parametrize("tool", COPIED_SCRIPT_TOOLS, ids=COPIED_SCRIPT_TOOLS)
def test_real_install_from_a_linked_worktree_leaves_a_copied_install_untouched(
    tool, linked_worktree, load_tool, run_main, copied_install, home_contents, monkeypatch
):
    install = load_tool(linked_worktree, tool)
    copied_install(tool)
    before = home_contents()
    monkeypatch.chdir(linked_worktree / "tools" / tool)

    run_main(install)

    assert home_contents() == before


def test_wsl_notify_dry_run_from_a_linked_worktree_reports_the_hook_wiring(
    home, linked_worktree, load_tool, run_main, monkeypatch, capsys
):
    install = load_tool(linked_worktree, "wsl-notify")
    monkeypatch.chdir(linked_worktree / "tools" / "wsl-notify")

    run_main(install, "--dry-run")

    assert f"[dry-run] wire hooks in {home}/.claude/settings.json" in capsys.readouterr().out


def test_input_cap_dry_run_from_a_linked_worktree_reports_the_hook_wiring(
    home, linked_worktree, load_tool, run_main, monkeypatch, capsys
):
    install = load_tool(linked_worktree, "input-cap")
    monkeypatch.chdir(linked_worktree / "tools" / "input-cap")

    run_main(install, "--dry-run")

    assert (
        f"[dry-run] wire SessionStart hook in {home}/.claude/settings.json"
        in capsys.readouterr().out.splitlines()
    )
