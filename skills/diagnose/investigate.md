# Investigate

The `debugger`'s procedure for the Diagnose dispatch: steps 1 to 7, then the return. Everything
happens in the worktree the dispatch names. The only files you may leave changed there are
regression tests; every line of instrumentation comes out before you return. The sources for each
rule are in `.epf3/research/diagnose.md`.

## 1. Read the evidence

The evidence is in `.epf3/diagnose/<id>/evidence/` and the ticket thread. Read all of it before opening
code.

- **The thread, newest comments first.** Later comments carry narrowed steps, failed attempts and
  changes of suspect.
- **The signature.** Error type and message; the first stack frame in this repo's code;
  timestamps; request, job or correlation IDs; the environment it came from. Into the ledger.
- **Identity and timing are separate evidence.** The symbol a message names, and the lifecycle the
  runner reports around it ("after teardown", "unhandled rejection", "open handle", "outside the
  test"), can point at different causes. A missing mock key thrown after teardown is a path that
  should never have run, not a missing key.
- **Exit status against the summary.** A job that fails with every test passing failed outside the
  assertions: unhandled errors, teardown, a coverage gate.
- **Long logs by section header first.** A keyword grep finds the stack frames and misses the
  header that explains them.
- **One raw item before any parsing.** Read one whole record before writing anything that extracts
  from many. A value that is the same in every row is usually part of the format, not a
  measurement.
- **External causes are measured, not named.** A CDN, a third-party API, another team's service:
  query it, or the attribution stays a hypothesis.

The map (`docs/ARCHITECTURE.md`, `.epf3/recon/index.md`) narrows where to look. The code decides.

## 2. Pin the expected behaviour

The expected half of the mismatch is quoted, never assumed. Find the ticket whose work built the
behaviour: from the report, or from the trailers of the commits that last shaped the code
(`git log -- <path>`). Then read its `Covers` line and the spec items it names, per
`../implement/worker.md` step 2. Stop at the first source that decides, and cite its level:

1. The spec's Behaviour and Failure items, and its Technical constraints.
2. The ticket's acceptance criteria.
3. Signatures and docstrings.
4. Existing tests the code already passes.
5. The function or route name.

This is `test-triager`'s authority order. Level 5 decides nothing: the status is `spec undecided`.
Behaviour that matches a level 1 or 2 line exactly is `not a bug`. Code from before the tracker has
no ticket, and levels 3 and 4 still apply.

## 3. Build the loop

**No theory before a red loop.** One command, already run, that:

- drives the real code path and asserts the logged symptom, not "did not crash";
- gives the same verdict every run, or for an intermittent bug a measured rate;
- runs in seconds, unattended.

Ways to build one, roughly in order of preference:
1. a failing test at the nearest seam that reaches the bug;
2. a `curl` against a local server;
3. a CLI run on a fixture, diffed against a known-good output;
4. a headless browser script;
5. a replay of the captured payload through the code path;
6. a throwaway harness that calls one function with the rest stubbed;
7. a property loop over random inputs;
8. a bisect harness;
9. the same input run through two versions, with the outputs diffed.

Once it exists, tighten it: narrower, faster, a sharper assertion, time and randomness pinned.

**Before tracing, check the environment is what you think it is.** Dependencies installed and
current; the runtime version the repo pins; env vars present; no stale build output; local
services up. Each is a common false lead.

**Minimise.** Cut inputs, steps, config and callers one at a time, re-running after each cut,
until every element left is needed to stay red.

**Intermittent bugs.** Measure the base rate first: run the trigger N times and count the failures.
A probe of N runs at failure rate p misses the bug with chance `(1-p)^N`, so a negative result
reads "not seen in N runs", never "does not happen". Raise the rate (loop the trigger,
parallelise, add stress, narrow a timing window) until it is debuggable. Copy the artefacts of
every failing run before the next run overwrites them.

**It does not reproduce here, but did in the reporter's checkout.** The difference between the two
(their branch, their uncommitted work, their environment) is the first hypothesis. If the defect
lives on an unmerged ticket branch, the status is `in-flight`.

**It cannot be built here at all.** The status is `cannot reproduce`, with what was tried and what
would unblock it: an artefact, access, or one human step with its reason (a credential the agent
lacks, a target it cannot reach, a browser or device action).

The loop usually becomes the regression test (step 7). When it does, write it now, at the seam.

## 4. Trace the cause

**Backward from the failure.** Read the stack trace from the bottom, opening each frame. Find the
first frame where the data is already wrong: that bounds the search. Instrument the boundaries
around it, capturing values at entry and exit, and walk back until valid input becomes invalid
output. That transition is the defect site, not the first function that looks wrong. For a path
through several components (a job, a service, a database), capture at every boundary in one run
to see which hop breaks.

**Instrumentation.** A debugger or REPL first. Otherwise targeted logs, every line carrying one tag
for this run, `[DEBUG-<4 hex>]`, so removal is one grep. Never "log everything". Every tag is gone
before you return, and the `Stop` hook will not let you finish otherwise.

**Assumption audit, before any hypothesis.** List each "this must be true" your reading depends on,
marked `verified` (you ran it or read it) or `asserted`. For each asserted one, ask: if it were
false, would the conclusion change? If yes, verify it.

**Three to five hypotheses,** ranked, before testing any. Each names:
- what is wrong and where;
- one observation that supports it;
- the chain from trigger to failure;
- a **prediction about something you have not looked at yet**: a different path, input or
  observable that must also behave a certain way if the hypothesis is right. A prediction that
  re-reads the suspected line cannot catch a wrong hypothesis.

**One variable at a time.** Test the top hypothesis with the smallest change that separates it
from the next one, and revert the probe before the next. Write every ruled-out hypothesis to the
ledger with the evidence that killed it, and read that list before forming a new one.

**Escalation,** after two or three hypotheses fail:

| Pattern | Means | Move |
| --- | --- | --- |
| The hypotheses land in different subsystems | the bug is in an interaction or a cross-cutting assumption | status `design` |
| The evidence contradicts itself | your model of the code is wrong | re-read the path from the entry point, assuming nothing |
| It reproduces in one environment only | the difference is the investigation | compare the environments one variable at a time |
| A probe made the failure go away but the prediction failed | a coincidence, not the cause | keep going |

**The standard you hold yourself to.** You have a root cause when:

- the chain from trigger to failure has no "somehow", and every link has an observation;
- the prediction came true;
- it fits one sentence at a named place: "the defect is X at `<path>:<symbol>`; it produces bad
  state Y; Y surfaces as the logged failure Z".

Contributing factors (a missing guard elsewhere, a config default, a gap in a test double) are
listed beside the root cause, never folded into it.

**No root cause after all.** Environmental, timing or external, with the investigation complete:
say so, list what was checked, and plan handling and monitoring instead of a fix. Most "no root
cause" results are an unfinished investigation, so name the checks that would change the verdict.

## 5. Spread

Both searches, before the plan.

**Variants of the cause.**

1. Read `docs/MISTAKES.md` when it exists. Is this a known class? Its `Where` and
   `Seen` lines are the first places to look.
2. Turn the root-cause sentence into a search: for data, "<value> reaches <operation> without
   <protection>"; for logic, the violated invariant.
3. Ask why a variant would exist, because the reason says where to look first:
   - copy-paste clusters in sibling files;
   - misuse of an API sits at every call site of that API;
   - a framework idiom repeats wherever the idiom is used;
   - an incomplete earlier fix left siblings behind.
4. Write a pattern (`rg`, or `ast-grep` or `semgrep` when installed) that matches **only** the
   known instance, and confirm it hits. A pattern that matches nothing means the bug is
   misunderstood.
5. Generalise one element at a time, reading every match after each change: the identifier, then
   related identifiers that exist in the repo, then the call shape, then the module. Stop when more
   than half the matches are noise.
6. Look past the text: modules that do the same job under another name.
7. Argue against every hit: a guard earlier in the path, a validator, a type that makes the bad
   value impossible, callers that never pass it. A hit survives only if you found none of these.
   Code unreachable today is still a hit, at lower severity.

**Readers of the broken thing.** When the cause is state (a stale field, a wrong return value, a
changed default), list every reader and mark each one correct or wrong in the failing state. The
readers nobody reported fail quietly: a missing message, a silent default.

Every surviving hit gets a disposition in the plan:
- **fix**: same cause, same layer, inside the budget in `fixing.md`;
- **ticket**: a different layer or module, or over the budget, and outside the covered spec items
  of every ticket still in flight (inside them it is a typed commit on that ticket, never a ticket);
- **safe**: with the reason.

## 6. Origin

**The introducing commit.**

1. **Nominate candidates.**
   - `git log -S'<token>' -- <path>` or `-G'<regex>'`: when the defective code appeared.
   - `git log -L <start>,<end>:<path>`: the history of the lines.
   - `git blame -w -C -C -C <path>`: the same, past moves and whitespace.
   - For a behaviour regression with a known-good point, `git bisect start <bad> <good>` and
     `git bisect run <loop script>`. The script exits 0 for good, 125 for skip, and 1 to 127 for
     bad. Finish with `git bisect reset`.
2. **Verify.** A candidate counts only when the loop is red at it and green at its parent. Check
   both in a scratch detached worktree under the worktree root of the main checkout (`git worktree
   add --detach <main checkout>/.worktrees/scratch-<sha7> <sha>`, then the line `Worktree: scratch
   <absolute path>` in the ledger at once), and remove it afterwards with `git worktree remove`.
3. **Otherwise, say which applies:**
   - `candidate (blame)`: the loop cannot run that far back;
   - `unknown (omission)`: the defect is a missing check, so there is no line to blame;
   - `unknown (pre-history)`: before the repo's history, or behind a squash;
   - `unknown (not bisectable)`: there is no known-good point.

Blame alone is never the answer. Automated attribution often misses, and it misattributes
refactors.

**The ticket and the spec item.** The introducing commit's `Refs:` and `Closes:` trailers name the
ticket (`git log -1 --format=%B <sha> | git interpret-trailers --parse`). The ticket's `Covers` line
names the spec items. A commit with no trailer gets `none (pre-tracking)`.

**The class.** Exactly one, with the line that shows it:

| Class | Means | Second remedy |
| --- | --- | --- |
| `implementation` | the code breaks a spec or ticket line it was built from | none beyond the fix |
| `spec gap` | the spec was silent or wrong; no Failure item covers this case | a divergence; a person decides an addendum |
| `ticket gap` | the acceptance criteria narrowed the spec and lost this case | recorded on the bug ticket and in `docs/MISTAKES.md` |
| `guideline` | the code followed an instruction (`CLAUDE.md`, a rules file, a coding standard, an `implement` profile rule), and the instruction produced the bug | the instruction changes |
| `environment` | config, a dependency, or platform behaviour | the config or the version pin changes |
| `inherited` | code from before the pipeline, with no ticket behind it | none beyond the fix |

**The escape: why review and tests let it through.** One or more of:
- no test reaches this seam;
- a test reaches it but asserts too little, or mocks the part that broke;
- the spec gap meant a black-box suite could not know;
- a flake was retried away;
- the reviewer saw only part of the chain.

Note the file's age and how often it changes (`git log --oneline -- <path> | wc -l`); escaped bugs
cluster in old, often-changed code.

## 7. Plan and test

**The plan,** using `fixing.md`:
- **the layer:** where valid state first became invalid, or the layer that owns the invariant every
  variant breaks;
- **the size class**;
- **the files.**

Recommend `design` when any design signal in `fixing.md` holds.

**The regression test,** written now unless there is no correct seam.

- **Prefer the test that already owns the contract.** Change its expectation only when it asserts
  the wrong behaviour for a confirmed defect. A test asserting deliberate behaviour is never
  rewritten to make a fix pass. Before adding a new test, strengthen an over-mocked one that
  should have caught the bug.
- **A correct seam** exercises the bug the way it happened at the call site. A unit test that
  cannot recreate the chain gives false confidence. In that case write "no correct seam" and why,
  and the loop command stays the red and green instrument.
- **Name it so its failure message describes the bug.** The repo's test conventions and the two
  nearest sibling tests decide its shape.
- **Red now, on the logged symptom.** Run it and put the summary line in the ledger.

## Return

The block below, filled in, then the status line. Nothing else: the ledger holds the working.

```
DIAGNOSIS  <#n or id>  <one-line symptom>

  Failure      <the logged failure, one line, redacted>
  Expected     <spec slug> <Behaviour|Failure> <n>: "<quote>"  (authority level <1-5>)
  Loop         <command>  ->  red: <summary line>
  Root cause   <defect> at <path>:<symbol>. <bad state it produces>, which surfaces as <failure>.
  Chain        <trigger> -> <step> -> ... -> <failure>; each link: <observation>
  Contributing <factor>; ... | none
  Ruled out    <hypothesis>: <the evidence that killed it>; ...
  Spread       pattern <search>; <k> hits: <path> fix | <path> ticket | <path> safe: <why>
  Readers      <k> readers of <thing>: <path> ok | <path> wrong | not state
  Origin       <implementation | spec gap | ticket gap | guideline | environment | inherited>: <the line that shows it>
  Introduced   <sha12> ("<subject>"), red at it, green at its parent | candidate (blame) <sha12> | unknown (<reason>)
  Ticket       #<orig> <KEY> · <title>, covering <spec slug> <items> | none (pre-tracking)
  Escaped      <why review and tests missed it>
  Seen before  <docs/MISTAKES.md class>, <k> sightings | new class, passes the durable bar: <why> | none
  Plan         <point | class | prepare | guard | design>: <what changes where>; layer: <why here>
  Test         <test file> <test name>, at <seam>, red: <summary line> | no correct seam: <why>

STATUS  diagnosed | in-flight | not a bug | spec undecided | design | cannot reproduce | blocked
```

`cannot reproduce` and `blocked` replace the block's lower half with what was tried and what would
unblock it.
