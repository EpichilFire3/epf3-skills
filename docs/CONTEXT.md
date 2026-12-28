# Glossary

Terms used across the epf3 skills. Definitions only.

## Restarts and recovery

**Window reload.** VS Code's "Developer: Reload Window". The extension host restarts; the VS Code
application stays up.

**Full restart.** Quitting VS Code and launching it again, including the relaunch an update does.
Not the same as a window reload.

**Dispatch.** One call to the Agent tool, identified by the agent ID the harness gives it.

**Pipeline dispatch.** A dispatch whose agent is a pipeline role (implementer, test-author,
test-triager, ship-reviewer, visual-reviewer, ui-tester, spec-reviewer, experimenter, debugger,
clean-room-documenter, clean-room-reviewer). It belongs to the skill that sent it and is recovered by retyping that
skill's command.

**Ad hoc dispatch.** Any dispatch that is not a pipeline dispatch: Explore, research, a
general-purpose agent. Recovered by continuing the agent by its ID.

**Workflow run.** One call to the Workflow tool, identified by its run ID. Not a dispatch; recovered
by relaunching it from its run ID in the session that started it.

**Dispatch journal.** The per-session, append-only record of dispatches starting and stopping,
written by hooks whether or not the user paused.

**Dispatch binding.** The ledger an implementer's dispatch handed it, keyed by the agent's ID and
found in the dispatch journal or, failing that, in the agent's own transcript. It decides which
worktree, ledger and worker sidecar are the implementer's.

**Unfinished dispatch.** A dispatch with no stop line and no handled line in the journal after its
latest start line. A stopped-by-pause line does not finish it, and neither does a stop line while
it waits on a background shell it started since its last report.

**Handled.** Marked in the journal as dealt with without the agent finishing: handed back by
`/recover` as a command to retype, could not be recovered, relaunched (a workflow run), dropped,
or a workflow run `/pause` found already finished.

**Pause.** The `/pause` command: stop sending new dispatches, deal with the running ones, and tell
the user it is safe to restart.

**Recover.** The `/recover` command: read the dispatch journal and pick up every unfinished
dispatch, after a pause or after a restart nobody planned.

**Orphan process.** The Claude process from before a restart that is still running after it.

## Models

**Pin.** The `model:` (and `effort:`) in an agent's frontmatter. What a dispatch runs on when it
names no model.

**Named model.** The `model` passed on one Agent call. It beats the pin.

**Model table.** The one list of dispatch kinds that name a model, each row a role, a dispatch
kind and the model it names. A pipeline dispatch names a model only by a row.

**Escalation.** A dispatch named a stronger model than the work would otherwise get, licensed by
evidence from a failed attempt on the same work (a `blocked` report, a failed fix wave, a run-tests failure that persisted), never by a
prediction about the work.

**Step-down.** A dispatch named one model below the pin for narrow re-work over work a pinned run
already did: a scoped re-review, a test repair.

**Kind of work.** What a dispatch delivers, which decides its model: reasoning (a decision,
ruling, review or root cause) and implementation design (a plan, interfaces, a test design from a
spec) run on Opus; information gathering (facts, search results, a digest for someone else to
reason over) and implementation (edits that carry out a settled design or a named finding) run on
Sonnet. Classified by the deliverable, never by how hard the work looks.

## Shipping

**Merge gate.** The conditions under which `ship` merges a ticket branch without being asked: both
review axes approved or every blocking finding addressed (a Standards-axis finding given a ruling
at the breaker counts as addressed, which a Standards `Bugs` finding never is), no Spec-axis finding or `SPEC` divergence open, the suite green on this tree (in this run, in the ship run that reported this
head ready with the target unchanged since, or in the `run-tests` round that recorded this tree
green), and no CI readiness row that needs the user.

**Deploy stop.** `ship` stopping at `ready, awaiting review`, with the merge gate held, because the
merge would trigger a deploy from a push to `main`. A deploy from a push to `development` is not a
deploy stop. Passed only by the user's `merge`.

