"""The docs say blockers gate the merge, not the build.

Expected values come from ticket #173, its title ("Blockers gate the merge, not the build"), the
user's ruling it quotes ("a blocker gates the merge, never the build ... a blocked ticket builds
while its blocker is still in flight ... and only the merge waits"), and acceptance criterion 7
("`docs/ARCHITECTURE.md` and any doc stating that blockers gate the build say instead that they gate
the merge."). Seams: docs/ARCHITECTURE.md, the whole file, and the doc sections the bundle names:
ARCHITECTURE "Codemap", "Invariants" and "Vocabulary"; docs/CONTEXT.md "Orchestration" and
"Shipping"; README.md "Workflow map"; agents/README.md, the whole file; and
skills/manage-tickets/github.md "Ticket states". The stale-gate scan is Ruling 1 in the ledger.
"""

import pytest


def test_architecture_says_blockers_gate_the_merge_not_the_build(architecture_units, unit_matches):
    assert unit_matches(architecture_units, r"\bblock\w*", r"\bmerge\b", r"\bbuild\w*"), (
        "no unit of docs/ARCHITECTURE.md ties blockers to the merge rather than the build"
    )


@pytest.mark.parametrize(
    "relpath, title",
    [
        pytest.param("docs/ARCHITECTURE.md", "codemap", id="architecture_codemap"),
        pytest.param("docs/ARCHITECTURE.md", "invariants", id="architecture_invariants"),
        pytest.param("docs/ARCHITECTURE.md", "vocabulary", id="architecture_vocabulary"),
        pytest.param("docs/CONTEXT.md", "orchestration", id="context_orchestration"),
        pytest.param("docs/CONTEXT.md", "shipping", id="context_shipping"),
        pytest.param("README.md", "workflow map", id="readme_workflow_map"),
        pytest.param("agents/README.md", None, id="agents_readme"),
        pytest.param("skills/manage-tickets/github.md", "ticket states", id="github_ticket_states"),
    ],
)
def test_doc_section_states_no_blocker_build_gate(section_raw, stale_gates, relpath, title):
    raw = section_raw(relpath, title)
    assert raw.strip(), f"{relpath} has no section `{title}`"
    assert stale_gates(raw) == []
