# Agents

These files do nothing on their own. `setup-skills` Install links each one into a repo's
`.claude/agents/` and every skill into `.claude/skills/`. Nothing is committed to the repo.

The `test-author` and `debugger` files carry `hooks:` in their frontmatter that run a
script from a linked skill: `"$CLAUDE_PROJECT_DIR/.claude/skills/<skill>/hooks/<script>"`, with
`python3` or else `python`. The `PreToolUse` guards of `implementer`, `test-author` and `ui-tester`
are not in their frontmatter: `skills/setup-skills/hooks/guards.py`, the one `PreToolUse` hook setup wires, runs
them by the call's `agent_type`, in the same process as every other guard setup wires for that call.
Three ways a guard silently does not fire: the skill is not linked, the repo was wired before
`guards.py`, or the repo folder is not trusted (Claude Code skips hooks from an untrusted folder and
says so only in its debug log; checked 2026-09-17).
`skills/setup-skills/hooks/guard-dispatch.py` refuses to dispatch these four agents in each
case.

| File | Overrides a built-in? | Activate when |
|---|---|---|
| `Explore.md` | yes, replaces `Explore` | the `recon` skill is discoverable, or its `skills: [recon]` frontmatter dangles |
| `spec-reviewer.md` | no, new agent | before the first `to-spec` run, or that skill's review dispatch fails |
| `experimenter.md` | no, new agent | before the first `experiment` run, or that skill's dispatch fails |
| `implementer.md` | no, new agent | before the first `implement` run, or that skill's dispatch fails |
| `test-author.md` | no, new agent | before the first `implement-tests` run; the skill refuses to dispatch without it. Install links its two hook scripts |
| `test-triager.md` | no, new agent | before the first `run-tests` run that has a failure domain |
| `visual-reviewer.md` | no, new agent | before the first `ship` run on a visual change in a repo with a Preview command; without it the Visual review is `not run` and holds nothing |
| `ui-tester.md` | no, new agent | before the first `ship` run that runs testers; without it the testers line is `not run` and holds nothing. Install links its hook script |
| `ship-reviewer.md` | no, new agent | before the first `ship` run; the skill stops before the hand-over without it. `diagnose` needs it too, for the Fix axis, and stops before the commit without it |
| `ticket-orchestrator.md` | no, new agent | before the first `/implement epic <e>` or one-shot build stage; not a pipeline role |
| `debugger.md` | no, new agent | before the first `diagnose` run; the skill stops before dispatching without it. Install links its `Stop` hook script |
| `clean-room-documenter.md` | no, new agent | before the first `clean-room` run; the skill stops without it. Its barrier is the settings-level `guard-quarantine.py`, not a frontmatter hook |
| `clean-room-reviewer.md` | no, new agent | with the documenter; the skill stops before release without it |

## Models and effort

Each role's pin is the `model:` line in its definition. A role that guards a judgement call also
pins `effort: high`, so the session's effort setting does not reach it.

| Role | Pin | Effort pin |
|---|---|---|
| `implementer`, `experimenter` | Sonnet | none |
| `ui-tester` | Sonnet | medium |
| `ticket-orchestrator` | Sonnet | none; 1-hour cache TTL (`experimental.cacheTtl`) |
| `test-author`, `ship-reviewer`, `visual-reviewer`, `spec-reviewer`, `test-triager`, `debugger`, `clean-room-documenter`, `clean-room-reviewer` | Opus | high |

A dispatch that names a model other than the pin does it by a row of `MODEL_TABLE` in
`skills/setup-skills/hooks/guard-dispatch.py`. The rows are not listed here.

---

## `Explore.md` — override of the built-in `Explore`

### How overriding works

A subagent named `Explore` **replaces** the built-in; it does not sit alongside it. Same-name
resolution picks exactly one definition, highest precedence first:

| Priority | Location |
|---|---|
| 1 | Managed settings (org-wide) |
| 2 | `--agents` CLI flag (session only) |
| 3 | `.claude/agents/` (project) |
| 4 | `~/.claude/agents/` (user) |
| 5 | Plugin `agents/` directory |

The harness's own dispatch nudge is generated as `subagent_type=${agentType}` against the literal
string `"Explore"`, so an override inherits the built-in's traffic rather than competing with it.

**Unverified:** the built-in registers as `Explore` (capitalized) while the frontmatter docs
describe `name` as "lowercase, hyphens only". If casing turns out to matter, `Explore` may
register as a second agent instead of replacing. Check `/agents` after installing — one entry
means it replaced, two means it duplicated.

