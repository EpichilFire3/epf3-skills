"""Issue references in the imported epf3-tools history follow the recorded issue transfer.

Expected values come from spec merge-epf3-tools, Behaviour 1, 4 and 5: old issues #1 to #5 moved
to epf3-skills under the new numbers recorded in the mapping, every reference in an imported
message uses the new number, and the root imported commit gains a `Refs:` trailer naming the new
number of old issue #1, titled "Onboard the epf3 skills". The recorded mapping is the captured
literal in fixtures/epf3-tools-original.json.
"""

import re

OLD_ISSUE_NUMBERS = {1, 2, 3, 4, 5}
# Old issue #1, titled "Onboard the epf3 skills", recorded as 1=115 in the mapping.
ONBOARD_NEW_NUMBER = "115"
ISSUE_REFERENCE = re.compile(r"#(\d+)\b")


def _recorded_new_numbers(original):
    return {str(entry["new_number"]) for entry in original["issue_map"]}


def test_no_imported_commit_message_names_an_old_issue_number(imported_commits, message):
    old_references = sorted(
        (commit, int(number))
        for commit in imported_commits
        for number in ISSUE_REFERENCE.findall(message(commit))
        if int(number) in OLD_ISSUE_NUMBERS
    )

    assert old_references == []


def test_every_issue_reference_in_imported_messages_is_a_recorded_new_number(
    original, imported_commits, message
):
    recorded = _recorded_new_numbers(original)

    unrecorded = sorted(
        (commit, number)
        for commit in imported_commits
        for number in ISSUE_REFERENCE.findall(message(commit))
        if number not in recorded
    )

    assert unrecorded == []


def test_every_non_merge_imported_commit_trailer_names_a_recorded_new_number(
    original, branch_graph, imported_commits, trailer_lines, push_rule
):
    recorded = _recorded_new_numbers(original)
    non_merge = [commit for commit in imported_commits if len(branch_graph[commit]) <= 1]

    naming_none = sorted(
        commit
        for commit in non_merge
        if not any(
            push_rule.search(line) and line.rsplit("#", 1)[1] in recorded
            for line in trailer_lines(commit)
        )
    )

    assert naming_none == []


def test_root_imported_commit_refs_trailer_names_new_number_of_old_issue_one(
    imported_roots, trailer_lines, push_rule
):
    refs_numbers = [
        line.rsplit("#", 1)[1]
        for line in trailer_lines(imported_roots[0])
        if push_rule.search(line) and line.startswith("Refs:")
    ]

    assert refs_numbers == [ONBOARD_NEW_NUMBER]
