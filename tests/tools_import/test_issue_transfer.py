"""Issue references in the imported epf3-tools history follow the recorded issue transfer.

Expected values come from spec merge-epf3-tools, Behaviour 1, 4 and 5: old issues #1 to #5 moved
to epf3-skills under the new numbers recorded in the mapping, every reference in an imported
message uses the new number, and the root imported commit gains a `Refs:` trailer naming the new
number of old issue #1, titled "Onboard the epf3 skills". The recorded mapping is the captured
literal in fixtures/epf3-tools-original.json.
"""

import re
import subprocess
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]

OLD_ISSUE_NUMBERS = {1, 2, 3, 4, 5}
# Old issue #1, titled "Onboard the epf3 skills", recorded as 1=115 in the mapping.
ONBOARD_NEW_NUMBER = 115
PUSH_RULE_TRAILER_KEYS = ("Refs:", "Closes:")
ISSUE_REFERENCE = re.compile(r"#(\d+)\b")


def _git(*args, stdin=None):
    completed = subprocess.run(
        ["git", *args], cwd=REPO, input=stdin, capture_output=True, text=True, check=True
    )
    return completed.stdout


def _message(commit):
    return _git("log", "-1", "--format=%B", commit)


def _trailer_numbers(commit, keys):
    lines = _git("interpret-trailers", "--parse", stdin=_message(commit)).splitlines()
    return [
        int(number)
        for line in lines
        if line.startswith(keys)
        for number in ISSUE_REFERENCE.findall(line)
    ]


def _recorded_new_numbers(original):
    return {entry["new_number"] for entry in original["issue_map"]}


def test_no_imported_commit_message_names_an_old_issue_number(imported_commits):
    old_references = sorted(
        (commit, int(number))
        for commit in imported_commits
        for number in ISSUE_REFERENCE.findall(_message(commit))
        if int(number) in OLD_ISSUE_NUMBERS
    )

    assert old_references == []


def test_every_issue_reference_in_imported_messages_is_a_recorded_new_number(
    original, imported_commits
):
    recorded = _recorded_new_numbers(original)

    unrecorded = sorted(
        (commit, int(number))
        for commit in imported_commits
        for number in ISSUE_REFERENCE.findall(_message(commit))
        if int(number) not in recorded
    )

    assert unrecorded == []


def test_every_non_merge_imported_commit_trailer_names_a_recorded_new_number(
    original, branch_graph, imported_commits
):
    recorded = _recorded_new_numbers(original)
    non_merge = [commit for commit in imported_commits if len(branch_graph[commit]) <= 1]

    naming_none = sorted(
        commit
        for commit in non_merge
        if not set(_trailer_numbers(commit, PUSH_RULE_TRAILER_KEYS)) & recorded
    )

    assert naming_none == []


def test_root_imported_commit_refs_trailer_names_new_number_of_old_issue_one(imported_roots):
    refs_numbers = _trailer_numbers(imported_roots[0], ("Refs:",))

    assert refs_numbers == [ONBOARD_NEW_NUMBER]