### What the built-in actually is

Extracted from the compiled Claude Code binary.

```js
{ agentType: "Explore",
  whenToUse: <description>, whenToUseLean: <short description>,
  disallowedTools: [Agent, Artifact, ExitPlanMode, Edit, Write, NotebookEdit],
  source: "built-in", baseDir: "built-in",
  model: "inherit", omitClaudeMd: true,
  getSystemPrompt: () => ... }
```

**Hooks: none. Plugins: none. MCP servers: none. Preloaded skills: none. `maxTurns`: unset.**
The built-in declares no lifecycle wiring of its own. Everything that shapes its behaviour lives
in the harness around it:

| Wiring | Mechanism | Survives an override? |
|---|---|---|
| **CLAUDE.md stripped** | `omitClaudeMd: true` on the config object. Only ever set on `source: "built-in"` definitions; never parsed from frontmatter. | **No** — a custom Explore *loads* CLAUDE.md. This is the point of the override. |
| **Git status stripped** | `agentType === "Explore" \|\| agentType === "Plan"` — keyed on the **name**, not the config. | **Yes** — you keep the saving for free. |
| **Model cap** | `model: "inherit"`, capped at Opus for first-party. The cap function returns early unless `source === "built-in"`. Disabled by `CLAUDE_CODE_DISABLE_EXPLORE_INHERIT_CAP`. | **No** — a custom agent is uncapped, so set `model` explicitly. |
| **Dispatch nudge** | System-prompt line: *"For broad codebase exploration or research that'll take more than 3 queries, spawn Agent with subagent_type=Explore."* Threshold is a constant, `3`. | **Yes** — retargets to your agent. |
| **Tool set** | No `tools` field, so it inherits all subagent tools minus the six denied. | Replicated in this file's `disallowedTools`. |
| **Full prompt replacement** | The markdown body *is* the system prompt — the Claude Code default is not prepended. | The body states the read-only rule itself for that reason. |

### What this override changes

1. **Loads `CLAUDE.md`** (unavoidable side effect, and the reason to do this at all) — it is how
   the agent learns the recon map exists. Keep `CLAUDE.md` small and put a *pointer* there, not
   the map.
2. **`skills: [recon, trail]`** — preloaded, since the built-in cannot discover skills. `trail`
   routes the structural questions (callers, what a change reaches) to `LSP` and the trail MCP
   server, which the inherited tool set already includes.
3. **`model: sonnet`** instead of inherited-Opus. The map does the narrowing, so a cheaper model
   suffices. Haiku becomes viable as the map matures.
4. **Map-first search order**, plus an instruction to report map/code disagreements — which is
   what makes "the map is only a pointer" enforceable rather than aspirational.

The rest of the prompt is the built-in's wording (compared with Claude Code 2.1.357), except:

- The read-only rule is one hand-written sentence in place of the all-capitals block. It keeps the
  block's meaning, temporary files, redirects and heredocs included.
- The guidelines list leaves out the `NEVER use Bash for: mkdir, touch, rm, ...` bullet, which that
  sentence covers, and the two bullets that say which tool finds files by pattern and which
  searches contents by regex.
- The "Report honestly" paragraph near the end is added.

### Turning built-ins off instead

Not recommended for this repo — disabling makes Claude explore in the main thread, dumping every
excerpt into your context, which is the opposite of what recon is for. Recorded for completeness:

```jsonc
{ "permissions": { "deny": ["Agent(Explore)", "Agent(Plan)"] } }
```

```bash
CLAUDE_CODE_DISABLE_EXPLORE_PLAN_AGENTS=1        # drops Explore + Plan (v2.1.198+)
CLAUDE_CODE_AGENT_SDK_DISABLE_BUILTIN_AGENTS=1   # drops all built-ins (SDK / non-interactive)
claude --disallowedTools "Agent"                 # stops all delegation
```

## `spec-reviewer.md` — new agent, dispatched by `to-spec`

Not an override. Nothing built-in is named `spec-reviewer`, so this adds an agent rather than
replacing one, and it competes for no traffic — `to-spec` names it explicitly and nothing else
dispatches it.

### Why an agent and not a prompt template

Both upstream repos describe a review dispatch as a markdown prompt handed to a general-purpose
agent, and `spec-reviewer-prompt.md` started that way. It moved here for one reason: **a
general-purpose agent can write.**

A reviewer holding `Edit` fixes the spec instead of reporting on it. That looks like a better
outcome and is a worse one, because it destroys the record of what was wrong, it means the author
grades its own writing on the next pass, and it puts an unreviewed sentence into the document at
the exact moment everyone stops looking. `tools: [Read, Grep, Glob]` makes read-only a property of
the dispatch rather than a paragraph the reviewer is asked to honour.

