"""The fix dispatches quote the model table rows a repair and an escalation go out on.

Expected values come from spec rerun-radius, Behaviour 29 ("a cheaper repair for a `TEST` verdict, the
pinned implementer for `CODE`"; a domain whose failure persisted escalates to Opus), ticket RR-12
criteria 1 and 2 (the repair step-down row for a first-seen `TEST` failure, the escalation row for a
repeat), the vocabulary's Step-down ("a dispatch named one model below the pin for narrow re-work ...
a test repair"), and the model table rows the bundle quotes:

    repair step-down     | test-author                                        | Sonnet
    run-tests escalation | implementer or test-author as a run-tests worker  | Opus

A dispatch naming a model other than its role's pin needs a `Model row: <row>` line (the dispatch
guard's model check), so each fix payload carries one.

The seam is skills/run-tests/triager-prompt.md, sections "CODE fix" and "TEST and HARNESS fix".
"""

import re

import pytest

STEP_DOWN = ("repair step-down", "test-author", "Sonnet")
ESCALATION = ("run-tests escalation", "implementer or test-author as a run-tests worker", "Opus")

MODEL_ROW_LINE = r"Model row:\s*\S"


def test_test_and_harness_fix_quotes_the_repair_step_down_and_the_escalation_rows(model_rows):
    assert model_rows("TEST and HARNESS fix") == {STEP_DOWN, ESCALATION}


def test_code_fix_quotes_the_escalation_row_and_no_step_down(model_rows):
    assert model_rows("CODE fix") == {ESCALATION}


@pytest.mark.parametrize(
    "section",
    ["CODE fix", "TEST and HARNESS fix"],
    ids=["code-fix", "test-and-harness-fix"],
)
def test_fix_payload_carries_a_model_row_line(triager_section, section):
    assert re.search(MODEL_ROW_LINE, triager_section(section)), (
        f"triager-prompt.md's '{section}' section carries no `Model row:` line for the row its "
        "dispatch goes out on"
    )
