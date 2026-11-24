"""The cleanup policy is written once, cited by ship and the sweep, and names every removal.

Expected values come from ticket #178 criterion 1 ("it is written in one place, ship and the sweep
cite it, and it names every removal: merged worktrees, idle unmerged worktrees, experiment
subrepos, research scratch, the sweep's scratch cleanup, the dispatch journal's 30-day expiry and
the hooks' per-session state files"), spec epf3-root, Cleanup policy intro ("scratch older than two
days or whose owning process is gone"), Behaviour 22 (30 days) and Behaviour 23 ("The user's
explicit confirmation in the leftover report (the existing two-step confirmation) is the one path
that may remove a dirty worktree").

Seams: skills/setup-skills/cleanup-policy.md read as text; ship's step 13 (`13. **After the
merge**` up to `14. **Report.**`); sweep.py's module docstring.
"""

import pytest

POLICY_FILE = "cleanup-policy.md"

# Each removal the policy names, as the patterns one unit of the policy must all match.
REMOVALS = [
    pytest.param((r"(?<!un)\bmerged\b", r"\bworktrees?\b"), id="merged_worktrees"),
    pytest.param((r"\bunmerged\b|\bnot merged\b", r"\bidle\b", r"\b30\b|\bthirty\b"), id="idle_unmerged_worktrees"),
    pytest.param((r"\bexperiment", r"\bsubrepos?\b"), id="experiment_subrepos"),
    pytest.param((r"\bresearch\b", r"\bscratch\b"), id="research_scratch"),
    pytest.param((r"\bscratch\b", r"\btwo days\b|\b2 days\b|\btwo-day\b|\b2-day\b"), id="sweep_scratch_cleanup"),
    pytest.param((r"\bjournals?\b", r"\b30\b|\bthirty\b"), id="dispatch_journal_expiry"),
    pytest.param((r"\bhooks?\b",r"\bsession\b|\bper-session\b", r"\bstate\b"), id="hook_session_state"),
]


@pytest.mark.parametrize("patterns", REMOVALS)
def test_cleanup_policy_names_each_removal(policy_units, unit_matches, patterns):
    assert unit_matches(policy_units, *patterns), f"the cleanup policy has no unit matching {patterns}"


def test_ship_after_merge_step_cites_the_cleanup_policy(ship_step):
    assert POLICY_FILE in ship_step(13), "ship's step 13 does not cite cleanup-policy.md"


def test_sweep_docstring_cites_the_cleanup_policy(sweep_module):
    assert POLICY_FILE in (sweep_module.__doc__ or ""), "sweep.py's docstring does not cite cleanup-policy.md"


def test_cleanup_policy_gives_dirty_removal_to_the_two_step_confirmation(policy_units, unit_matches):
    assert unit_matches(
        policy_units, r"\bdirty\b", r"\bconfirm", r"\btwo-step\b|\btwo steps\b|\b2-step\b"
    ), "the cleanup policy does not give a dirty worktree's removal to the user's two-step confirmation"
