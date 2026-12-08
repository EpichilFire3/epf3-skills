"""The ticket orchestrator routes a Test change report to a test-author repair or to the user.

Spec dispatch-binding-and-test-edits, Behaviour 11, 12 and 13 and Failure 27; ticket DBT-02,
acceptance criteria 2 to 5. The seam is the orchestrator's instructions, agents/ticket-orchestrator.md;
the escalation a blocked implementer report leads to is skills/implement/escalation.md, which also
states where an unresolved test-author repair ends. Each test asserts one statement as a sentence
holding the markers the ticket and spec name: "Test change", "test-author repair", "escalation",
"divergence", "answer", "ruling", "parked", "last repair round".
"""

TEST_CHANGE = r"(?i)\btest change\b"
TEST_AUTHOR = r"(?i)\btest-author\b"
REPAIR = r"(?i)\brepair\w*"
NEGATION = r"(?i)(\b(never|not|no)\b|n't\b)"
ANSWER = r"(?i)\banswer\w*"
# Spec vocabulary for Behaviour 12: "leaves any test file without a spec item, or names any item the
# ticket does not cover"; data flow step 3: "any named item is uncovered".
UNCOVERED_OR_MISSING = (
    r"(?i)(\buncovered\b|\bnot cover|\bdoes(n't| not) cover|\bwithout (a |an )?(spec )?item\b"
    r"|\bno (spec )?item\b)"
)


def test_orchestrator_sends_a_test_change_to_a_test_author_repair(has_sentence_with):
    assert has_sentence_with(("orchestrator",), TEST_CHANGE, TEST_AUTHOR, REPAIR), (
        "no sentence sends a Test change to a test-author repair"
    )


def test_orchestrator_appends_the_test_change_field_to_the_ledger_as_the_finding(
    has_sentence_with,
):
    assert has_sentence_with(
        ("orchestrator", "implement_escalation"),
        r"(?i)\b(test change|field)\b",
        r"(?i)\bledger\b",
        r"(?i)\bfinding\b",
    ), "no sentence appends the Test change field to the implement-tests ledger as the finding"


def test_orchestrator_runs_no_escalation_for_a_test_change(has_sentence_with):
    assert has_sentence_with(
        ("orchestrator", "implement_escalation"), TEST_CHANGE, NEGATION, r"(?i)\bescalat\w*"
    ), "no sentence rules out implement's escalation for a Test change"


def test_orchestrator_makes_a_test_change_with_an_uncovered_or_missing_item_a_divergence(
    has_sentence_with,
):
    assert has_sentence_with(
        ("orchestrator", "implement_escalation"), r"(?i)\bdivergence\b", UNCOVERED_OR_MISSING
    ), "no sentence makes an uncovered or missing item in a Test change a divergence"


def test_orchestrator_carries_out_a_test_change_answer_by_a_test_author_repair(has_sentence_with):
    assert has_sentence_with(("orchestrator",), ANSWER, TEST_AUTHOR, REPAIR), (
        "no sentence carries out the user's test-change answer by a test-author repair"
    )


def test_orchestrator_gives_no_implementer_dispatch_a_test_change_answer(has_sentence_with):
    assert has_sentence_with(
        ("orchestrator",), ANSWER, NEGATION, r"(?i)\bimplementer\b", r"(?i)\btests?\b"
    ), "no sentence keeps the user's test-change answer from an implementer dispatch"


def test_orchestrator_takes_any_other_answer_as_the_ruling_for_the_stop(has_sentence_with):
    assert has_sentence_with(("orchestrator",), ANSWER, r"(?i)\bruling\b"), (
        "no sentence takes a referral answer as the ruling for the stop"
    )


def test_unresolved_test_change_repair_parks_the_open_failures(has_sentence_with):
    # Failure 27: "A test-author repair that does not resolve the change goes through the same end
    # run-tests reaches after its last repair round: each open failure is parked with a ruling, ..."
    assert has_sentence_with(
        ("orchestrator", "implement_escalation"),
        REPAIR,
        r"(?i)(\bnot resolve|n't resolve|\bunresolved\b|\bfails? to resolve)",
        r"(?i)\bchange\b",
        r"(?i)(\bbreaker\b|\blast repair round\b)",
        r"(?i)\bpark\w*",
        r"(?i)\bfailures?\b",
    ), (
        "no sentence ends a test-author repair that does not resolve the change where run-tests"
        " ends after its last repair round, with the open failures parked"
    )
