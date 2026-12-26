"""Manage-tickets amend: a missing blocking link is added, one already there is not added again.

Expected values come from issue #193: amend's `link` helper read gh's empty line for a jq null as
"already linked" and skipped every link. Seam: the `link` function in the fenced bash block of
skills/manage-tickets/SKILL.md, section "amend `<spec>`", run under bash with a fake gh on PATH
that prints a null result as an empty line, as gh does.
"""

import json
import os
import re
import subprocess

import pytest

FAKE_GH = """#!/bin/sh
if [ "$2" = edit ]; then echo "$*" >>"$FAKE_GH_EDITS"; exit 0; fi
while [ "$#" -gt 1 ]; do [ "$1" = --jq ] && filter=$2; shift; done
jq -r "($filter) | if . == null then \\"\\" else . end" "$FAKE_GH_ISSUE"
"""


@pytest.fixture
def run_link(tmp_path, amend_link_helper):
    """Run `link 45 <blocker>` on an issue blocked by `present`; returns (the edits made, the notes)."""

    def run(present, blocker):
        gh = tmp_path / "gh"
        gh.write_text(FAKE_GH, encoding="utf-8")
        gh.chmod(0o755)
        issue = tmp_path / "issue.json"
        issue.write_text(json.dumps({"blockedBy": {"nodes": [{"number": n} for n in present]}}), encoding="utf-8")
        edits = tmp_path / "edits"
        edits.write_text("", encoding="utf-8")
        script = (
            "set -Eeuo pipefail; W=; note() { W=\"$W $*;\"; }\n"
            f"{amend_link_helper}\nlink 45 {blocker}\necho \"$W\"\n"
        )
        done = subprocess.run(
            ["bash", "-c", script],
            env={
                **os.environ,
                "PATH": f"{tmp_path}{os.pathsep}{os.environ['PATH']}",
                "FAKE_GH_ISSUE": str(issue),
                "FAKE_GH_EDITS": str(edits),
            },
            capture_output=True,
            encoding="utf-8",
            check=False,
            timeout=60,
        )
        assert done.returncode == 0, done.stderr
        return edits.read_text(encoding="utf-8").splitlines(), done.stdout.strip()

    return run


@pytest.mark.parametrize("present", [[], [38], [440]], ids=["no_links", "another_link", "number_containing_it"])
def test_amend_adds_and_notes_a_missing_link(run_link, present):
    edits, notes = run_link(present, 44)
    assert edits == ["issue edit 45 --add-blocked-by 44"]
    assert re.search(r"#45 blocked by #44", notes)


@pytest.mark.parametrize("present", [[44], [38, 44]], ids=["first", "second"])
def test_amend_leaves_a_link_already_there(run_link, present):
    assert run_link(present, 44) == ([], "")
