"""The test-author's rules and the test-unslop pass carry the skip licence.

Spec dispatch-binding-and-test-edits, Behaviour 15: "The test-author may write a test skip whose
reason names a spec item (a skip licence)." The test-author's rules are agents/test-author.md and
skills/implement-tests/profiles/core.md; each states the licence, as a sentence naming the skip
licence and the spec item, so neither keeps the absolute ban. The ticket quotes the term "skip
licence".

Behaviour 17: the hygiene check's run inside run-tests' test-unslop pass checks the cited item is
covered. The bundle names that run's command, `check-test-hygiene.py --covers "<Covers text>"`, so
skills/run-tests/unslop-tests.md names the `--covers` option.
"""

import pytest


@pytest.mark.parametrize(
    "doc", ["test_author", "core_profile"], ids=["test_author_definition", "core_profile"]
)
def test_author_rules_allow_a_skip_with_a_skip_licence(has_sentence_with, doc):
    assert has_sentence_with((doc,), r"(?i)\bskip licen[cs]e\b", r"(?i)\bspec item"), (
        f"no sentence of {doc} allows a skip whose reason names a spec item (a skip licence)"
    )


def test_unslop_pass_runs_the_hygiene_check_with_the_tickets_covers(has_sentence_with):
    assert has_sentence_with(("unslop_tests",), r"--covers\b"), (
        "unslop-tests.md does not run the hygiene check with --covers"
    )
