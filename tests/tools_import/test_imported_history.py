"""The imported epf3-tools history on the epf3-skills branch.

Expected values come from spec merge-epf3-tools, Behaviour 2, 3, 6 and 7 and Failure 36: 11
imported commits, 9 of them non-merge, every tracked path under `tools`, the original author,
author date and committer date kept, every non-merge commit passing the push rule, and a merge
commit joining the two histories. The original commits are the captured literals in
fixtures/epf3-tools-original.json.
"""

import re
import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]

BLAME_HEADER = re.compile(r"^([0-9a-f]{40}) \d+ \d+", re.MULTILINE)
IMPORTED_COMMIT_COUNT = 11
NON_MERGE_IMPORTED_COMMIT_COUNT = 9
PUSH_RULE_TRAILER_KEYS = {"Refs", "Closes"}
IDENTITY_FORMAT = "--format=%an%x00%ae%x00%ad%x00%cd"


def _git(*args, stdin=None):
    completed = subprocess.run(
        ["git", *args], cwd=REPO, input=stdin, capture_output=True, text=True, check=True
    )
    return completed.stdout


def _trailer_keys(commit):
    commit_message = _git("log", "-1", "--format=%B", commit)
    lines = _git("interpret-trailers", "--parse", stdin=commit_message).splitlines()
    return {line.split(":", 1)[0] for line in lines}


def _oldest_commit_in_log(path):
    return _git("log", "HEAD", "--follow", "--format=%H", "--", path).split()[-1]


def test_imported_history_has_one_root_holding_only_the_tools_folder(imported_roots):
    assert len(imported_roots) == 1


def test_branch_history_holds_eleven_imported_commits(imported_commits):
    assert len(imported_commits) == IMPORTED_COMMIT_COUNT


def test_every_imported_commit_tracks_files_only_under_the_tools_folder(imported_commits):
    outside = sorted(
        (commit, path)
        for commit in imported_commits
        for path in _git("ls-tree", "-r", "--name-only", commit).splitlines()
        if not path.startswith("tools/")
    )

    assert outside == []


def test_imported_commits_keep_original_author_and_dates(original, imported_commits):
    expected = sorted(
        (
            commit["author_name"],
            commit["author_email"],
            commit["author_date"],
            commit["committer_date"],
        )
        for commit in original["commits"]
    )

    output = _git("show", "-s", "--date=raw", IDENTITY_FORMAT, *imported_commits)

    assert sorted(tuple(line.split("\x00")) for line in output.splitlines()) == expected


@pytest.mark.parametrize(
    "path",
    [
        "tools/README.md",
        "tools/CLAUDE.md",
        "tools/ARCHITECTURE.md",
        "tools/input-cap/install.py",
        "tools/input-cap/patch.py",
        "tools/input-cap/uninstall.py",
        "tools/wsl-notify/_common.py",
        "tools/wsl-notify/detect.py",
        "tools/wsl-notify/install.py",
        "tools/wsl-notify/uninstall.py",
        "tools/wsl-notify/hook/notify.py",
        "tools/wsl-notify/extension/build_vsix.py",
        "tools/wsl-notify/extension/extension.js",
        "tools/wsl-notify/extension/package.json",
    ],
    ids=[
        "readme",
        "agent_guidance",
        "architecture_notes",
        "input_cap_install",
        "input_cap_patch",
        "input_cap_uninstall",
        "wsl_notify_common",
        "wsl_notify_detect",
        "wsl_notify_install",
        "wsl_notify_uninstall",
        "wsl_notify_hook",
        "wsl_notify_build_vsix",
        "wsl_notify_extension_js",
        "wsl_notify_package_json",
    ],
)
def test_tools_file_log_reaches_back_to_an_imported_commit(imported_commits, path):
    oldest = _oldest_commit_in_log(path)

    assert oldest in set(imported_commits)


@pytest.mark.parametrize(
    "path",
    [
        "tools/wsl-notify/hook/notify.py",
        "tools/wsl-notify/detect.py",
        "tools/input-cap/patch.py",
    ],
    ids=["wsl_notify_hook", "wsl_notify_detect", "input_cap_patch"],
)
def test_imported_tool_file_blame_names_only_imported_commits(imported_commits, path):
    blame = _git("blame", "--porcelain", "HEAD", "--", path)

    blamed = set(BLAME_HEADER.findall(blame))

    assert sorted(blamed - set(imported_commits)) == []


def test_imported_history_has_nine_non_merge_commits(branch_graph, imported_commits):
    non_merge = [commit for commit in imported_commits if len(branch_graph[commit]) <= 1]

    assert len(non_merge) == NON_MERGE_IMPORTED_COMMIT_COUNT


def test_every_non_merge_imported_commit_carries_a_refs_or_closes_trailer(
    branch_graph, imported_commits
):
    non_merge = [commit for commit in imported_commits if len(branch_graph[commit]) <= 1]

    lacking = sorted(
        commit for commit in non_merge if not _trailer_keys(commit) & PUSH_RULE_TRAILER_KEYS
    )

    assert lacking == []


def test_one_merge_commit_joins_imported_history_to_epf3_skills_history(
    branch_graph, imported_commits
):
    imported = set(imported_commits)

    joins = [
        sorted("imported" if parent in imported else "epf3-skills" for parent in parents)
        for commit, parents in branch_graph.items()
        if commit not in imported and len(parents) >= 2 and imported & set(parents)
    ]

    assert joins == [["epf3-skills", "imported"]]
