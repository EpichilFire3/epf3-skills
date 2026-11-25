"""The debug-tag check finds diagnosis worktrees by the paths diagnosis ledgers record.

Spec epf3-root, Behaviour 19: no check finds a worktree by its folder name; the debug-tag check
that today finds diagnosis worktrees by name finds them from git's worktree list and the paths
diagnosis ledgers record. Ticket ER-01, criterion 10.

The seam is skills/diagnose/hooks/check-debug-tags.py as the debugger's Stop hook: hook JSON on
stdin, cwd the main checkout, stop_hook_active false. It blocks (exit 2 with the reason on stderr,
or a JSON decision "block"; the reason listing each tagged line; an allow is exit 0 with nothing
printed) while an added line in a recorded diagnosis worktree carries a debug tag
[DEBUG-<hex>]; it scans the worktrees a `Worktree: <role> <absolute path>` line in the diagnose
working folder of the main checkout (under the working root, <main>/.epf3/diagnose/) records and git's worktree list still
shows, and never the user's own checkout (bundle). Each tagged worktree carries one committed and
one uncommitted tagged line, so an added line is seen whatever base the check diffs against.
"""

from pathlib import Path

TAG = "[DEBUG-1a2b3c]"

BLOCKED = "block"
ALLOWED = "allow"


def _tag_worktree(git, tree):
    """One committed and one uncommitted added line carrying the tag."""
    (tree / "src" / "probe.py").write_text(f"print('probe')  # {TAG}\n", encoding="utf-8")
    git(tree, "add", "src/probe.py")
    git(tree, "commit", "-q", "-m", "probe")
    (tree / "src" / "app.py").write_text(f"VALUE = 1\nprint(VALUE)  # {TAG}\n", encoding="utf-8")


def _record(paths_module, main, ledger_name, worktree):
    folder = Path(paths_module.get_work_dir(str(main), "diagnose"))
    folder.mkdir(parents=True, exist_ok=True)
    (folder / ledger_name).write_text(
        f"# diagnose {ledger_name}\n\nStatus: investigating\nWorktree: diagnose {worktree}\n",
        encoding="utf-8",
    )


def test_debug_tag_check_blocks_on_a_recorded_worktree_whatever_its_folder_name(
    run_debug_tag_stop, stop_verdict, stop_reason, main_checkout, add_worktree, git, paths_module
):
    tree = add_worktree(main_checkout, "scratch-77")
    _tag_worktree(git, tree)
    _record(paths_module, main_checkout, "d-77.md", tree)

    result = run_debug_tag_stop(main_checkout)

    assert (stop_verdict(result), TAG in stop_reason(result)) == (BLOCKED, True)


def test_debug_tag_check_ignores_a_diagnose_named_worktree_no_ledger_records(
    run_debug_tag_stop, stop_verdict, main_checkout, add_worktree, git
):
    tree = add_worktree(main_checkout, "diagnose-88")
    _tag_worktree(git, tree)

    result = run_debug_tag_stop(main_checkout)

    assert stop_verdict(result) == ALLOWED


def test_debug_tag_check_never_scans_the_main_checkout(
    run_debug_tag_stop, stop_verdict, main_checkout, add_worktree, paths_module
):
    clean = add_worktree(main_checkout, "diagnose-9")
    _record(paths_module, main_checkout, "d-9.md", clean)
    (main_checkout / "src" / "app.py").write_text(f"VALUE = 1\nprint(VALUE)  # {TAG}\n", encoding="utf-8")

    result = run_debug_tag_stop(main_checkout)

    assert stop_verdict(result) == ALLOWED


def test_debug_tag_check_passes_a_recorded_path_git_no_longer_lists(
    run_debug_tag_stop, stop_verdict, main_checkout, paths_module
):
    _record(paths_module, main_checkout, "d-5.md", main_checkout / ".worktrees" / "diagnose-5")

    result = run_debug_tag_stop(main_checkout)

    assert stop_verdict(result) == ALLOWED
