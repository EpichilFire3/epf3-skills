"""Pause stops every live agent the journal lists, nested ones included.

Spec two-level-orchestration, Behaviour 25: "Pause is unchanged: it stops every live agent the
journal lists, nested ones included." Seam (Bundle round 1, N4): pause's `stop_agents` is every
agent in `summary(path, me)["unfinished"]` whose status is "running"; in-process,
`[a for a in summary(path, me)["unfinished"] if a["status"] == "running"]`. An open agent is
"running" when its recorded (pid, pstart) equals `me` (N3).
"""

ORCHESTRATOR = "aorch129"
IMPLEMENTER = "aimpl129"
DEAD_PIPELINE = "apipe130"


def test_pause_stop_list_holds_the_live_orchestrator_and_its_live_nested_implementer(
    journal, dispatch, doomed, journal_path, me
):
    dispatch(ORCHESTRATOR, "ticket-orchestrator", "Ticket: #129\nRun the chain.", me[0])
    dispatch(
        IMPLEMENTER,
        "implementer",
        "Ledger: .epf3/implement/129.md\nImplement ticket 129.",
        me[0],
        caller=(ORCHESTRATOR, "ticket-orchestrator"),
    )
    dispatch(DEAD_PIPELINE, "test-author", "Ledger: .epf3/implement-tests/130.md\nGo.", doomed.pid)
    doomed.end()

    result = journal.summary(journal_path, me)

    stop_agents = sorted(a["agent"] for a in result["unfinished"] if a["status"] == "running")
    assert stop_agents == [IMPLEMENTER, ORCHESTRATOR]
