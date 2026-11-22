"""The ticket-orchestrator agent definition and its install by setup.

Expected values come from spec two-level-orchestration, Behaviour 12 and the technical constraint
"Only ticket-orchestrator sets the 1-hour cache TTL", and ticket TLO-02 criterion 1: a named agent
`ticket-orchestrator`, pinned to Opus, with exactly the tools Read, Grep, Glob, Bash, Agent and
SendMessage, and no Edit, Write or Skill, a 1-hour prompt cache TTL in its definition, installed
by setup beside the pipeline roles.

SendMessage joins the five original tools by rerun-radius Behaviour 35 ("The ticket orchestrator
can continue an agent it dispatched in the same run with SendMessage") and its acceptance
criterion 1 ("Given the orchestrator's tool list, then it includes SendMessage"), ticket #165.
"""

import importlib.util
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
ORCHESTRATOR = REPO / "agents" / "ticket-orchestrator.md"

SETUP_PATH = REPO / "skills" / "setup-skills" / "setup.py"
_spec = importlib.util.spec_from_file_location("epf3_ticket_orchestrator_setup", SETUP_PATH)
setup = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(setup)

# Spec: "Its prompt cache TTL is set to 1 hour". Ruling in the ledger: these spellings mean 1 hour.
ONE_HOUR = {"1h", "60m", "3600s", "3600"}


def test_ticket_orchestrator_definition_is_named_ticket_orchestrator(orchestrator_frontmatter):
    assert orchestrator_frontmatter.get("name") == "ticket-orchestrator"


def test_ticket_orchestrator_definition_pins_opus(orchestrator_frontmatter):
    model = str(orchestrator_frontmatter.get("model", ""))

    assert "opus" in model.lower(), f"model is {model!r}, not an Opus pin"


def test_ticket_orchestrator_definition_grants_exactly_read_grep_glob_bash_agent_and_send_message(
    orchestrator_tools,
):
    assert sorted(orchestrator_tools) == sorted(
        ["Read", "Grep", "Glob", "Bash", "Agent", "SendMessage"]
    )


def test_ticket_orchestrator_definition_grants_no_edit_write_or_skill(orchestrator_tools):
    granted = set(orchestrator_tools)

    assert not granted & {"Edit", "Write", "Skill"}


def test_ticket_orchestrator_definition_sets_a_one_hour_cache_ttl(orchestrator_cache_ttl):
    assert orchestrator_cache_ttl in ONE_HOUR, (
        f"experimental.cacheTtl is {orchestrator_cache_ttl!r}, not 1 hour"
    )


@pytest.mark.parametrize(
    "role",
    ["implementer", "test-author", "test-triager", "ship-reviewer"],
    ids=["implementer", "test-author", "test-triager", "ship-reviewer"],
)
def test_pipeline_role_definition_sets_no_cache_ttl(role_frontmatter_text, role):
    assert "cacheTtl" not in role_frontmatter_text(role)


def test_setup_installs_the_ticket_orchestrator_definition():
    key = ".claude/agents/ticket-orchestrator.md"

    sources = setup.sources()

    assert Path(sources.get(key, "<not installed>")).resolve() == ORCHESTRATOR.resolve()
