"""The imported epf3-tools history on the epf3-skills branch.

Expected values come from spec merge-epf3-tools, Behaviour 2, 3, 6 and 7 and Failure 36: 11
imported commits, 9 of them non-merge, every tracked path under `tools`, the original author,
author date and committer date kept, every non-merge commit passing the push rule, and a merge
commit joining the two histories. The original commits are the captured literals in
fixtures/epf3-tools-original.json.
"""

import re

import pytest

BLAME_HEADER = re.compile(r"^([0-9a-f]{40}) \d+ \d+", re.MULTILINE)
IMPORTED_COMMIT_COUNT = 11
NON_MERGE_IMPORTED_COMMIT_COUNT = 9
IDENTITY_FORMAT = "--format=%an%x00%ae%x00%ad%x00%cd"


def test_imported_history_has_one_root_holding_only_the_tools_folder(imported_roots):
    assert len(imported_roots) == 1


def test_branch_history_holds_eleven_imported_commits(imported_commits):
    assert len(imported_commits) == IMPORTED_COMMIT_COUNT


def test_every_imported_commit_tracks_files_only_under_the_tools_folder(git, imported_commits):
    outside = sorted(
        (commit, path)
        for commit in imported_commits
        for path in git("ls-tree", "-r", "--name-only", commit).splitlines()
        if not path.startswith("tools/")
    )

    assert outside == []


def test_imported_commits_keep_original_author_and_dates(git, original, imported_commits):
    expected = sorted(
        (
            commit["author_name"],
            commit["author_email"],
            commit["author_date"],
            commit["committer_date"],
        )
        for commit in original["commits"]
    )

    output = git("show", "-s", "--date=raw", IDENTITY_FORMAT, *imported_commits)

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
def test_tools_file_log_reaches_back_to_an_imported_commit(git, imported_commits, path):
    oldest = git("log", "HEAD", "--follow", "--format=%H", "--", path).split()[-1]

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
def test_imported_tool_file_blame_names_only_imported_commits(git, imported_commits, path):
    blame = git("blame", "--porcelain", "HEAD", "--", path)

    blamed = set(BLAME_HEADER.findall(blame))

    assert sorted(blamed - set(imported_commits)) == []


def test_imported_history_has_nine_non_merge_commits(branch_graph, imported_commits):
    non_merge = [commit for commit in imported_commits if len(branch_graph[commit]) <= 1]

    assert len(non_merge) == NON_MERGE_IMPORTED_COMMIT_COUNT


def test_every_non_merge_imported_commit_passes_the_push_rule(
    branch_graph, imported_commits, trailer_lines, push_rule
):
    non_merge = [commit for commit in imported_commits if len(branch_graph[commit]) <= 1]

    failing = sorted(
        commit
        for commit in non_merge
        if not any(push_rule.search(line) for line in trailer_lines(commit))
    )

    assert failing == []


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
