"""What "moved since that ticket went ready" means at merge time.

Seam: skills/implement/SKILL.md, section "Epic orchestration", wave loop step 4 (ledger, Bundle).
Spec two-level-orchestration, Behaviour 40: "'Moved since that ticket went ready' in 6 means the
target is no longer contained in the ticket branch: the target's current head is not an ancestor of
the ticket's head, the same test as ship's check before a merge. The reference is the target commit
ship's sync merged into the branch, so a commit that landed on the target after that sync counts as
moved, whether it came before or after the `ready` report." Ticket TLO-08 criterion 1: such a
ticket's orchestrator is resumed instead of merged.
"""

ANCESTOR = r"\bancestor\b"
MOVED = r"\bmoved\b"
SYNC = r"\bsync"
# The negation must govern the merge directly: "not an ancestor ... before a merge" is no match.
NOT_MERGED = r"\b(instead of|rather than|does not|do not|never|not|no|without)\s+(merg\w*|a merge)\b"
# The skill states it as a branch: "Moved: resume that ticket orchestrator ...; merge when the report is
# `ready` and the target is then unmoved". Order matters: resume first, then the merge made conditional
# on a later ready. A sentence that merges a moved ticket outright has no resume before the merge and no
# condition after it, so it does not match.
RESUME_MERGE_ON_READY = r"\bresum\w*\b[^.]*\bmerg\w*\s+(only\s+)?(after|once|when)\b[^.]*\bready\b"
NOT_MERGED_AT_MOVED = rf"(?:{NOT_MERGED}|{RESUME_MERGE_ON_READY})"


def test_moved_target_means_its_head_is_not_an_ancestor_of_the_ticket_head(epic_paragraph_with):
    assert epic_paragraph_with(MOVED, ANCESTOR), "no paragraph defines a moved target by the ancestor test"


def test_ancestor_test_is_ships_check_before_a_merge(epic_paragraph_with):
    assert epic_paragraph_with(ANCESTOR, r"\bship\b", r"\bmerg")


def test_moved_is_measured_from_ships_sync(epic_paragraph_with):
    assert epic_paragraph_with(MOVED, SYNC, r"\bship\b")


def test_commit_after_the_sync_counts_as_moved_before_or_after_ready(epic_paragraph_with):
    assert epic_paragraph_with(MOVED, SYNC, r"\bbefore\b", r"\bafter\b", r"\bready\b")


def test_ancestor_moved_target_resumes_the_ticket_orchestrator(epic_paragraph_with):
    assert epic_paragraph_with(ANCESTOR, r"\bresum", r"\bticket orchestrator\b")


def test_moved_target_is_not_merged(epic_paragraph_with):
    assert epic_paragraph_with(MOVED, NOT_MERGED_AT_MOVED), "the moved-target path is not said to skip the merge"