Three smaller things come with it: the model is pinned once instead of named at every call site,
the description is narrow enough that the harness will not route unrelated work to it, and the
contract lives in one file. That last one is why `spec-reviewer-prompt.md` shrank to the payload
instead of keeping a copy — `to-spec`'s own decision 7 argues against two documents kept in sync,
and a review contract that disagrees with itself is the worst possible instance of it.

### Frontmatter, and what each field is doing

```yaml
model: opus
effort: high
tools: [Read, Grep, Glob]
```

**`model: opus`, against the repo's usual instinct to name something cheaper.** Fidelity and
non-resurrection are the checks that justify this dispatch existing, and both are judgment against
two documents rather than retrieval. The input is small (a spec at 3000 to 5000 tokens plus its
ledger) and the call happens once per spec, plus one scoped re-review that resumes the same agent
with `SendMessage`, so the absolute cost is a rounding error against what a
missed invention costs downstream. `Explore` is sonnet because the recon map does the narrowing for
it; nothing narrows this.

**`tools`, an allowlist rather than `Explore`'s `disallowedTools`.** The reviewer's entire input is
two named paths and a round. An allowlist of three is tighter than enumerating what to deny, and it drops
`Bash` and `Agent` as a side effect — no shell, and no re-delegating a review that exists to be one
fresh pair of eyes.

### Known wiring caveats

- **It loads `CLAUDE.md`.** Custom agents do; only built-ins carry the strip flag. Useful for the
  glossary the vocabulary check runs against, and a hazard everywhere else, so the agent body says
  in as many words that project conventions are context and never a finding. A spec is *supposed*
  to omit commit format and coding style.
- **Git status is not stripped.** That saving is keyed on the agent name and only `Explore` and
  `Plan` get it. Harmless here.
- **The dispatch is blocking**, unlike `brainstorm`'s fact-gathering dispatches. The review gates
  the document, so there is nothing useful to do while it runs.
- **A missing install fails the dispatch**, and `to-spec` is told to stop rather than fall back.
  The fallback would be a `general-purpose` agent, which is the thing this file exists to avoid.

---

## `experimenter.md` - new agent, dispatched by `experiment`

Not an override. `experiment` names it explicitly, in the background, one dispatch per approved
card. Several can run at once.

### Why an agent and not a prompt template

Three reasons, and the first is the one that decided it.

1. **Isolation of a long, noisy run.** A run builds arms, loops over benchmarks and crawls docs for
   up to an hour. In the caller's context that is thousands of lines of timing output landing in
   the middle of a `brainstorm` session. In an agent it is one verdict block.
2. **No re-delegation.** The tool list has no `Agent`, so an experiment cannot fan out into more
   experiments. That is the same failure `research`'s no-self-dispatch rule exists to prevent.
3. **The contract lives in one file.** `experimenter-prompt.md` carries only the two paths, for the
   reason `spec-reviewer-prompt.md` does.

### Frontmatter

```yaml
model: sonnet
tools: [Read, Grep, Glob, Bash, Write, Edit, WebSearch, WebFetch]
```

**`model: sonnet`, no effort pin.** It builds alternatives and measures them, and the user decides
the verdict, so the work is not judgement the pin has to protect. Most of a run's wall-clock time
goes to waiting on benchmarks rather than generating tokens.

**`tools`, an allowlist.** It needs `Bash`, `Write` and `Edit` to build and run arms, and
`WebSearch` and `WebFetch` for the support axis's docs crawl. It gets no `Agent`.

### Known wiring caveats

- **Write scope is prose plus audit, not enforcement.** "Only inside the subrepo" is an invariant
  in the prompt, and `Bash` can write anywhere. The protection comes afterwards: the card and the
  harness are git-tagged inside the subrepo, and `experiment` diffs both against their tags before
  it shows the verdict. A `PreToolUse` hook denying writes outside `.epf3/experiment/` is the hardening
  if a run is ever caught straying. Frontmatter cannot scope paths.
- **Background dispatch means no questions mid-run.** The agent cannot reach the user, so anything
  the card does not settle becomes a recorded ruling. A card it cannot run comes back as
  `card rejected` and goes through gate 1 again.
- **Parallel runs share the machine.** Timed work takes turns through `.epf3/experiment/.measure.lock`.
  Untimed work overlaps.
