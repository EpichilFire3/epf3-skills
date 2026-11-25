# Ship, the deploy and ready stop

Read from `SKILL.md` step 12 when a deploy stop applies and the user has not said `merge`, or the
user gave `ready`, and not before. A run that merges never reads it. What makes a merge a deploy
stop is `checks.md`, Deploy stop.

Do not merge. Record the stop reasons beside the head in the ledger's hand-over: `deploy`
or `ready`, or both, since `ready` on a deploying push is still a deploy stop for the later
bare `/ship <n>`; the refused-push retry (`moved-target.md`) records `moved`, the third reason. The
ticket stays `in-progress`. Report `ready, awaiting review`, with the reason line
(`Stopped  merge triggers a deploy: <pipeline and step>`, or `Stopped  ready, as asked`; when
both apply, write the deploy line),
the review command (`git diff origin/<target>...<branch>`, or `.epf3/ship/<n>.diff`) and what
merging deploys, and stop. The worktree and the branch stay in case review asks for
changes; a commit made after this needs a fresh `/ship <n>`, which re-runs every check and
reviews the change since, per step 6, A later run (`resume.md`).