**Skill override.** The `skillOverrides` entries setup writes into a repo's
`.claude/settings.local.json`, `ship-local` and `steward` set to `off`. With them, epf3's `/ship`
replaces Claude Code's bundled `/ship` (`ship-local`) and `/steward` in repos where the skills are
installed; without them the bundled one takes the name. Setup adds an entry only when it is absent.
Setting the two entries to `on` brings the bundled commands back and lasts: setup keeps a value it
finds. Removing them works only until the next setup run, which adds them again. The entries
alone turn the bundled `/ship` off but leave it holding the name, so setup also writes
`"disableBundledSkills": true`, which frees it and turns off every skill bundled with Claude Code.
Setting it to `false` brings them back; setup keeps a value it finds.

**Fix wave.** One round of fixes sent out together. A review fix wave carries reviewer findings; a
ship run has at most two. A static fix wave carries only hooks, format, lint or type check
failures and gets no re-review. A ship run has at most five fix waves in all.

**Handover.** What a fresh re-reviewer is given instead of the first reviewer's context: the first
review block, the findings sent to the fix wave, the rulings, the fix diff and its range, and the
path of the review package for context.

**Ruling.** `ship`'s written decision on a finding: `Ruling: what - why - cost if wrong`. Used to
dismiss a finding whose evidence does not hold, and to overrule a Standards finding left open at
the breaker, a `Bugs` finding excepted.

**Breaker.** The point after the last fix wave and its re-review where open findings stop
looping. Spec-axis findings and Standards `Bugs` findings (a bug with a named triggering input) hold
there; other Standards findings get a ruling.

**Held.** A ship status: the merge stopped on something a person must resolve before it can go
ahead: a Spec-axis finding, a Standards `Bugs` finding or a `SPEC` divergence at the breaker, a review axis `not run`, a static failure still open after five fix waves, or a CI
readiness row that needs the user. Not the same as a deploy stop, which is `ready, awaiting review`
and is passed by the user's `merge` alone.

## Orchestration

**Main thread.** The session the user types into, as opposed to a dispatched agent. It runs on the
session's model and carries the whole conversation in its context.

**Leaf work.** Work that carries out a settled decision or gathers material someone reasons
over, the main thread included: implementation, information gathering, and bookkeeping (ledger writes, ticket,
label and PR writes). Not reasoning or implementation design.

**Epic orchestrator.** The main thread while it runs `/implement epic <e>` or one-shot's build
stage: it sequences waves, dispatches one ticket orchestrator per ticket, answers referrals and
merges. A role of the main thread, not an agent.

**Ticket orchestrator.** The `ticket-orchestrator` agent: it runs one ticket's chain up to
`ready, awaiting review`, or to `waiting`, by dispatching the pipeline roles. It writes no code,
tests, verdicts or reviews; it runs the stage's bookkeeping itself. Not a pipeline role.

**Referral.** A gate a ticket orchestrator hands up to the epic orchestrator instead of deciding
it. The epic rules on it or asks the user. Not an escalation, which is a model term.

**Waiting.** The status of a ticket built and green while a blocker is open and not `done`: a
blocker gates the merge, never the build. The ticket orchestrator reports `waiting` before any
review, and ship's `waiting on #<b>` is the same stop. Not a stop that needs a person: the epic
orchestrator resumes the ticket once every blocker is `done`.

**Auto mode.** A mode of brainstorm, typed `/brainstorm auto`: the rounds run as usual, but every
question takes its recommendation without waiting, logged as `[round <n>, auto]`. A brainstorm
mode only, not a whole-pipeline run (that is one-shot, whose design stage uses it). Not Claude
Code's permission mode of the same name.

## Test checks

**Hygiene check.** The script `check-test-hygiene.py`: banned tokens, tests without assertions,
broad excepts. Run as the test-author's Stop hook and as five of the test-unslop pass's sensors.
The Stop-hook run reads a skip licence's form only; the run in the test-unslop pass, given the
ticket's `Covers` line, also checks the cited item is covered.

**Skip licence.** The reason of a test skip citing a spec item in the form of a ticket's `Covers`
line (`Behaviour <n>`, `Failure <n>`). The one skip the hygiene check allows.

**Test change.** The field of an implementer's `blocked` report naming each existing test file its
fix needs changed and the spec item that requires it. Handled by a test-author repair, never by an
implementer.

**Test-unslop pass.** `run-tests`' 20-sensor pass over new and changed tests
(`unslop-tests.md`), the hygiene check included. Not the same as the hygiene check alone.

## Suite runs

**Radius run.** A test run over the tests a change can reach, selected by rule from the diff,
with the rule that picked each test recorded. Not the ticket's whole test set.

