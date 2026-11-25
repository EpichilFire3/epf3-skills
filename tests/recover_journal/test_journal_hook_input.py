"""The dispatch journal's hook mode on hook input it cannot use.

Seam: `python3 skills/recover/hooks/journal.py` with the hook JSON on stdin (ledger, Bundle). The
bundle states "Every failure exits 0", and the hook's only effect is a line appended to
`.epf3/dispatch/<session_id>.jsonl`; input that is not a hook object carries no session id, so no
journal line is written (ledger, Rulings).
"""

import pytest

MALFORMED = [
    pytest.param("", id="empty-stdin"),
    pytest.param("not json at all", id="not-json"),
    pytest.param('{"hook_event_name": "SubagentStart", "session_id": ', id="truncated-object"),
    pytest.param("[]", id="array-not-object"),
    pytest.param("null", id="json-null"),
]


@pytest.mark.parametrize("stdin_text", MALFORMED)
def test_malformed_hook_input_exits_0_without_a_journal_line(run_hook, journal_files, stdin_text):
    result = run_hook(stdin_text)

    assert (result.returncode, journal_files()) == (0, [])
