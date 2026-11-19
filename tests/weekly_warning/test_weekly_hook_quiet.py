"""The SessionStart hook with nothing to patch prints nothing and exits 0.

Seam: `python3 tools/weekly-warning/patch.py` with no arguments, the hook mode Claude Code runs on
session start (ledger, Bundle, Seams).

Ticket #121, acceptance criterion 4: given a session start with nothing to patch, the hook prints
nothing and exits 0. What to build: a version without the gate is left alone and reported once, so
a version reported on an earlier session start leaves nothing to report. Bundle: hook mode prints
only on a change.

"Nothing to patch" is each state below; the earlier session start, where there is one, is part of
the arrangement. "Prints nothing" is read as both streams empty (ledger, Rulings).
"""

import pytest


def no_versions_folder(add_version, versions_dir, no_gate, run_patch):
    """A fresh home: Claude Code's versions folder does not exist."""


def empty_versions_folder(add_version, versions_dir, no_gate, run_patch):
    versions_dir.mkdir(parents=True)


def every_version_already_patched(add_version, versions_dir, no_gate, run_patch):
    add_version("2.1.321")
    add_version("2.1.322")
    run_patch()


def unsupported_version_already_reported(add_version, versions_dir, no_gate, run_patch):
    add_version("2.1.320", gate=no_gate)
    run_patch()


NOTHING_TO_PATCH = [
    pytest.param(no_versions_folder, id="no-versions-folder"),
    pytest.param(empty_versions_folder, id="empty-versions-folder"),
    pytest.param(every_version_already_patched, id="every-version-already-patched"),
    pytest.param(unsupported_version_already_reported, id="unsupported-version-already-reported"),
]


@pytest.mark.parametrize("arrange", NOTHING_TO_PATCH)
def test_hook_with_nothing_to_patch_exits_0_silently(
    arrange, add_version, versions_dir, no_gate, run_patch
):
    arrange(add_version, versions_dir, no_gate, run_patch)

    result = run_patch()

    assert (result.returncode, result.stdout, result.stderr) == (0, "", "")
