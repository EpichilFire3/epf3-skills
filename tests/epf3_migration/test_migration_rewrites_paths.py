"""The migration rewrites old working paths in the moved files and in the repo's epf3-written files.

Expected values come from spec epf3-root, Behaviour 32 (inside every moved file, old working paths
are rewritten to new ones in relative and absolute form with one old-to-new table; the same table is
applied to the agent workflow block Onboard wrote into CLAUDE.md and to the agent-litter entry in the
repo's pre-commit config), Behaviour 1 (the new path of `.<name>/` is `.epf3/<name>/`), Failure 43
(an old-format ship ledger, a title other than `# ship #<n>` and no `Status:` line in the header, gets
the title `# ship #<n>`, a blank line, then a `Status:` line carrying the value of the last line of
the file that starts with `Status:`; the rest of the file is unchanged), the agent-litter `files:`
line on the branch, quoted verbatim in the ledger's Bundle, and ticket ER-04 criterion 3.

Seam: `python3 skills/sync-skills/migrate.py <repo>` on a temporary repo laid out the old way
(conftest.py). `<ROOT>` in a case stands for the repo's absolute path.
"""

import pytest

OLD = {
    name: "." + name
    for name in ("ship", "diagnose", "implement", "implement-tests", "research", "recon", "spec")
}

# (id, text written in a moved file, its text after the migration)
REWRITE_CASES = [
    (
        "relative",
        f"See {OLD['ship']}/12.md for the merge.\n",
        "See .epf3/ship/12.md for the merge.\n",
    ),
    (
        "absolute",
        f"Ledger: <ROOT>/{OLD['diagnose']}/d-7.md\n",
        "Ledger: <ROOT>/.epf3/diagnose/d-7.md\n",
    ),
    (
        "two_on_a_line",
        f"{OLD['implement']}/100.md then {OLD['implement-tests']}/100.md\n",
        ".epf3/implement/100.md then .epf3/implement-tests/100.md\n",
    ),
    (
        "backticked",
        f"Read `{OLD['research']}/notes.md` first.\n",
        "Read `.epf3/research/notes.md` first.\n",
    ),
    (
        "already_new",
        "Already at .epf3/ship/12.md\n",
        "Already at .epf3/ship/12.md\n",
    ),
    (
        "longer_name",
        ".shipping/plan.md and .implementation/x.md\n",
        ".shipping/plan.md and .implementation/x.md\n",
    ),
    (
        "worktree_root",
        ".worktrees/fix-100-x/app.py\n",
        ".worktrees/fix-100-x/app.py\n",
    ),
    (
        "trail_folders",
        ".trail/index.json and graft/graph.json\n",
        ".trail/index.json and graft/graph.json\n",
    ),
]

OLD_SHIP_LEDGER = (
    "# Ship 13\n"
    "\n"
    "Branch: feat/13-widget\n"
    "\n"
    "## Review\n"
    "\n"
    "Status: reviewing\n"
    "Round 1 done.\n"
    "\n"
    "## Merge\n"
    "\n"
    "Status: merged\n"
)

CURRENT_SHIP_LEDGER = "# ship #12\n\nStatus: merged\n\nBranch: feat/12-widget\n"

CLAUDE_MD_NEW = (
    "# Example repo\n"
    "\n"
    "Notes the user wrote.\n"
    "\n"
    "## Agent workflow\n"
    "\n"
    "This repo uses the epf3 skills. The session brief lists the lanes; start work through them.\n"
    "\n"
    "- Codebase map: docs/ARCHITECTURE.md (committed) and .epf3/recon/index.md (derived).\n"
    "- Integration branch: main.\n"
)


@pytest.mark.parametrize(
    ("text", "expected"),
    [(text, expected) for _, text, expected in REWRITE_CASES],
    ids=[case_id for case_id, _, _ in REWRITE_CASES],
)
def test_migration_rewrites_old_paths_inside_a_moved_file(old_repo, run_migration, harness, text, expected):
    root = str(old_repo.root)
    old_repo.write(f"{OLD['implement']}/notes/handover.txt", text.replace("<ROOT>", root))

    done = run_migration(old_repo)

    assert old_repo.read(".epf3/implement/notes/handover.txt") == expected.replace("<ROOT>", root), (
        harness.described(done)
    )


def test_migration_rewrites_the_claude_md_agent_workflow_block(old_repo, run_migration, harness):
    old_repo.write(f"{OLD['recon']}/index.md", "# recon index\n")

    done = run_migration(old_repo)

    assert old_repo.read("CLAUDE.md") == CLAUDE_MD_NEW, harness.described(done)


def test_migration_rewrites_the_agent_litter_files_pattern(old_repo, run_migration, harness):
    old_repo.write(f"{OLD['recon']}/index.md", "# recon index\n")

    done = run_migration(old_repo)

    assert old_repo.read(".pre-commit-config.yaml") == harness.PRE_COMMIT_HEAD + harness.NEW_FILES_LINE + "\n", (
        harness.described(done)
    )


def test_migration_brings_an_old_ship_ledger_header_to_the_current_format(old_repo, run_migration, harness):
    old_repo.write(f"{OLD['ship']}/13.md", OLD_SHIP_LEDGER)

    done = run_migration(old_repo)

    assert old_repo.read(".epf3/ship/13.md").splitlines()[:3] == ["# ship #13", "", "Status: merged"], (
        harness.described(done)
    )


def test_migration_keeps_the_rest_of_an_old_ship_ledger(old_repo, run_migration, harness):
    old_repo.write(f"{OLD['ship']}/13.md", OLD_SHIP_LEDGER)

    done = run_migration(old_repo)

    rest = [line for line in old_repo.read(".epf3/ship/13.md").splitlines()[3:] if line.strip()]
    assert rest == [
        "Branch: feat/13-widget",
        "## Review",
        "Status: reviewing",
        "Round 1 done.",
        "## Merge",
        "Status: merged",
    ], harness.described(done)


def test_migration_leaves_a_current_ship_ledger_unchanged(old_repo, run_migration, harness):
    old_repo.write(f"{OLD['ship']}/12.md", CURRENT_SHIP_LEDGER)

    done = run_migration(old_repo)

    assert old_repo.read(".epf3/ship/12.md") == CURRENT_SHIP_LEDGER, harness.described(done)
