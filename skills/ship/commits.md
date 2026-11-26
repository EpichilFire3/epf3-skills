# Commit shape

What goes in one commit, what goes in several, and how each message reads. Read by `ship` when
it commits uncommitted work, and by every skill that commits: `implement` (`worker.md` step 8),
`implement-tests` step 9, the `run-tests` fix workers, and `diagnose` step 11. Trailers, branch names and merge
methods are in `../manage-tickets/github.md` and are not repeated. The sources for every rule are
in `.epf3/research/ship.md`.

## The unit

**One logical change per commit.** The subject says it without "and", and `git revert <sha>`
alone would undo one thing a person could name. (git SubmittingPatches, the kernel's "Separate
your changes", OpenStack, Conventional Commits)

**Every commit stands alone.** With HEAD reset to it, the tree builds, the suite that existed at
that point passes, and it is safe to deploy. A commit that is not says why in its body.
(gitworkflows, the kernel's bisect rule, GitHub's Victoria Dye, Zulip)

**A ticket is one merge.** Its commits land in one merge commit, which is the ticket's revert
handle: `git revert -m 1 <merge>`. Each commit inside is a finer handle, and a bug fix kept apart
from a refactor can be cherry-picked with `-x` onto a hotfix branch. Both levels only work when
the commits are shaped by the rules below.

## Apart

Each of these is its own commit, landed before the change that needs it, in this order:

1. **A refactor, rename or restructure that changes no behaviour.** The behaviour change comes
   next and is smaller because of it. Structure is cheap to revert and behaviour is not, so the
   two never share a commit. Renaming a local you are already editing is the one exception.
   (Google "Small CLs", OpenStack, Chromium, Kent Beck's *Tidy First?*)
2. **A file move or rename, with no edit to the moved code,** so history follows the file.
   (kernel, Zulip)
3. **Formatting or whitespace** across lines the change does not otherwise touch. The hooks
   check only added lines, so a touched file is never reformatted as a side effect. (OpenStack)
4. **A dependency added, removed or bumped, with its lockfile.** The code that uses it is the
   next commit. The message says why the dependency changed. (Kubernetes vendor rule)
5. **A migration, one thing each:** create, backfill, or drop, never two. Destructive schema is
   expand and contract across tickets and releases (add; move reads and writes; drop later),
   never one commit. Every migration has a working down, or a comment saying why it cannot.
   (GitLab migration guide, Fowler and Sato's Parallel Change, `implement` D31)
6. **`docs/ARCHITECTURE.md` from a recon refresh** when the code it describes is already
   committed: `docs(architecture): <what moved>`. When the code is not yet committed, the map
   change goes in the commit that caused it.

## Together

Never split across commits:

- A change and every file it regenerates (`schema.gql`, `openapi.json`, typings). The tree has to
  build at every commit. (`implement` D30)
- A manifest change and its lockfile.
- A behaviour change, its error handling, and the doc lines that describe it. (Zulip, Simon
  Willison)
- A shape change and every caller of it, with the old shape deleted. No commit where half the
  callers use the old one. (core rule 9)
- The `Closes: #<n>` trailer and the commit that makes the last acceptance criterion true.

**Tests.** The canonical rule puts tests in the same commit as the code (Google, Zulip, LLVM).
This pipeline separates them on purpose: `implement` commits the code and `implement-tests`
commits a blind suite in its own `test(<scope>):` commit, because an author who saw the code
catches fewer of its faults (`implement-tests` decision 2). Bisection still holds: the code commit
passes the suite that existed before it, and the test commit adds tests that pass. Never commit a
failing test. (Jason Swett, Olaf Alders)

**Small is one commit.** Under about 50 changed lines across fewer than four files, with nothing
from the Apart list, one commit is right. Splitting too finely is its own failure: a commit that
does not build alone, or leaves an import dangling, is worse than a larger one. (gstack `/ship`,
nickcrew `atomic-commits`)

## Committing a working tree

1. **List.** `git status --porcelain`, `git diff`, `git diff --cached`. One line per changed path:
   what changed and which rule above it falls under.
2. **Plan, before staging anything,** into the ledger:

   ```
   COMMIT 1  refactor(reports): extract the month window into ReportPeriod   src/reports/period.ts, src/reports/reports.service.ts
   COMMIT 2  feat(reports): filter the register by financial year         src/reports/reports.service.ts:hunks 2-3, src/reports/dto.ts
   ```

3. **Stage each commit by path:** `git add -- <path> ...`. When one file holds hunks for two
   commits, `git add -p` is interactive and unavailable here. Write the file's diff to the
   scratchpad, cut it to this commit's hunks, and stage that:
   `git diff -- <path> > <scratch>/c1.patch`, edit, `git apply --cached <scratch>/c1.patch`.
   Confirm with `git diff --cached --stat` against the plan line.
4. **Commit** with the message below. The hooks run. When one fails, the commit did not happen:
   fix what it reported, stage again, commit again. Never `--amend` past a failed hook (it would
   rewrite the previous commit) and never `--no-verify`.
5. **Check each commit stands alone,** for a series of two or more, before the merge. For
   every commit but the last, a detached worktree at that commit with the dependency directory
   linked from the checkout, then the stack profile's type check (a collect-only run where the
   repo has no type check; never a test run, and never a suite on an intermediate commit). The scratch worktree sits under
   the worktree root with a role name, its path goes into the ledger of the skill running the
   step the moment it is made (`../implement/ledger.md`, Body), and the step removes it:

   ```bash
   main=$(dirname "$(git rev-parse --path-format=absolute --git-common-dir)")   # the main checkout
   git worktree add --detach "$main/.worktrees/scratch-<sha7>" <sha>
   echo "Worktree: scratch $main/.worktrees/scratch-<sha7>" >> <ledger>   # absolute path, main checkout
   ln -s "$PWD/node_modules" "$main/.worktrees/scratch-<sha7>/node_modules"     # or the venv
   (cd "$main/.worktrees/scratch-<sha7>" && <type check command>)
   git worktree remove "$main/.worktrees/scratch-<sha7>"
   ```

   The last commit is the tree `ship` already verified in full. A commit that fails alone is
   merged into its neighbour by reshaping (below). It is never merged broken.
6. `git log --oneline origin/<target>..HEAD` matches the plan. `git status --porcelain` shows
   nothing but ignored agent directories.

## Reshaping

Only commits that are on no branch of origin: `git rev-list HEAD --not --remotes=origin`.
Ticket branches are never pushed (`../manage-tickets/github.md`, Branch flow), so every commit
on one stays reshapeable until `ship` merges it. To regroup, `git reset --soft <parent of the
first commit to reshape>` and commit again from a new plan. `git rebase -i` is unavailable here
and never needed.

Never once a commit is on origin. A commit on GitHub is on its issue's timeline through the
`Refs:` trailer, and rewriting it leaves the timeline pointing at a commit no branch holds. A
shape problem in such a commit is reported as advisory and fixed forward, never by force.

## The message

**Subject**, in the repo's style, read once per run from
`git log origin/<target> --no-merges -50 --format=%s` (`implement` D28; D4 lets the repo decide
commit style):

- Conventional where most of those subjects are: `<type>(<scope>)!: <summary>`, the type from
  `feat fix perf refactor docs test build ci chore style revert`, the scope the module, `!` for a
  breaking change. (Conventional Commits 1.0)
- Otherwise the imperative sentence those repos use: capitalised, no trailing period, "Serve CHA
  and Master AWB from their columns in the register".
- Either way: 72 characters at most, imperative ("If applied, this commit will ..."), naming the
  change rather than the ticket. (Chris Beams, Tim Pope)

**The type is a claim the reviewer checks.** `feat` adds behaviour a user or caller can observe,
`fix` corrects behaviour that was wrong, `refactor` changes no behaviour, `perf` changes speed and
nothing else. A `refactor` that changes what a test observes is mislabelled. The type also sets
the next release version (`../devops/release.md`), so `feat` against `fix` is a semver decision.

**Body**: why, never a narration of the diff. The problem, why this way, and what was considered
and dropped. (git SubmittingPatches) Required once a commit changes 30 or more lines across three
or more files (GitLab). A fix names the cause that was confirmed, not the symptom. Wrapped at 72,
plain ASCII.

**Footer**, the last paragraph, one per line: `BREAKING CHANGE: <what breaks>` when there is one,
then `Refs: #<n>` or `Closes: #<n>`, then the co-author line the project requires. A revert is
`revert: <subject of the reverted commit>` with the reverted SHA in the body and the trailer of
the ticket it serves.

**A bug fix from `diagnose`** has a longer body (`Root cause`, `Expected`, `Why this fix`,
`Origin`, `Escaped`) and a `Fixes:` trailer naming the introducing commit, before `Refs:`. Its
regression test goes in the same commit as the fix: a regression test pins an observed failure,
not a spec written before the code, so the blind-suite reason for keeping tests apart does not
apply. `../diagnose/fixing.md`, The commit.

```bash
git commit -F - <<'EOF'
fix(kpi): count resent pages once in the monthly total

The resend job re-extracts pages that were billed in the first pass, and
the total summed both extractions. The total now keys on the page, so a
resend replaces its first extraction instead of adding to it.

Closes: #412
Co-Authored-By: <as the project requires>
EOF
```

## Staging

By path, always. Never `git add -A` or `git add .`, which sweep in `.env` files, ledgers and
scratch. The `agent-litter` hook is the backstop, not the method.