**Always-run list.** Tests every radius run over a source change includes, because nothing in
the diff reaches what they read: tests that read the repo's source or data as text.

**Wide run.** The repo's fast whole-tree command, such as the suite without its slow tests: the
widest run that ticket work and merges into the integration branch get.

**Full run.** The whole suite, slow tests included, run only before a merge into main, through
the slot wrapper. In parallel when the stack's runner supports it.

**Suite history.** The per-repo record of radius, wide and full runs: date, ticket, sha, tree,
run kind, outcome, test count, workers and wall time. A stage reuses a result recorded for its
tree instead of running again.

**Growth flag.** A report line saying the suite's wall time grew more than 10% over its baseline:
the latest full run with the same worker count on an ancestor of the tree. Never a gate.

**New-test time.** The summed durations of a ticket's own test files in its first radius run.

**Parallel-unsafe test.** A test that fails in a parallel wide or full run and passes when rerun
serially.
A `HARNESS` verdict, not a failure of the ticket.

## Machine

**Machine.** This WSL instance, not the Windows host.

**Live session.** A Claude process running on the machine right now, found in `/proc`, whatever
repo it is in and whether or not that repo is onboarded.

**Machine level.** How loaded the machine is: **calm** (nothing is said or held), **busy** (a line
is said to whoever starts heavy work) or **strained** (a busy line, and a heavy command waits for a slot as
it does on every level). Not an escalation, which is a model term.

**Heavy command.** A command run through the slot wrapper: a full suite, a build, an experiment
harness. A targeted test run while iterating is not one.

**Slot.** One share of the machine's capacity for heavy commands. A heavy command holds one slot,
or the number it declares, no more than available memory covers at the per-worker budget
(`worker_mem_gb`, default 2 GB). A heavy command with no slot or no memory free waits, on every
machine level, and never runs beside a holder without one.

**Leftover worktree.** A registered worktree of a repo that is still on disk after its work
stopped and the cleanup policy kept it: dirty, locked, or clean and unmerged and idle under 30
days. A clean merged one goes at the merge or the next session start, and a clean unmerged one
idle 30 days or more goes at a session start with its branch kept. The rest wait for the user: a
clean one for their word, a dirty one for two confirmations, and a locked one, left in place and
listed, until they unlock it.

**Cleanup policy.** The one written statement of what epf3 removes unasked, what it only reports
and who does each (`skills/setup-skills/cleanup-policy.md`). `ship` and the session-start sweep
cite it and never restate it.

## Working paths

**Main checkout.** The repo's own working tree, the one the user opened, as opposed to a worktree
made from it: the parent of git's common directory. An agent working in a worktree finds it from
there (`git rev-parse --git-common-dir`), and writes its ledger and every other working file there
by absolute path.

**Working root.** `.epf3/` at the top of the main checkout. Holds every working folder. Gitignored,
by the region Install writes, so a skill added later adds no ignore line.

**Working folder.** One skill's folder under the working root, named without a leading dot:
`.epf3/ship/`, `.epf3/spec/`. Holds that skill's ledgers and working files. Never inside a worktree.
The list of them, the working root, the worktree root and the main-checkout lookup are
`skills/setup-skills/hooks/paths.py`, the one definition every hook and script loads.

**Worktree root.** `.worktrees/` at the top of the main checkout, where epf3 makes every worktree
with `git worktree add`, named after its branch with each `/` replaced by `-`, or with a role name
(`merge-<n>`, `diagnose-<id>`, `baseline-<slug>`, `scratch-<sha7>`) when it holds no branch. Not
under the working root. Claude Code's own `.claude/worktrees/` is not used: `isolation: worktree`
is refused.

**Ledger.** A working file that records one run's state, with a `Status:` line. Lives in a working
folder of the main checkout, never inside a worktree; grammar in `skills/implement/ledger.md`.

**Migration.** The one-time move of a repo's old top-level working folders (one dotted folder per
skill) under the working root, run by `/sync-skills` in the repo it runs in (`skills/sync-skills/migrate.py`).
It refuses while a live session, a running run ledger or an unfinished dispatch is in the repo, and
its old-to-new table is the one place a tracked file names an old path.