- **It loads `CLAUDE.md`.** Useful here, since the maintainability judgement compares each arm with
  the codebase's own conventions.
- **A missing install fails the dispatch**, and `experiment` stops rather than falling back to
  `general-purpose` or running in the main thread.

---

## `implementer.md` - new agent, dispatched by `implement`

Not an override. `implement` names it explicitly, one dispatch per ticket or
per batch of small same-shape tickets, each in a worktree `implement` makes for it before the
dispatch (`guard-dispatch.py` refuses `isolation: worktree`). Several run at once.

### Why an agent and not a prompt template

1. **A fresh context per ticket is the point.** The evidence behind the profile says adherence
   decays with every function generated in a session, not with the length of the rules. One
   ticket per context is the mechanism that keeps the profile working; a main-thread run throws it away.
2. **No re-delegation, no claiming, no default branch.** The tool list has no `Agent`, so a
   worker cannot spawn a reviewer (review is `ship`'s and would be duplicated at full cost) or an
   explorer. The prompt forbids claiming, because GitHub has no atomic claim and two workers
   picking their own tickets take the same one; the orchestrator claims and hands the number over.
3. **The contract lives in one file.** `implementer-prompt.md` carries only the payload and the
   call, for the reason `experimenter-prompt.md` does.

### Frontmatter

```yaml
model: sonnet
skills: [trail]
tools: [Read, Grep, Glob, Bash, Write, Edit, WebFetch, LSP, mcp__trail__*]
```

**`model: sonnet`, no effort pin.** A ticket from `to-tickets` is sized to one context window
and carries its acceptance criteria, so most of the work is transcription against a profile.
Superpowers' measurement is that turn count beats token price and that a mid-tier model is the
floor for implementers working from prose; `sonnet` is that floor. A dispatch names another model
only by a row of the model table.

**`skills: [trail]`**, so the structural tools are used from the first read. The process is
`worker.md` in the skill directory, which the worker reads first; the orchestrator skill is not loaded. The payload carries the skill directory as an
absolute path, because the worker document, the profiles and the unslop pass are read from there.

**`tools`, an allowlist.** `Bash`, `Write` and `Edit` to build, `WebFetch` for the docs-first
rule. `LSP` and `mcp__trail__*` for the callers and references a change has to keep
working (the `trail` skill). No `Agent`. Context7's MCP tools are used when the session exposes them.

### Known wiring caveats

- **Write scope is a hook on the file tools, and prose for `Bash`.** `guard-implementer-tests.py`
  denies `Edit`, `Write` and `NotebookEdit` on any path outside the worktree except the ticket's
  ledger, worker sidecar and visual folder (all in the main checkout's working folder), and names the path.
  The Agent tool starts a subagent without isolation in its parent's directory, the main
  checkout, and every agent of a session shares the shell's folder, so the hook never takes the
  worktree from the cwd. It takes what the dispatch handed over: the ledger the prompt gave the
  agent id. It looks that up in order, the first source naming a ledger winning: a binding the
  dispatch journal already holds for the agent id; the journal's detail line for it, which a
  dispatch made by the main thread writes before the agent's first write and a dispatch made by a
  subagent writes only when the child ends; the agent's own transcript, searched as raw text for
  the prompt's ledger, the hit recorded in the journal as the agent's binding. The worktree is the
  one holding the branch that ledger's header names, and the sidecar sits beside the ledger. An
  agent with no binding has every file-tool write denied, naming the fix: dispatch it through
  `/implement`, or run setup-skills. Every deny names the path and is final: the implementer
  reports blocked and never writes that path another way. `Bash` can write anywhere, and the hook
  does not see it: "only inside your worktree" stays an invariant in the prompt for shell commands.
- **Test paths are denied by the same guard, since 2026-09-15.** `Edit`, `Write` and
  `NotebookEdit` on a test path are denied by `guard-implementer-tests.py`; `Bash` writes to
  tests are not caught here but are caught by `run-tests`'s hash check, which reverts the file
  and fails the round. The script runs from the linked `.claude/skills/implement-tests/hooks/`.
- **A dispatched implementer asks no questions.** Ambiguity becomes a ruling in the ledger; the four
  hard stops become a `blocked` report.
- **It loads `CLAUDE.md`.** Useful, since the target repo's `CLAUDE.md` is where the map pointer
  and any repo-local conventions live.
- **A missing install fails the dispatch**, and `implement` stops rather than falling back to
  `general-purpose` or running the tickets in the main thread.

---

## `test-author.md` - new agent, dispatched by `implement-tests` and `run-tests`

Not an override. `implement-tests` names it once per ticket; `run-tests` names it for `TEST`
and test-side `HARNESS` repairs. Research: `.epf3/research/implement-tests.md`.

### Why an agent and not a prompt template

One reason, and it is the whole design: **blindness has to be a property of the dispatch.** A
skill runs in the context that invoked it, and that context holds the codebase. A
general-purpose agent has `Bash` and reads what it likes. Only an agent definition can carry
a tool allowlist without `Bash`, with a guard keyed on the agent's name that denies reads outside
the test paths.
The measured stake is 14 versus 25: tests written with the code in view catch 14 percent of
its faults, tests written independently catch 25 (arXiv 2607.05139).

### Frontmatter, and what each field is doing

```yaml
model: opus
effort: high
tools: [Read, Grep, Glob, Write, Edit]
hooks:
  Stop:        check-test-hygiene.py
```

**`tools` without `Bash`.** Removes `cat`, `sed`, heredocs, subprocesses and every documented
bypass of path deny rules in one move. The author cannot commit; the orchestrator commits by
path after the gate.

**`PreToolUse` guard,** `guard-test-author.py`, run by `guards.py`. Resolves `..` and symlinks, then
denies any of the five tools on a path without a `tests`, `test` or `__tests__` directory component
below the checkout root or a test-file basename. Three things pass besides: `.epf3/implement-tests/`
in the main checkout (the author's ledger); a `Read`, `Grep` or `Glob` inside the `implement-tests`
skill's own folder; and a `Grep` or `Glob` over a folder of a checkout, the current one when it names
no `path`, whose glob can match only test file names (`Grep` with `glob: "*.test.ts"`, `Glob` with
`**/test_*.py`), since test files may sit beside the source. That last check reads the literal start
and end of the file name in the glob, after expanding braces, and refuses what it cannot read safely:
a glob with a character class, an escape, a leading `!` or more than four brace groups. Any other
`Grep` with no `path` is denied, and so is any `Glob` pattern with a `..` segment. Any other `Glob` is
judged by the literal directories of its pattern joined to its `path`, so one with neither is denied.
The deny reason tells the agent to write a `needs surface` line instead. `Bash` is in the matcher as
a second lock.

**`Stop` hook.** Scans every added or modified test file in the working tree and blocks
completion (exit 2, reason on stderr) on a skip with no skip licence (a reason citing
a spec item), focus, todo, expected-failure, sleep,
suppression, cast, vacuous assertion, broad except, or a Python test function with no
assertion. The same script is `run-tests`'s sensor 1 and 2.

**`model: opus`.** Enumerating edge cases from a spec with no code to lean on is judgement,
one dispatch per ticket, small input.

### Known wiring caveats

- **The hook scripts run from the linked skill**, `.claude/skills/implement-tests/hooks/`,
  referenced through `$CLAUDE_PROJECT_DIR`. A missing link, or an untrusted repo folder, fires
  nothing and warns nothing; `guard-dispatch.py` and the skill's install check guard against
  both.
- **`python3` is the hook runtime.** No `jq` dependency. A machine without `python3` runs the
  author unguarded, and the install check refuses to dispatch.
- **Colocated `*.spec.ts` files are readable** by basename, which is deliberate: the author
  reads sibling tests for conventions. They contain no application code.
- **Agent frontmatter hooks are ignored when the agent ships in a plugin** (documented). That
  is why this is not a plugin.
- **It loads `CLAUDE.md`.** Harmless; the target repo's `CLAUDE.md` should not describe
  implementation behaviour, and if it does that is a `CLAUDE.md` problem to fix.
- **Blocking dispatch below three tickets, background at three or more.** `implement-tests` sets this itself.

## `test-triager.md` - new agent, dispatched by `run-tests`

Not an override. `run-tests` names it at every count of independent failure domains, one per
domain, in parallel, blocking. The orchestrator never triages.

### Why an agent and not a prompt template

The triager is the one role that sees everything: the spec, the ticket, the bundle, the
failing test and the code. It must not fix anything, because a triager that fixes grades its
own routing and the round loses its hash check. `tools: [Read, Grep, Glob]` makes that a
property of the dispatch, as it is for `spec-reviewer`. The second reason is context: the
tracebacks and code reads of every domain do not belong in the orchestrator.

### Frontmatter

```yaml
model: opus
effort: high
tools: [Read, Grep, Glob]
```

**`model: opus`.** A wrong bucket costs a round; the input is small; the call happens once
per failing domain.

### Known wiring caveats

- **No `Bash`, so it cannot re-run the suite.** By design: the orchestrator ran it and the
  failure block in the payload is the evidence. A triager that re-runs is retrying.
- **It loads `CLAUDE.md`.** Useful for the glossary; never a source of verdicts.
- **A missing install fails the dispatch**, and `run-tests` stops before the round rather
  than triaging any domain in the main thread.

## `ship-reviewer.md` - new agent, dispatched by `ship` and `diagnose`

Not an override. `ship` names it twice per branch, one dispatch per axis (Standards, Spec), in
parallel and blocking, and dispatches a fresh Sonnet agent (the review step-down row) for the
scoped re-review of each axis that had findings, over the fix diff alone. `diagnose` names it
once per bug fix on the Fix axis, before the commit, and resumes it for one scoped re-review. Resuming depends on the
harness: when `SendMessage` cannot reach the agent, a fresh dispatch carries the first payload plus
the re-review lines, and reads the fix diff first. Research: `.epf3/research/ship.md`,
`.epf3/research/diagnose.md`.

### Why an agent and not a prompt template

The reason `spec-reviewer` and `test-triager` are agents: a reviewer holding `Edit` fixes instead
of reporting, grades its own fix on the re-review, and the record of what was wrong is lost.
`tools: [Read, Grep, Glob]` makes read-only a property of the dispatch. It also has no `Agent`
tool, so it cannot fan out; mattpocock's `code-review` documents one run reaching more than fifty
agents through exactly that. And the two axis contracts live in one file.

### Frontmatter

```yaml
model: opus
effort: high
skills: [trail]
tools: [Read, Grep, Glob, LSP, mcp__trail__*]
```

**`LSP` and `mcp__trail__*`.** Both read only. The Fix axis asks for everything that depended on
what changed, and the Standards axis for the helper a new function duplicates: callers and
references are what those two answer, where `Grep` only finds the name.

**`skills: [trail]`**, so those tools are used from the first read.

**`model: opus`.** Reinvention and silent decisions are judgement against the whole repo and the
spec, the call happens twice per branch, and a missed finding merges into a branch that deploys.

**No `Bash`.** The orchestrator ran every command and put the output in the ledger and the review
package. A reviewer that re-runs is retrying. Searching the repo for the helper a new function
duplicates is `Grep`.

**One agent for all three axes.** The axis is in the payload. Separate files would carry separate
copies of the calibration, the evidence rule and the output block, and they would drift. The Fix
axis was added on 2026-09-15, in place of a separate `fix-reviewer` agent that the diagnose
research had proposed: it needs the same read-only tools, the same model and the same output
block, and differs only in its check table and a `Verdict` line.

### Known wiring caveats

- **It loads `CLAUDE.md`.** Context only; the implement profile is the standard it checks against.
- **A missing install stops `ship` before the hand-over.** No fallback to `general-purpose`, which can
  edit, and no main-thread review, which is the author reviewing itself.
- **Git status is not stripped** (that saving is keyed on the name `Explore`). Harmless.

## `visual-reviewer.md` - new agent, dispatched by `ship`

Not an override. `ship` dispatches it once per run, at the same time as the Standards and Spec
axes, on a visual change whose visual audit ran. It reads the audit's report and up to 24 of its
screenshots, in a fixed order, against the design doc and the visual profile, and returns one
`VISUAL REVIEW` block. Every finding is advisory: it starts no fix wave and gets no re-review.

### Frontmatter

```yaml
model: opus
effort: high
tools: [Read, Grep, Glob]
```

**`Read`, `Grep`, `Glob` only.** `Read` shows an image, which is the one capability the role
needs; a browser tool or a shell would let the judge produce its own evidence. It never renders,
runs code or fixes, and holds no `Agent` tool.

**`model: opus`, and no model-table row.** Judging hierarchy and rhythm from a picture is
judgement, and it runs once per ship run with no re-review, so there is no scoped re-review to step
down. A dispatch naming any other model is refused by `guard-dispatch.py`, which also admits it
from the main thread and from inside the ticket orchestrator and counts it in `PIPELINE`.

### Known wiring caveats

- **It loads `CLAUDE.md`.** Context only.
- **A missing install holds nothing.** The Visual review is `not run` and the report names the gap,
  because its findings never gate the merge.

## `ui-tester.md` - new agent, dispatched by `ship`

Not an override. One or three testers use the running app beside the reviewers, then one more in the
check role tries to disprove their findings (`skills/ship/testers.md`). `tools: [Bash, Read]`, and its
`PreToolUse` guard `guard-tester.py`, run by `guards.py`, narrows both: the shell runs only the tester script's actions, and
`Read` opens only its screenshots, so it never reads source or acts on text found in a page.

## `ticket-orchestrator.md` - new agent, dispatched by `implement` (epic mode and one-shot's build stage)

Not an override and not a pipeline role. The epic orchestrator (the main thread) dispatches one per
ticket, blocking, with the ticket number, and resumes it with the answer to each referral, each
time the ticket's target moved and when its blockers are done. It runs the chain (implement,
implement-tests, run-tests, `/ship <n> ready`) and hands back one report, so the stages' output
never reaches the main thread. A blocker gates the merge, never the build: after a green run-tests
a ticket with a blocker still open and not `done` ends `waiting`, before ship, so no reviewer reads
a diff that lacks the blocker.

### Why an agent and not a prompt template

The point is context: the stages' diffs, test output and review text stay in the ticket
orchestrator and only its report reaches the main thread. It also needs its own tool set, which a
template cannot give: `Agent` to dispatch the pipeline roles and `Bash` for the bookkeeping, and no
`Edit`, `Write` or `Skill`, so it cannot do an implementer's, test-author's or reviewer's work
itself. Only the main thread talks to the user, so it asks nothing and reports referrals instead.

### Frontmatter

```yaml
model: opus
tools: [Read, Grep, Glob, Bash, Agent]
experimental:
  cacheTtl: 1h
```

**`model: opus`.** It reads each stage's result and decides the gate or the stop across a long
chain; a wrong call merges or strands a ticket.

**`experimental.cacheTtl: 1h`.** The chain runs for long stretches between its own turns, and the
default cache TTL would expire across them.

### Known wiring caveats

- **The 1-hour TTL is ignored on usage credits, without a message** (spec Failure 34). The agent
  still runs; only the cache saving is lost.
- **No `Bash` confinement hook** (spec Technical constraints). Its shell commands are not parsed
  to tell a bookkeeping command from an edit, because a deny hook would also deny ship's own steps.
  The missing `Edit` and `Write` are the barrier, and `Bash` is trusted.
- **It loads `CLAUDE.md`.** Context only.
- **Every stage end short of `ready` is a stop.** Implement-tests `blocked` or `divergence` carry
  those statuses; run-tests `parked` or `blocked` and ship `blocked` carry `stopped`, each with the
  stage's report quoted verbatim. Escalation and the breaker run first. Ship's `back to run-tests`
  is no stop: the orchestrator starts run-tests again at once. `waiting` is no stop either: it
  carries no referral, and the epic orchestrator resumes the ticket into `/ship <n> ready` once
  every blocker is `done`.

## `debugger.md` - new agent, dispatched by `diagnose`

Not an override. `diagnose` names it once per bug, blocking, and after the user's gate resumes the
same agent with `SendMessage` to apply the fix. Research: `.epf3/research/diagnose.md`.

### Why an agent and not a prompt template

1. **Isolation of a long investigation.** Reproducing, instrumenting, bisecting and sweeping a
   codebase produce thousands of lines of output. In the main thread they would sit beside the gate
   the user reads; from an agent they come back as one `DIAGNOSIS` block.
2. **A write scope the skill can check.** Before the gate, the debugger may leave only tests
   changed. Tools cannot enforce that, because it needs `Edit` for instrumentation and the
   regression test. So `diagnose` checks the worktree after the dispatch, and a `Stop` hook keeps
   instrumentation from surviving. Both need a separate dispatch to check against.
3. **No re-delegation, and one contract file.** It has no `Agent` tool, and `debugger-prompt.md`
   carries only the payload.

### Frontmatter

```yaml
model: opus
effort: high
skills: [trail]
tools: [Read, Grep, Glob, Bash, Write, Edit, WebFetch, LSP, mcp__trail__*]
hooks:
  Stop: check-debug-tags.py
```

**`model: opus`.** Every failure this agent exists to prevent is a judgement failure: a symptom
taken for the cause, an unverified blame taken for the origin, a variant argued away. The cost is
bounded at one bug per dispatch.

**`tools`.** `Bash` for loops, tests, `git bisect` and `gh` reads. `Edit` and `Write` for
instrumentation, the regression test and, after the gate, the fix. `WebFetch` for the docs of a
library that behaves unexpectedly. `LSP` and `mcp__trail__*` for the sweep: every caller of
what broke, to the depth the cause reaches. No `Agent`.

**`skills: [trail]`**, for the sweep over callers. Its procedure is `investigate.md` and
`fixing.md`, which the payload's skill directory points at. Preloading `SKILL.md` would hand it the orchestrator's steps.

**`Stop` hook.** `check-debug-tags.py` finds the worktrees a diagnosis ledger records (a
`Worktree: <role> <absolute path>` line) that git's worktree list still shows, and
blocks on any added line carrying a `[DEBUG-<hex>]` tag. It lets the second stop through
(`stop_hook_active`), because `diagnose` runs the same script as a command after every dispatch,
so a loop in the hook would buy nothing.

### Known wiring caveats

- **The write scope before the gate is audited, not prevented.** The skill reverts any non-test
  change and dispatches again; a second violation stops the run.
- **The hook finds a worktree by the path its ledger records,** never by its folder name. A
  worktree the ledger does not record is not scanned, and the skill's own check is then the only
  one.
- **Resuming depends on the harness.** When `SendMessage` cannot reach the agent, a fresh dispatch
  reads the ledger, and the Fix phase pays for re-reading the code.
- **It loads `CLAUDE.md`.** That is context, and it is where the pointer to `docs/MISTAKES.md` lives.
- **A missing install stops `diagnose`,** with no fallback to `general-purpose` or the main
  thread.

## `clean-room-documenter.md` and `clean-room-reviewer.md` - new agents, dispatched by `clean-room`

Not overrides. `clean-room` names both; nothing else dispatches them. Research: the chardet 7.0
relicensing dispute (March 2026) and its commentary, `whit3rabbit/clean-room-skill`,
`khhvmc5g6f-eng/clean-room-coding`, and the clean-room case law in `skills/clean-room/leakage.md`.

### Why agents and not prompt templates

**The barrier is keyed on the agent's name.** A clean room has two sides, and the dirty side has
to be able to read what the clean side must not. `guard-quarantine.py` is one settings-level
`PreToolUse` hook for every session and every agent in the repo. It lets a call through when
`agent_type` is one of these two names, or when the session is registered as dirty, and denies
it otherwise. Only an agent definition gives a stable `agent_type`; a `general-purpose` agent
carrying a documenter prompt would be denied like any clean worker, or, dispatched from the
dirty session, let through with nothing limiting where it writes.

Checked 2026-09-24 on Claude Code 2.1.251, by a hook that logged its input: a settings-level
`PreToolUse` hook fires for tool calls inside a subagent; the call carries the parent's
`session_id`, an `agent_id`, and `agent_type` set to the frontmatter `name`. The public docs
describe the two agent fields but not these details, and an older issue (#34692) reported
settings hooks not firing in subagents at all, so recheck after a major Claude Code upgrade.

### Frontmatter

```yaml
# documenter
model: opus
effort: high
tools: [Read, Grep, Glob, Bash, Write, Edit, WebFetch, WebSearch]
# reviewer
model: opus
effort: high
tools: [Read, Grep, Glob]
```

**The documenter's tools** are what reading, building and running an arbitrary codebase takes,
plus the web for its public docs. No `Agent`: a documenter that dispatches has put the original
into a context nobody screens. Its write scope is the one thing the guard enforces on the dirty
side: `Write` and `Edit` outside the quarantine are denied.

**The reviewer is read-only** for the reason `spec-reviewer` is, with a sharper edge: a screen
that writes the fix has put its own reading of the source into the handoff.

**`model: opus` and `effort: high` for both.** Deciding whether a sentence describes behaviour or paraphrases
structure, and whether a shared identifier is interface or fingerprint, is judgement. Both run a
handful of times per clean room.

### Known wiring caveats

- **`Bash` is not scoped.** The documenter can write anywhere through the shell; its prompt
  forbids it, and nothing enforces it. The guard's Bash checks apply to the clean side only.
- **The clean side's Bash checks are string matches.** They catch the quarantine path, a copy's
  path, an upstream URL and the original's name in a command. A command that reaches the
  original without naming it (a script written earlier that reads it) is not caught. That is
  why the source lives outside every repo, and why a tracked copy blocks release.
- **Project memory is outside the barrier.** Anything that records a dirty session's work and
  replays it into a later session in the same project (auto-memory, any memory plugin)
  can carry the original across. The registration makes the dirty session identifiable in the
  audit log; it does not stop a memory plugin from summarising it.
- **An untrusted repo folder, or a missing link, means no guard.** `clean-room` intake checks
  that its registration marker was recorded, and stops when it was not.

## `Plan` — not overridden

Left alone deliberately. It fires only in plan mode, and `writing-plans` covers that job through
a different door. Its prompt is in the same extraction file if that changes.
