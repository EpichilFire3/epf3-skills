"""to-spec and to-tickets read the glossary and ADRs from the brainstorm's worktree when its ledger
names one.

Ticket #192, What to build item 2 and acceptance criterion 3: when the ledger
`.epf3/brainstorm/<slug>.md` names a `Worktree:`, read `docs/CONTEXT.md` and `docs/adr/` from that
worktree instead of the main checkout.

Seams: skills/to-spec/SKILL.md, section "Writing rules", the "Vocabulary is fixed" paragraph; and
skills/to-tickets/SKILL.md, section "Process", numbered step 1. The rule is the same in both, so each
test runs once per seam.
"""

import pytest

READERS = ["to-spec-vocabulary-is-fixed", "to-tickets-process-step-1"]

WORKTREE_LINE = r"\bWorktree:"
BRAINSTORM_LEDGER = r"\.epf3/brainstorm/<slug>\.md"


@pytest.mark.parametrize("seam", READERS, ids=READERS)
def test_glossary_read_follows_the_ledger_worktree_line(glossary_reader_units, matching, seam):
    units = glossary_reader_units[seam]

    assert matching(units, WORKTREE_LINE, r"docs/CONTEXT\.md") != []


def test_glossary_read_names_the_brainstorm_ledger_in_to_tickets(glossary_reader_units, matching):
    units = glossary_reader_units["to-tickets-process-step-1"]

    assert matching(units, BRAINSTORM_LEDGER, WORKTREE_LINE) != []


def test_to_spec_names_the_brainstorm_ledger_and_its_worktree_line(
    glossary_reader_units, to_spec_input_gate_units, matching
):
    # The ledger path may stand in to-spec's Input gate section; the Vocabulary paragraph must then
    # carry the Worktree: line the glossary read follows.
    vocabulary = glossary_reader_units["to-spec-vocabulary-is-fixed"]

    assert matching(vocabulary, WORKTREE_LINE) != []
    assert matching(vocabulary + to_spec_input_gate_units, BRAINSTORM_LEDGER) != []


@pytest.mark.parametrize("seam", READERS, ids=READERS)
def test_adrs_are_read_from_the_worktree_too(glossary_reader_units, matching, seam):
    units = glossary_reader_units[seam]

    assert matching(units, r"docs/adr", r"\bworktree\b") != []