**Worker sidecar.** The file `.epf3/implement/<n>.workers`, in which the implementer's wide run records
the worker count it got. One of the three paths the implementer may write outside its worktree, with
its ledger and its visual folder.

**Skip licence.** A spec item, named in a test skip's reason, whose behaviour requires the test to
skip under a condition (no git history, a missing runner). A skip is allowed only with one, and
only for an item the ticket covers.

## Tools

**epf3 tool.** A Claude Code add-on in its own folder under `tools/`, with its own installer and
uninstaller. Not a harness tool such as the Agent tool.

**Installed tool.** An epf3 tool that has been set up on this machine. A tool in `tools/` that was
never set up here is not one.

**Tool stamp.** The git tree hash of an epf3 tool's folder, recorded when the tool is installed.
An installed tool whose stamp differs from the folder's current tree hash is out of date.

## Visual design

**Token set.** The closed list of values a product repo's UI may use for spacing, type size,
colour, radius, shadow and motion, defined in the repo's own theme file (a Tailwind `@theme` block
or CSS custom properties). Not a second token file.

**Off-scale value.** A written or rendered spacing, type, colour or radius value that is not in
the token set.

**Design doc.** `docs/DESIGN.md` in a product repo: the prose half of its design system. It says
which surface purpose and density each kind of screen takes, records the visual direction, and
says what each token is for. The values live in the token set. Not a brainstorm design and not a
spec.

**Surface purpose.** What a screen is for, which sets how much visual risk it takes: operate
(product UI: restraint, density decided in pixels), persuade (marketing: one bold move) or read
(content: measure and rhythm). Not brainstorm's or ship's `Mode:`.

**Visual change.** A change whose diff touches a component file (`.tsx`, `.jsx`, `.vue`,
`.svelte`, `.astro`), markup (`.html`) or a stylesheet (`.css`, `.scss`, `.sass`, `.less`).
It is what makes ship run the visual audit and the Visual axis.

**Preview command.** The optional line in a product repo's Agent workflow block naming the
command that serves its UI locally. Without it, nothing renders the UI.

**Visual audit.** The script that starts the preview command, renders each listed screen and
state at fixed widths, measures the result (off-scale values, overflow, overlap, contrast, target
size, accessibility violations) and writes a report with screenshots. Evidence, like a suite run.

**Visual axis.** ship's third review axis, beside Standards and Spec, run on a visual change.
Judged by the visual reviewer from the visual audit's output. Not the `DESIGN` route tag, which
is the Fix axis saying a fix cannot be right in the current design.

**Visual reviewer.** The `visual-reviewer` agent. It reads the visual audit's report and
screenshots and judges them against the design doc and the visual profile. It reads only: it
never renders, runs code or fixes.

**Tester.** A `ui-tester` agent that uses the running app as one kind of person would, clicking and
typing, during `ship` on a visual change, and reports what broke and what confused it. Its findings
are checked by a second one and gate nothing. Not the test-author, which writes tests from a ticket
without seeing the code.

**Visual profile.** The implement goal profile for visual rules (spacing, hierarchy, type, state
matrix, surface purpose, refuse list), loaded after the frontend profile on a visual change.

**Screens table.** The table in the design doc that lists every screen the visual audit renders:
its route, surface purpose and states, and how each state is reached.

**Audit exception.** A row in the design doc telling the visual audit to accept the findings
of one check on the element or part of the page it names: the narrowest selector, the check, and the
reason. Never the whole page. Reviewed like
code when a diff adds it.

**Stress pass.** The visual audit's second render of each screen with long, unbreakable and
non-Latin text, and right to left where the design doc names right-to-left users. Its findings
are advisory.

## Setups

**Full setup.** A project where `/setup-skills` installed the skills with their hooks, ticket rules
and map.

**Vibe mode.** Working with the rules as advice. Its two hard stops are a leaked secret and a
force-push over main. It comes from the vibe setup, or for one session from `/vibe` in a project
with no epf3 setup.

**Vibe setup.** A project where `/setup-skills vibe` installed a smaller set of skills and no
enforcing hooks beyond the two hard stops. It can move up to the full setup, never the other way.

## Open items

**Open item.** A question, permission or step that a session needs from the user before it can go
on. It closes when the user replies in that session or dismisses it, never when background work
wakes the session.

**Status board.** The VS Code panel that lists open items across every project. Not a visual option
board, which holds design options side by side.
