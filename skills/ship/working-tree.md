# Ship, working-tree mode

Read from `SKILL.md` (Modes, steps 1 and 3) when the run has uncommitted changes to ship, and not
before. A branch-mode run never reads it.

**Working tree.** Uncommitted changes: `minidiff`'s output, the user's edits, or changes sitting on
a ticket branch. `ship` puts them on the ticket branch, commits them per `commits.md`, then goes
on as branch mode. With no ticket, `manage-tickets` file comes first: no ticket, no commit. The
changes are committed first, then the main checkout is released (`git switch --detach`) and the
branch gets its own worktree `.worktrees/<dir>`, as in branch mode. A fix wave is an
`implementer` dispatch in that worktree, with a stub `.epf3/implement/<n>.md` in the grammar of
`../implement/ledger.md` (`# implement #<n>`, `Status:`, the five header keys) that `ship` writes
in the main checkout first; the main thread
makes no fix itself.

**Step 1, resolve and check out, in this mode.** In place until the commit, then released to its
own worktree (above). `manage-tickets` file when there is no ticket,
then the ticket branch: `git switch -c <type>/<n>-<slug> origin/<target>` carries the changes
when they apply to the target; when git refuses, `git switch -c <branch>` from HEAD, and step
2's sync merges the target in. Record the base.

**Step 3, commit the working tree.** `commits.md`, Committing a working tree, steps
1 to 4. The commits stay local until the merge, so they can still be reshaped.
