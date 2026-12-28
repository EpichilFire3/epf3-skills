# epf3-skills

The skills, agents and hooks epf3's side projects are built with: from a loose idea
through spec, tickets, code, blind tests, review and merge, plus the side lanes for bugs, deploys,
measurement, prior art and steps only you can do. One developer, one GitHub account
([EpichilFire3](https://github.com/EpichilFire3)). They live here and only here. Nothing is copied
into a project repo.

## Install

```bash
git clone https://github.com/EpichilFire3/epf3-skills.git
cd epf3-skills
python3 skills/setup-skills/setup.py
```

Clone it next to the epf3 repos you work in. Run from here, setup installs into every
sibling repo with the same GitHub owner; run from inside one repo, into that repo; or pass paths.
This checkout has no GitHub origin at the moment, so run from here it has no owner to match and
stops: run it from inside a repo, or pass the paths.
It detects the rest and asks nothing; when nobody has yet said whether to connect your Windows
browser (the `browser` tool), it prints an `ASK` line and `/setup-skills` asks you once.
Nothing tracked in a repo changes except one marked region
of its `.gitignore`: skills and agents are linked into the repo's `.claude/` and hidden through
that region, which setup rewrites on every run and leaves uncommitted (it names `.gitignore` as the
file to commit), and the hooks go in `.claude/settings.local.json`. Setup writes nothing to
`.git/info/exclude`.

It also sets the repo's plugins, all at local scope so each repo carries its own: in a repo that
ships a UI, `frontend-design` plus the Chrome DevTools and Playwright MCP plugins. It detects a
UI repo from tracked files, which `EPF3_FRONTEND=0` or `1` overrides. While the `browser` tool is
installed, the Chrome DevTools plugin is left out and removed at local scope, since the tool
registers the same server. `superpowers` and
`mattpocock-skills` are uninstalled wherever they are found: each is a second pipeline competing
with this one. `context7`, which earlier runs installed, is uninstalled at local scope: its MCP
server kept asking to be logged in. `claude-mem`, also from earlier runs, is uninstalled at local
scope too.

epf3's `/ship` replaces Claude Code's bundled `/ship` (`ship-local`) and `/steward` in every repo
where the skills are installed: where the bundled one is available, Claude Code gives it the name
and does not load a skill of yours called `ship`. Setup turns the bundled ones off with
`"skillOverrides": {"ship-local": "off", "steward": "off"}` in the repo's `.claude/settings.local.json`,
merged with what is already there. To get them back, remove the two entries, or set them to `"on"`:
setup writes an entry only when it is absent, and the session brief names an absent one as a gap.
`--remove` takes the two entries out with the rest of the install.

Switched off, the bundled `/ship` still holds the name, so setup also writes
`"disableBundledSkills": true`. That is what lets epf3's `/ship` load, and it turns off every
skill bundled with Claude Code (`/code-review`, `/simplify`, `/loop`,
`/schedule`, `/run` and the rest). `/init` and `/security-review` are built-in commands, not bundled
skills, so they stay available. No epf3 skill uses any bundled skill. To get them back, set it
to `false`: setup keeps a value it finds. `--remove` takes it out when setup added it.

Each language the repo's code is in gets its language server plugin, which turns on Claude
Code's `LSP` tool: definitions, references and call hierarchies from the compiler, never stale.
And every repo gets [trail-code](https://github.com/trailhq/Trail-Code)'s call graph as an MCP
server, rebuilt by `post-commit` and `post-merge` hooks and never before a query. Setup builds trail-code once
per machine from a pinned, audited source commit, never from npm, so it has no telemetry key, and
wires nothing else of it: no prompt hooks, no LLM pass, no cloud. Node.js 20 is needed for that
build.

Then do what it lists under `YOURS`, typically: open Claude Code once in each repo and accept the
trust prompt (Claude Code skips the agents' guard hooks until then), and `gh auth login` if it
says so.

`/sync-skills` pulls this checkout and does what the pull calls for: re-runs setup when a skill,
agent, hook or plugin changed, names any repo whose committed onboarding fell behind, and moves the
repo it runs in from the old top-level working folders to `.epf3/`, once. A plain
`git pull` here also updates every installed repo's skill text, but links nothing new. `--check` reports without changing anything, `--remove` undoes the install. Inside Claude
Code the same is `/setup-skills`. Needs git, Python 3.9 or later and Claude Code; setup
installs prek itself and tells you if gh is missing.

Once per repo: `/setup-skills onboard` from a Claude session in that repo commits the `CLAUDE.md`
block, the commit gate config and the `.gitignore` region setup left through a ticket and `/ship`.

## Workflow map

Two kinds of thing do the work, and every diagram below keeps them apart.

- **Skills** run in the **main thread**, your Claude Code session. They talk to you, hold the
  gates, write to GitHub and dispatch agents.
- **Agents** are subagents. Each runs in **its own context** with a fixed tool list, and only a
  skill dispatches one. An agent never asks you anything, never dispatches another agent, and
  hands back one report.

| In the diagrams | Means |
| --- | --- |
| solid blue box, `/name` | a skill **you type**. Claude cannot start it from what you say; it names the command and stops. Two exceptions: a command you type on a line of your own message runs, and `/ship` is also started by a green `/run-tests` |
| outlined blue box | a skill **Claude starts** from what you say |
| purple hexagon | an **agent** |
| thick arrow | a **handoff** to the next step |
| dotted arrow | a **dispatch**: a skill starts an agent |
| thin arrow | a skill **uses** another, or a lane leaves the pipeline |

### 1. Where to start

Pick the lane by what you have in hand. The `SessionStart` hook prints the same routing at the top
of every session.

```mermaid
flowchart LR
  you(["What are you starting with?"])

  you -->|"a new feature or a loose idea"| brainstorm(["/brainstorm"])
  you -->|"an idea to hand over and come back to built"| oneshot(["/one-shot"])
  you -->|"a small change to a flow that exists"| minidiff(["minidiff"])
  you -->|"a bug, log, stack trace or bug ticket"| diagnose(["/diagnose"])
  you -->|"two options, settle it by measuring"| experiment(["experiment"])
  you -->|"does this already exist somewhere?"| research(["research"])
  you -->|"port code, or rebuild code we cannot license"| cleanroom(["/clean-room"])
  you -->|"Docker, Jenkins, k8s, deploy, release"| devops(["devops"])
  you -->|"a step only you can do"| wizard(["wizard"])
  you -->|"where does X live in this repo?"| explore{{"Explore"}}
  you -->|"new machine, new repo, or a pull added a skill"| setup(["/setup-skills"])
  you -->|"pull the latest skills"| sync(["/sync-skills"])
  you -->|"a skill got it wrong"| feedback(["/skill-feedback"])
  you -->|"restarting VS Code, or agents cut off"| pauserecover(["/pause, /recover"])

  classDef typed fill:#1f6feb,stroke:#1f6feb,color:#ffffff
  classDef auto fill:#ffffff,stroke:#1f6feb,stroke-width:2px,color:#1f6feb
  classDef agent fill:#8250df,stroke:#8250df,color:#ffffff
  classDef q fill:#f6f8fa,stroke:#8c959f,color:#24292f
  class brainstorm,oneshot,diagnose,setup,sync,feedback,cleanroom,pauserecover typed
  class minidiff,experiment,research,devops,wizard auto
  class explore agent
  class you q
```

A command's arguments end at the end of its line. Lines under it are free text for that command,
and a later line that starts with `/` is another command, run after the first one finishes:

```text
/ship 412
the migration in this one is slow on staging, say so in the report
/run-tests 413
```

Claude Code itself passes everything after the command as arguments; the session brief tells
the model where they end.

### 2. The build lane

New work, from idea to merged. Each thick arrow is the next command you type; the report of each
step ends with it. `/ship` here is epf3's, which replaces Claude Code's bundled `/ship` in an
installed repo (see Install). It merges the branch when its merge gate holds: both reviews approved or
their findings addressed, every check green in its run, nothing that needs you. It stops at ready
for your review only when the merge would deploy from `main`, or when you ran `/ship <n> ready`;
then you say merge (`/ship <n> merge`). Each merge report carries its `git revert -m 1` line.
Ticket branches never leave your machine: only `main` and
`development` live on origin, and the merge commit is what reaches GitHub. `devops` Release takes `development` to `main` through a promotion PR, opened only after the full
suite runs green on the merged tree, then runs the production deploy, each on your explicit yes to its
gate block.

```mermaid
flowchart TB
  subgraph DESIGN["DESIGN: talks to you, writes no code"]
    direction LR
    brainstorm(["/brainstorm"]) ==>|"the ledger"| tospec(["to-spec"])
    research(["research"])
    experiment(["experiment"])
    brainstorm -->|"outside facts"| research
    brainstorm -->|"decide by measuring"| experiment
  end

  subgraph PLAN["PLAN: asks nothing"]
    totickets(["/to-tickets"])
  end

  subgraph BUILD["BUILD: one branch per ticket"]
    direction LR
    implement(["/implement"]) ==>|"code committed"| implementtests(["/implement-tests"])
    implementtests ==>|"blind tests committed"| runtests(["/run-tests"])
  end

  subgraph LAND["LAND"]
    direction LR
    ship(["/ship"]) ==>|"merge gate holds"| after(["merge into the target, push it,<br/>then after-merge steps"])
    ship -->|"deploy stop or /ship n ready"| review(("you review,<br/>say merge"))
    review -->|"/ship n merge"| after
    after ==> release(["devops: Release"])
    release -->|"promotion PR and deploy, on your yes"| prod[("main, production")]
  end

  person(("you resolve<br/>the spec divergence"))

  tospec ==>|"reviewed spec"| totickets
  totickets ==>|"epic and tickets on GitHub"| implement
  runtests -->|"green: carries on, same run"| ship
  ship -->|"suite red"| runtests
  runtests -->|"SPEC verdict"| person
  ship -->|"SPEC finding"| person

  classDef typed fill:#1f6feb,stroke:#1f6feb,color:#ffffff
  classDef auto fill:#ffffff,stroke:#1f6feb,stroke-width:2px,color:#1f6feb
  classDef other fill:#f6f8fa,stroke:#8c959f,color:#24292f
  class brainstorm,totickets,implement,implementtests,runtests,ship typed
  class tospec,research,experiment,release auto
  class after typed
  class person,review,prod other
```

### 3. The other lanes, and where they join

Every lane that changes code ends at `/ship`. A lane that turns out to be the wrong one hands over
instead of pushing on.

```mermaid
flowchart TB
  subgraph SMALL["SMALL-CHANGE LANE"]
    minidiff(["minidiff"])
  end

  subgraph BUG["BUG LANE"]
    diagnose(["/diagnose"])
  end

  subgraph OPS["OPS LANE"]
    direction TB
    operate(["devops: Operate, Observe"])
    author(["devops: Author"])
  end

  subgraph JOINS["WHERE THEY JOIN THE BUILD LANE"]
    direction LR
    brainstorm(["/brainstorm"])
    implement(["/implement"])
    runtests(["/run-tests"])
    ship(["/ship"])
  end

  subgraph ELSE["OUTSIDE THE LANES"]
    direction LR
    envs[("running environments")]
    wizard(["/wizard"])
  end

  minidiff ==>|"not small after all"| brainstorm
  minidiff ==>|"big only in files, decisions plain"| implement
  minidiff -->|"optional: review and land"| ship
  diagnose ==>|"the design is wrong"| brainstorm
  diagnose ==>|"fails only on an unmerged branch"| runtests
  diagnose ==>|"fix branch committed"| ship
  diagnose -->|"cannot reproduce here"| wizard
  author ==>|"devops file on a ticket branch"| ship
  operate -->|"deploy, restart, roll back, health"| envs
  operate -->|"human-steps checklist"| wizard

  classDef typed fill:#1f6feb,stroke:#1f6feb,color:#ffffff
  classDef auto fill:#ffffff,stroke:#1f6feb,stroke-width:2px,color:#1f6feb
  classDef other fill:#f6f8fa,stroke:#8c959f,color:#24292f
  class brainstorm,implement,runtests,ship,diagnose typed
  class minidiff,author,operate,wizard auto
  class envs other
```

### 4. Your part in each loop

Sections 2 and 3 show which step follows which. This section shows the back and forth: where a
skill stops and waits for you, what it wants from you, and what repeats until when.

The diagrams here are sequence diagrams. Time runs down the page, and each column is one side of a
boundary:

| Column | Who |
| --- | --- |
| yellow, **YOU** | you. A yellow note is a **gate**: nothing moves past it without your answer |
| blue, **CLAUDE, main thread** | the skill, in your session |
| purple, **AGENTS** | subagents. They never reach you; everything they find comes back through the skill |

A solid arrow is a message or a command. A dashed arrow is a reply. A `loop` box repeats, an `alt`
box is one branch of several, an `opt` box happens only sometimes, and a `break` box ends the run.

At a glance:

| Skill | What it needs from you | The loop | It ends when |
| --- | --- | --- | --- |
| `/brainstorm` | an answer to every question in each round; a greenlight | rounds, uncapped | you greenlight |
| `/one-shot` | the prereqs only: a login, a key, a dirty tree that holds your work | the whole pipeline, brainstorm rounds in auto mode, tickets built as slots allow and merged in blocking order | every ticket is merged into `development` or blocked; the report |
| `experiment` | approve the card (gate 1); pick from the verdict (gate 2) | card edits until you approve | you decide |
| `to-spec`, `/to-tickets`, `/implement`, `/implement-tests`, `/run-tests`, `/ship` | the next command; a ruling on anything they park; for `/ship`, your word to merge only after a deploy stop or a `ready` stop | `run-tests` rounds and `ship`'s fix waves run without you | each writes a report and stops, except a green `/run-tests`, which carries on into `/ship`; `/ship` merges and cleans up when its merge gate holds, or stops at a branch ready to merge. epf3's `/ship` replaces Claude Code's bundled `/ship` (`ship-local`) in an installed repo |
| `/diagnose` | an artefact it cannot reach; one answer at the gate | reproduce, and back to the gate if the fix turns out to be a design problem | committed on a local branch, or the diagnosis is on the ticket |
| `minidiff` | at most one answer; the commit | none. Growing past small ends it | report, bounce to `/brainstorm`, or hand to an implementer |
| `devops` | a `yes` for every production command, promotion merges included | health gate and automatic rollback, without you | report |
| `/wizard` | the steps it cannot do, one chunk at a time | one step per pass | the done-when is seen, or you stop |
| `research`, `recon`, `manage-tickets` | nothing past the request | none | answer or report |
| `/setup-skills` | onboarding asks once before pushing a new `development` branch | none | report |

#### Design: `/brainstorm`, with `experiment` inside it

The only place in the pipeline where decisions are made, and every one of them is yours. Claude
decides minor choices itself and lists them at the top of each round so you can overturn them.
`experiment` works the same way when you start it directly: gate 1 is its card and gate 2 is
the verdict.

```mermaid
sequenceDiagram
  box rgb(255,248,197) YOU
    actor U as You
  end
  box rgb(221,235,255) CLAUDE, main thread
    participant B as brainstorm
  end
  box rgb(236,226,255) AGENTS, background
    participant F as Explore / research
    participant X as experimenter
  end

  U->>B: /brainstorm <idea>
  B->>B: read the docs, check claims against the code
  loop one round per pass, no cap, until the frontier is empty
    B-)F: fetch a repo or outside fact
    B->>U: ROUND: minor decisions it made, then every open question<br/>with options, a recommendation and trade-offs
    Note over U: GATE: pick an option per question,<br/>overturn any minor decision
    U->>B: answers
    F--)B: finding, folded into a later round
    B->>B: write the ledger, push back where the code disagrees
    opt a question measurement can settle
      B->>U: experiment card
      Note over U: GATE 1: approve or edit the card
      U->>B: approved
      B-)X: run the card
      X--)B: verdict
      B->>U: verdict: (a) recommendation (b) other survivor<br/>(c) keep control (d) follow-up card
      Note over U: GATE 2: decide
      U->>B: decision, recorded in the ledger
    end
  end
  B->>U: coverage sweep clean: summary, ask for the greenlight
  Note over U: GATE: greenlight. You can also call it<br/>early, and open questions take the recommendation
  U->>B: greenlight
  B->>B: hand the ledger path to to-spec
```

#### Build: from spec to merge

Nothing in this stretch asks you a question. Each step runs to a report that ends in `Next:`, and
you type that command. You come in only where a step parks something for you.

```mermaid
sequenceDiagram
  box rgb(255,248,197) YOU
    actor U as You
  end
  box rgb(221,235,255) CLAUDE, main thread: every step asks nothing
    participant S as to-spec
    participant T as to-tickets
    participant I as implement
    participant A as implement-tests
    participant R as run-tests
    participant H as ship
  end

  Note over U,S: after the brainstorm greenlight
  S->>U: spec written and reviewed. Not committed. Next: /to-tickets
  Note over U: commit the spec, your call
  U->>T: /to-tickets <spec>
  T->>U: epic and tickets published, spec frozen
  U->>I: /implement <n>
  I->>U: branch committed (local), report
  opt the ticket or spec says something the code cannot do
    I->>U: divergence on the ticket, this ticket stops
  end
  U->>A: /implement-tests <n>
  A->>U: tests committed, evidence matrix
  opt ambiguous rows
    A->>U: questions the spec does not answer. The tests assert nothing there
  end
  U->>R: /run-tests <n>
  loop rounds, up to 4, never asks you
    R->>R: radius run, wide run when due, triage, route fixes, verify
  end
  alt green
    R->>H: carries on into ship in the same run, no Next line
  else breaker: 4 rounds, or 2 without progress
    R->>U: failures parked as bug tickets, for /diagnose once this ships
  else SPEC verdict
    R->>U: divergence on the ticket
  end
  U->>H: /ship <n>, or carried on from a green /run-tests
  H->>H: checks, review, up to two review fix waves (plus static ones), re-reviews
  alt merge gate holds
    H->>H: merge --no-ff, push development, then build, done ticket, branch cleanup
    H->>U: done after merge, with the revert line. Next: devops promotes to main
  else merge gate holds, but a deploy from main, or you ran /ship <n> ready
    H->>U: ready, awaiting review. Stopped: <deploy or ready>. Merging deploys: <what>
    Note over U: GATE: you review the branch.
    U->>H: /ship <n> merge
    H->>H: merge --no-ff, push the target, then after-merge steps
    H->>U: done after merge, with the revert line
  else suite red
    H->>R: back to run-tests, started at once. It takes ship's red result as its round
  else held: a blocking finding or SPEC divergence survived
    H->>U: held, what is parked and why
    Note over U: resolve it, then /ship <n> again, reviews the change since
  else a deploy step only you can do
    H->>U: held, the step named, to do before merging
  end
  Note over U,S: a divergence is yours in every case: choose an addendum<br/>or a superseding spec, then rerun to-spec
```

#### Bug: `/diagnose`

One question, at one gate, after the investigation. The flags answer it in advance.

```mermaid
sequenceDiagram
  box rgb(255,248,197) YOU
    actor U as You
  end
  box rgb(221,235,255) CLAUDE, main thread
    participant G as diagnose
  end
  box rgb(236,226,255) AGENTS, blocking
    participant D as debugger
    participant R as ship-reviewer
  end

  U->>G: /diagnose #35;n, a log path, or pasted text
  G->>G: preserve and redact the evidence, worktree on the integration branch
  loop until it reproduces
    G->>D: investigate
    D-->>G: DIAGNOSIS: red loop, causal chain, variants, origin
    alt cannot reproduce here
      G->>U: the artefact it needs, or a step to run with /wizard
      U->>G: artefact, or done
    end
  end
  alt not a bug, in flight, or spec undecided
    G->>U: stop, with the spec line or Next: /run-tests
  else reproduced
    G->>U: the full DIAGNOSIS and one question
    Note over U: GATE: Fix now | Diagnosis only | Design<br/>--fix or --diagnose-only answers it in advance
    alt Fix now
      U->>G: fix now, as planned or with your change
      G->>D: resume: apply the plan
      D-->>G: fix on disk
      G->>G: verify: red without the fix, green with it, full suite
      G->>R: review, Fix axis
      R-->>G: approved, or findings
      opt a DESIGN finding, or only a workaround fits
        G->>U: back to the gate, Design recommended
      end
      G->>G: commit with RCA and trailers, docs/MISTAKES.md, push
      G->>U: report. Next: /ship <n>
    else Diagnosis only, or Design
      U->>G: diagnosis only | design
      G->>G: diagnosis written on the ticket
      G->>U: report. Next: you take it, or /brainstorm with the diagnosis
    end
  end
```

#### Small change: `minidiff`

```mermaid
sequenceDiagram
  box rgb(255,248,197) YOU
    actor U as You
  end
  box rgb(221,235,255) CLAUDE, main thread
    participant M as minidiff
  end

  U->>M: a small change to a flow that exists
  M->>M: read the files and the pattern, run the scope test
  break scope test fails, or it is unsure
    M->>U: not small. Next: /brainstorm
  end
  break too many files, but every decision is plain
    M->>M: write the design into a ticket, carry on into /implement
  end
  opt one question that blocks and cannot be looked up
    M->>U: one question, with options and a recommendation
    Note over U: at most one round, usually none
    U->>M: answer
  end
  M->>M: file a ticket, make the change, verify
  alt grew: a second question, two real designs, a new word
    M->>M: revert, close the ticket as not planned
    M->>U: bigger than it looked. Next: /brainstorm
  else grew in files or across a module, decisions still plain
    M->>M: revert, hand the design to an implementer
  else stayed small
    M->>U: report and the Closes trailer. It does not commit
    Note over U: commit it yourself, or /ship to review and land it
  end
```

#### Ops: `devops`

Only a production command needs your answer, and each `yes` covers one command. A rollback after a
failed health gate is part of that `yes`, so it runs without asking.

```mermaid
sequenceDiagram
  box rgb(255,248,197) YOU
    actor U as You
  end
  box rgb(221,235,255) CLAUDE, main thread
    participant O as devops
  end

  U->>O: deploy, restart, roll back, check health, promote, tag
  O->>O: sort each command into a tier
  alt read or local
    O->>O: run freely
  else shared: the development stack
    O->>O: rollback line to the ledger, then run
  else prod: main, tags, releases
    O->>U: GATE block: target, now, command, checks, rollback, effect
    Note over U: GATE: yes runs it. Wait, hold,<br/>not yet, or anything else cancels
    U->>O: yes
    O->>O: re-read Now, run the command
    O->>O: health gate
    opt health gate fails
      O->>O: roll back without asking again, health gate on the restored state
    end
  else never: force push, delete volumes, print a secret
    O->>U: refused, with the rule. You can still run it yourself
  end
  O->>U: report, with a numbered checklist of steps only you can do
  opt you want to be walked through it
    U->>O: /wizard on the checklist
  end
```

#### A step only you can do: `/wizard`

Claude does every step it can. A step reaches you only with a concrete reason it could not do it
itself, and you get one chunk at a time.

```mermaid
sequenceDiagram
  box rgb(255,248,197) YOU
    actor U as You
  end
  box rgb(221,235,255) CLAUDE, main thread
    participant W as wizard
  end

  U->>W: /wizard <task>
  W->>W: parse task, targets, branch, done-when
  W->>W: gather versions from the docs and probes
  W->>U: the card, and Chunk 0: read-only probes it could not run
  U->>W: probe output
  opt routes that genuinely differ
    W->>U: question with options and a recommendation
    U->>W: route
  end
  W->>U: roadmap, every step marked me or you
  loop step by step, until the done-when is seen or you stop
    alt a step it can do
      opt hard to undo, shared or outward-facing
        W->>U: DESTRUCTIVE step, backup and dry run first
        U->>W: yes
      end
      W->>W: run it, check the state it left
    else a step it tried and cannot do
      W->>U: one chunk with Yours because: the concrete reason
      Note over U: run it: sudo password, a login,<br/>a browser, a device
      U->>W: pasted output, or done
      W->>W: check the result itself where it can
    end
    W->>W: update the card and the ledger
  end
  W->>U: summary: card before and after, what you did and why, rollback
```

#### Hands-off: `/one-shot`

The whole build lane without you. You are needed only while the prereqs run: the GitHub login and
SSH, a clean tree, the integration branch, onboarding, memory, disk and API keys. After that every
decision a skill would put to you takes its recommendation and is logged, and the report tells you
which ones to read first. Its hooks live in the skill's frontmatter, so they exist only in a session
where you typed `/one-shot`, and they act only while the run ledger reads `running`: they approve
tool calls after the repo's guards have had their say, deny `AskUserQuestion`, and keep the turn
going.

```mermaid
sequenceDiagram
  box rgb(255,248,197) YOU
    actor U as You
  end
  box rgb(221,235,255) CLAUDE, main thread
    participant O as one-shot
  end

  U->>O: /one-shot <idea, ledger, spec or epic>
  O->>O: preflight, fix what it can, baseline verification
  opt something only you can fix
    O->>U: every failing row at once, each with its fix
    U->>O: fixed
  end
  O->>O: bind the run: .epf3/oneshot/<slug>.md reads running
  Note over U: you can leave
  O->>O: brainstorm in waves, every question takes its recommendation
  O->>O: to-spec, spec-reviewer, to-tickets
  loop every ticket, blocked ones included
    O->>O: implement, implement-tests, run-tests
    O->>O: ship merge into development, one at a time, a blocker first
  end
  O->>U: report: review first, built, blocked, skipped, needs
```

### 5. Which skill dispatches which agent

The left box runs in your session; the right box runs in separate contexts and reports back. Every
arrow that crosses the boundary is a dispatch. When an agent is not installed the skill stops; it
never falls back to `general-purpose` or to doing the work in the main thread.

```mermaid
flowchart LR
  subgraph MAIN["MAIN THREAD: skills, in your session"]
    direction TB
    brainstorm(["/brainstorm"])
    minidiff(["minidiff"])
    experiment(["experiment"])
    tospec(["to-spec"])
    implement(["/implement"])
    implementtests(["/implement-tests"])
    runtests(["/run-tests"])
    ship(["/ship"])
    diagnose(["/diagnose"])
    cleanroom(["/clean-room"])
  end

  subgraph SUB["SUBAGENTS: each in its own context"]
    direction TB
    explore{{"Explore<br/>sonnet, read-only<br/>preloads recon, trail"}}
    experimenter{{"experimenter<br/>sonnet, writes only in a throwaway subrepo"}}
    specrev{{"spec-reviewer<br/>opus, read-only"}}
    implementer{{"implementer<br/>sonnet, own worktree, preloads trail<br/>hook: cannot edit tests"}}
    testauthor{{"test-author<br/>opus, blind: reads only test paths<br/>hooks: path guard, test hygiene"}}
    triager{{"test-triager<br/>opus, read-only"}}
    shiprev{{"ship-reviewer<br/>opus, read-only<br/>axes: Standards, Spec, Fix"}}
    visrev{{"visual-reviewer<br/>opus, read-only<br/>reads the audit's screenshots"}}
    uitester{{"ui-tester<br/>sonnet, drives the running app<br/>hook: tester script only"}}
    debugger{{"debugger<br/>opus, own worktree<br/>hook: no debug tags left behind"}}
    documenter{{"clean-room-documenter<br/>opus, reads the original<br/>writes only in the quarantine"}}
    screen{{"clean-room-reviewer<br/>opus, read-only"}}
  end

  brainstorm -.->|"repo facts"| explore
  minidiff -.->|"locate code"| explore
  experiment -.->|"one per card"| experimenter
  tospec -.->|"one per spec"| specrev
  implement -.->|"one per ticket"| implementer
  implementtests -.->|"one per ticket"| testauthor
  runtests -.->|"CODE fix"| implementer
  runtests -.->|"TEST fix"| testauthor
  runtests -.->|"every failure domain"| triager
  ship -.->|"CODE fix"| implementer
  ship -.->|"TEST fix"| testauthor
  ship -.->|"Standards + Spec"| shiprev
  ship -.->|"Visual axis"| visrev
  ship -.->|"testers, then a checker"| uitester
  diagnose -.->|"Fix axis"| shiprev
  diagnose -.->|"one per bug"| debugger
  cleanroom -.->|"spec, gaps, held-out run"| documenter
  cleanroom -.->|"screen, memorisation check"| screen

  classDef typed fill:#1f6feb,stroke:#1f6feb,color:#ffffff
  classDef auto fill:#ffffff,stroke:#1f6feb,stroke-width:2px,color:#1f6feb
  classDef agent fill:#8250df,stroke:#8250df,color:#ffffff
  class brainstorm,implement,implementtests,runtests,ship,diagnose,cleanroom typed
  class experiment,minidiff,tospec auto
  class explore,specrev,experimenter,implementer,testauthor,triager,shiprev,visrev,uitester,debugger,documenter,screen agent
  style MAIN fill:none,stroke:#1f6feb,stroke-width:3px
  style SUB fill:none,stroke:#8250df,stroke-width:3px,stroke-dasharray:6 4
```

| Agent | Dispatched by | How |
| --- | --- | --- |
| `Explore` | `brainstorm`, `minidiff`, `experiment`, `implement`, `implement-tests`, `wizard`, or any session | replaces the built-in `Explore`; reads the recon map first |
| `spec-reviewer` | `to-spec` | once per spec, then one scoped re-review after fixes, blocking |
| `experimenter` | `experiment` | one per approved card, background, several at once |
| `implementer` | `implement`, every ticket; `run-tests` and `ship` for `CODE` fixes | one per ticket, own worktree |
| `test-author` | `implement-tests`; `run-tests` and `ship` for `TEST` fixes | one per ticket; blocking below 3 tickets, background at 3+ |
| `test-triager` | `run-tests`, every failure domain | one per domain, in parallel, blocking |
| `ship-reviewer` | `ship` (Standards and Spec axes); `diagnose` (Fix axis) | two at once for `ship`, then a scoped re-review after each review fix wave |
| `visual-reviewer` | `ship`, on a visual change in a repo with a Preview command | once per ship run, with the two axes, advisory: no fix wave, no re-review |
| `ui-tester` | `ship`, on a visual change that matches a Screens row | one or three testers beside the reviewers, then one checker; once per ticket, advisory |
| `debugger` | `diagnose` | one per bug, blocking; resumed after your gate to apply the fix |
| `clean-room-documenter` | `clean-room` | one per slug, blocking; resumed for review findings, gaps and the held-out run |
| `clean-room-reviewer` | `clean-room` | fresh every screening round, blocking; once more for the memorisation check |

### 6. Shared by every lane

Not steps in a lane. The lanes call on them.

| Piece | Kind | What it does, and who uses it |
| --- | --- | --- |
| `manage-tickets` | skill | every ticket write: claim, scoping a feedback issue, done, bugs, retro tickets, spec divergences. Used by `to-tickets`, `implement`, `implement-tests`, `run-tests`, `ship`, `diagnose`, `minidiff` and `devops` |
| `recon` | skill | the codebase map. `Explore` preloads it, `to-tickets` and `implement` read it, `ship` refreshes it before review |
| `trail` | skill | structural questions: who calls X, what a change to X reaches, a file's API. Routes them to the `LSP` tool or the trail MCP server instead of a grep sweep. `Explore`, `implementer`, `debugger` and `ship-reviewer` preload it |
| `browser` | skill | rules for working in your own Windows browser through the `chrome-devtools` server that `/setup-tools browser` connects (Chrome, Edge, which use the same path as Brave though only Brave has been run; no Firefox): own tabs only, asks before anything that buys, posts, sends or deletes |
| `unslop` | skill | cuts AI tells from Claude's replies to you, never from files |
| `wait-what` | skill | restates the last message in plain words |
| `whats-left` | skill | what waits on you and what comes next, from the status board's open items, the run ledgers and the open tickets |
| `ui-change` | skill | names the change behind a vague request ("make it cleaner"), and builds 2 to 5 versions of a screen to switch between with number keys |
| `/setup-skills` | skill, you type | installs on a machine, onboards a repo once. Turns off Claude Code's bundled skills in each repo (`skillOverrides` and `disableBundledSkills` in `.claude/settings.local.json`) so epf3's `/ship` runs |
| `/vibe` | skill, you type | one session of vibe mode in a project with no epf3 setup: the code and UI rules as advice, and two hard stops (a secret in a commit, a force-push over main, or over the default branch where there is no main). `/setup-skills vibe` sets a project up that way for good, with the stops as git hooks, also for your terminal |
| `/sync-skills` | skill, you type | pulls this checkout, re-runs setup when the pull needs it, moves this repo's working folders under `.epf3/` (the migration), reinstalls installed tools whose folder changed, names onboard drift |
| `/setup-tools` | skill, you type | lists the epf3 tools, or installs or reinstalls one (arguments after the name go to its installer) from the main checkout and writes its tool stamp. Never removes a tool |
| `/skill-feedback` | skill, you type | files a concern about a skill, agent or hook as an issue on this repo |
| `/pause` | skill, you type | before a VS Code restart or update: blocks new subagents, stops every running one, workflow run and background shell this session started (shells are journaled as they start), records what it stopped, says it is safe to restart; `/recover` restarts agents and runs, never shells |
| `/recover` | skill, you type | after a restart, crash or `/pause`: continues cut-off ad hoc agents by ID, hands pipeline work back as the command to retype, relaunches workflow runs. `drop` abandons, `kill` ends a lingering old process. In a fresh session it names the session that owns the work |
| `session-brief.py` | hook, `SessionStart` | prints the lanes, install gaps, the ledgers in flight, sessions with work a restart cut off, and the MODELS and MAIN THREAD rules; when the machine is busy or strained it also carries a busy line |
| `journal.py` | hooks on subagent start and stop, `UserPromptSubmit`, `Agent`, `SubagentHandback`, `Workflow`, background `Bash` | the dispatch journal: one line per event in `.epf3/dispatch/<session>.jsonl`, gitignored, so `/recover` knows what a restart killed. Refuses new subagents while a session is paused. On each prompt it shows you one line per report an old process's agent finished that `/recover` has not handed over (`undelivered report from <agent>, type /recover`), never the report |
| `guard-dispatch.py` | hook, `PreToolUse` on `Agent` | refuses to dispatch `implementer`, `test-author`, `debugger`, `ui-tester` or the clean-room agents when their guard hooks would not fire, any build-lane agent from a session that ran a clean room, a pipeline agent on a model other than its pin without a `Model row:` line citing the model table, and an ad hoc agent above sonnet without `Work: reasoning` or `Work: design` |
| `guard-limits.py` | hook, `PreToolUse` on `Agent` and `Workflow` | refuses new subagents and workflow runs once a usage window is down to its stop budget (5-hour: 2 + 0.5n % left, weekly: 0.5 + 0.1n % left, n = every live Claude session on this machine plus their running subagents); the conversation is never blocked. Reads the usage Claude Code caches in `~/.claude.json` (the `/usage` panel's numbers) and, only on a dispatch attempt, refreshes it in the background with `claude -p "/usage"`: a local command, no model request, no credential read. Every 2 h while the 5-hour window is at or under 70% and the weekly at or under 95%, every 20 min above that, every 2 min past 90% / 98%; a failed refresh waits as long. Lifts by itself at the reset |
| `epf3-slot [--slots N] -- <command>` | command, setup links it to `~/.local/bin` | runs a heavy command (full suite, build, harness) through machine-wide slots, kernel-released file locks in the epf3 state directory, and records itself as a holder. Always nice 10. Calm: silent. Busy or strained: one busy line. A slot also holds a memory budget, `worker_mem_gb` in `machine.json` (default 2 GB per worker): a start takes at most the slots available memory covers at that budget per slot. With no free slot, or none the memory covers, it waits with no time limit, saying so about once a minute with the holders, and never runs without a slot. Below the critical memory floor it waits too. `--slots N` holds up to N and keeps acquiring as they free, within the same memory cap. The command starts with `EPF3_SLOTS` set to the slots it holds at that moment, at least 1 (1 for a run with no slot or a direct run). A wrapper error runs the command directly |
| `epf3-slot --status` | command, setup links it to `~/.local/bin` | prints the machine level (calm, busy or strained, from the 1-minute load, cores and available memory; thresholds overridable in `machine.json` under the epf3 config directory), the slot count, the per-worker memory budget in force, every holder (repo, command, slots, minutes), and every live Claude session on the machine with its repo and running agent count: the same live-session view `guard-limits.py` counts from (`hooks/machine.py`) |
| `edit-counter.py` | hooks on `UserPromptSubmit` and `PostToolUse` (`Edit`, `Write`, `NotebookEdit`, `Agent`, `Task`, `Workflow`) | advisory: after 8 inline file edits by the main thread since the last dispatch that ran or your last message, adds a note to hand the rest to an implementer. Never denies; ledgers, the glossary, ADRs and memory are not counted |
| `typed-commands.py` | hook, `UserPromptSubmit` | when a message has lines after the first that start with `/<name>`, `<name>` a skill installed under `.claude/skills/`, adds context naming each with its arguments in the order typed, as your own commands to run one after the other. Claude Code starts a command only at the start of a message, so these would otherwise be plain text. Skips the first line, a line inside a code fence, an unknown name and a `/name` mid-sentence; silent when there is none. Never denies |
| `suite-advice.py` | hook, `PreToolUse` on `Bash` | advisory: when a suite or build command that does not start with `epf3-slot` is about to run on a busy or strained machine, adds the busy line and the advice to run it through `epf3-slot`. Silent on a calm machine; never rewrites or denies the call |
| `context-nudge.py` | hook, `Stop` | advisory: when a turn ends with the context at 500k or more, shows you (never the model) the size and that `/clear` before new work would pay. At most once per 100k of growth; a drop under 500k re-arms it. Silent while background work is running and in a `/one-shot` run |
| `guards.py` | hook, `PreToolUse` | the one process per tool call that runs the guards below, and the `implementer`, `test-author` and `ui-tester` guards by agent; a guard that crashes decides nothing and the others still do |
| `guard-git.py` | hook, `PreToolUse` on `Bash` | blocks `--no-verify`, force pushes, pushes to the default branch (main-only repos excepted, `MAIN_ONLY_REPOS`: epf3-skills and the profile repo EpichilFire3 have no integration branch), and pushes of any branch but `main`, `development` and `hotfix/` |
| `guard-quarantine.py` | hook, `PreToolUse` on file, shell and web tools | while a clean-mode clean room exists, denies the clean side its source, copies, research, upstream URLs and name, and logs each denial. Returns at once when there is none |
| `run_guard.py` | hooks on `PreToolUse` and `Stop`, from `/one-shot`'s frontmatter | only in a session where you typed `/one-shot`, and only while its run ledger reads `running`: approves tool calls once the repo's guards have passed them, denies `AskUserQuestion` and a floor of credential and destructive commands, and keeps the turn going until the run is done |
| `post-commit`, `post-merge` | git hooks, written by setup | rebuild the trail map in the background after each commit or merge; structural only, never `--deep` |

## Where things are

| Path | Holds |
| --- | --- |
| `skills/` | 30 skills, each with its references, profiles, prompts and skill-owned hook scripts |
| `agents/` | 10 subagents the skills dispatch; `agents/README.md` explains each one's wiring |

## Inspired by

Ideas in these skills come from [gstack](https://github.com/garrytan/gstack),
[mattpocock/skills](https://github.com/mattpocock/skills),
[pstack](https://github.com/cursor/plugins/tree/main/pstack),
[web-agent-testers](https://github.com/pierridotite/web-agent-testers),
[mobile-agent-testers](https://github.com/pierridotite/mobile-agent-testers),
[agent-browser](https://github.com/vercel-labs/agent-browser), and posts on X by gwevans6,
Hartdrawss and vineerpasam. [SOURCES.md](SOURCES.md) has the commit read of each project and the
links to the posts.
