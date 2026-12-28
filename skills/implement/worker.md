# Implementer worker document

The working instructions of the `implementer` agent, one ticket per worker. The orchestrator
(`SKILL.md`, which the worker does not read) has already claimed the ticket (naming the branch), recorded the base SHA, created the ledger
and made the worktree, with the branch checked out in it from `origin/<integration>`, and
dispatched the worker into it; this document is the process from the read to the report.
The worker never claims.

No file is read twice: each one named here is read once, at the step that names it. The profiles
are read at step 3, `unslop-code.md` at step 7 and not before, and the tracker reference only for
a tracker write (divergence, blocked, below). A branch reference
document (a profile the tables select, `unslop-code.md`) that cannot be found is an install gap:
stop and report it as one, the way a missing agent is reported, and do not improvise the branch.
A missing tracker section is `blocked`, below, not an install gap.

## Ledger

`.epf3/implement/<n>.md`, gitignored, one per ticket, in the main checkout at the absolute path the
dispatch hands over, never in the worktree. Header and line formats per `ledger.md`, next to
this file (`Spec:` is `none` for an `origin=minidiff` ticket). Then the plan, the rulings, one progress line per step, the commands run
with their output summarised, and the report.

The visual audit's output folder, `.epf3/implement/<n>.visual/`, sits beside the ledger and the
sidecar (step 6).

If `.epf3/implement/` is not ignored, say so in the report. Do not edit `.gitignore`; it belongs to
`setup-skills`. Commit by path (below), so an unignored ledger never lands in a commit.

**Resume.** A ledger for this ticket already on disk means a previous run (an old layout is read as
`ledger.md` says). Read it, then
`git log origin/<integration>..<branch>`, and continue from the last progress line. Trust the
ledger and the log over memory.

## Process

The worker runs these steps, one ticket per worker. Step 1, the claim, the branch name, the base SHA,
the ledger and the worktree with its branch, was the orchestrator's, done before the dispatch. The
worker's first act is to check that the worktree it was handed holds the branch the dispatch names
(`git -C <worktree> branch --show-current`; any other branch is `blocked`), then to set up its
dependencies per `../ship/checks.md`, Worktree dependencies. It starts in the main checkout, so
every shell command runs from the worktree and every file-tool path is absolute.

2. **Read**, in this order, and write what was found to the ledger.
   - **The ticket**: `What to build`, `Acceptance criteria`, `Covers`, `Demo`, `Out of scope`.
   - **The spec, narrowed.** An `origin=minidiff` ticket has none; skip this item, the body is the
     authority. Otherwise the Behaviour and Failure items named in `Covers`, the Data flow
     paths that touch them, `Technical constraints` in full, `Rejected options` in full, and
     `Open questions`. Not the rest. The ticket is what gets built; the spec says how the
     behaviour must hold and what was already thrown away. Never re-slice it.
   - **`docs/CONTEXT.md`** for names, when it exists. Glossary terms exactly.
   - **The map.** `docs/ARCHITECTURE.md` and `.epf3/recon/index.md` per `recon`'s read rules: narrow, then
     read the real files. When locating takes more than a couple of reads, search with your own tools (the trail map tools, Grep, Glob); a fact the repo does not reveal is a `needs context` report.
     The Invariants section is read whole, whatever the narrowing, and the ticket's requirements are
     checked against it.
   - **The neighbours.** For every kind of file the change will touch, the two nearest siblings,
     in full. This is the rule the profile emphasises and it happens before any planning.
   - **The helpers.** Search by name and in the shared folders for anything you are about to
     write. Record what exists and what you checked.

3. **Load the profiles.** Three layers, in this order, all next to this file.

   `profiles/core.md`, always. How code is written, in any language.

   Then the goal profile, by what the change the ticket asks for runs on:

   | The change runs | Goal profile |
   | --- | --- |
   | on a server: request handlers, services, queries, migrations, jobs, auth | `profiles/backend.md` |
   | in a browser: pages, components, hooks, client state, styles | `profiles/frontend.md` |
   | both, because the repo holds both halves or the ticket crosses | both, backend first |
   | neither: a script, a CLI, a library with no caller outside itself | neither, and say so in the report |

   When the ticket's change also alters what renders (pages, components, markup, styles), the
   visual profile `profiles/frontend-visual.md` follows the frontend profile, so the order is core,
   frontend, visual, stack. A ticket that changes only hooks or client state does not load it. The
   defaults `profiles/frontend-visual-defaults.md` are read only when the repo has no token set.

   Then exactly one stack profile, by detection:

   | Found | Profile |
   | --- | --- |
   | `@nestjs/core` in `package.json` dependencies | `profiles/typescript-nestjs.md` |
   | `fastapi` in `requirements.txt` or `pyproject.toml` | `profiles/python-fastapi.md` |
   | `next` in `package.json` dependencies | `profiles/typescript-nextjs.md` |
   | `vite` in `package.json` and no `next` | `profiles/typescript-react-vite.md` |
   | none of these | core and the goal profile alone, and say so in the report |

   The goal profile says what backend or frontend work has to get right whatever the framework.
   The stack profile says how this framework does it, and wins where the two are specific about
   the same thing. Neither overrides a security or correctness rule in the goal profile.

   Repo-local rules under `.claude/rules/` load on their own when a matching file is read. The
   ticket says what, the profile says how. Where the profile and the repo's existing code
   disagree, the profile wins for the code you write, and the disagreement is a Noticed item
   (`../manage-tickets/SKILL.md`, Discovered work). The repo decides only where the profile is
   silent, by its majority pattern.

4. **Plan the diff.** Into the ledger, before the first edit.

   ```
   PLAN #<n>
     Touch    <path>   <what changes>
     Add      <path>   why a method on <existing file> did not do; sibling copied: <path>
     Reuse    <helper> from <path>
     Schema   <migration yes/no; generated files to regenerate>
     Idioms   <framework APIs in the profile's docs-first list, and the version checked>
     Verify   <commands>
     Budget   ~<lines>, <files>. Over 500 lines or 10 files: said here, never split silently.
   ```

   Ambiguity gets a ruling, not a question: `Ruling: <what> - <why> - <cost if wrong>`. The
   only stops are an irreversible operation, a security-sensitive action, a side effect outside
   the worktree (step 6's suite-history record is not one), and a ticket so broken that every
   path is a guess. Those become blocked.

5. **Edit.** Follow the plan and the profile. A deviation from the plan is written to the ledger
   as a ruling before it is made. Nothing outside the plan, except the documentation correction below.

   Before bulk work (many files, items or API calls), look for a batch mechanism or safe
   parallelism that the machine has the memory for; a long serial loop is never the default.

   **Documentation the change makes wrong** (a README, a file under `docs/`, a usage or help text) is
   corrected in this step, whether or not the plan named it. Correct what is now false; write no new
   documentation. Each corrected path goes on the report's `Docs` row with the lines the correction
   added and deleted in it (`+<a> -<d>`, as `git diff --numstat` counts them), and those lines are not
   counted by the size check or the `Budget` line. Count the corrected lines only: other lines in the
   same file, and a doc the ticket itself asks for, are ordinary work and are counted.

6. **Verify.** The stack profile's commands: format, lint, type check, the regeneration command
   for any generated file, and the two test runs below. With no stack profile, the static
   commands are only the format, lint and type commands the repo defines itself (its
   `package.json` scripts, the tool config in `pyproject.toml`, a Makefile), run as written; none
   defined, none run, and the report says so. The two test runs need no profile: with none, the
   radius run is `radius.py` and the wide run is the `Wide-run command:` line, else the repo's
   full command, as the bullets below say. Never add a rule flag the repo's config does not set
   (`--select`, `--ignore`, `--max-line-length`). Summarise output into the ledger. A wrong test
   is a divergence, not an edit. "Not verifiable" is a legal line in the report, with the reason.
   A runner the plain command cannot find is not "not verifiable" until the repo's own way of
   running it has been tried, in order: `uv run` in a uv project, `uv run --no-project --with
   <runner>` when `uv` is on the path, the repo's `.venv/bin/`, `npx` for a node runner; the
   report names each command tried.

   **Test runs, after step 8's last commit.** The selector reads the head tree and the suite
   history keys a result by tree, so neither run happens on a working tree. Each has a timeout,
   and the wide run is the widest the implementer makes: never a full run. Only the radius run is
   serial; the wide run goes parallel where its runner does.
   - **Radius run**, the profile's radius row over the ticket's diff, `--base <base>` (the
     header's `Base`) to `HEAD`. With no profile the row is
     `python3 <skill dir>/../run-tests/radius.py --base <base> --head HEAD` and the command it
     prints, pytest's or, for a jest or vitest repo, the runner's own related-test command; a repo
     whose tests run on none of the three has no selector, which is `all`. Paste its radius block
     into the ledger as the selector prints it, with the command's summary line verbatim after it.
     In the first verify, a selection
     of `all`, or a selector that fails, is the wide run: run no radius command, say why in the
     block, and take the wide run below as the one run. In a fix round it is not: an answer of
     `all`, or a selector that fails, runs no wide run, only the tests the findings name
     (`agents/implementer.md`, Fix rounds), and `run-tests` or `ship` takes the wide run when the
     fix made it due. A selection of `none` runs no test, and
     when every changed file hit the `docs` rule no wide run is due either: the ledger says so.
     A red run is read and fixed in a new commit, then confirmed once over that commit alone
     (`--base` the head that ran red). Red again: report it, never a third run.
   - **Wide run**, once, after a green radius run or in place of one that answered `all`, with
     the profile's wide-run row. With no profile it is the command a `Wide-run command:` line of
     the repo's `## Agent workflow` block names, else the repo's full command. Either way it runs
     through `epf3-slot` the way `run-tests` takes it, parallel where its runner supports it (the
     full command rows of `../implement-tests/profiles/python-pytest.md` or `typescript-jest.md`,
     the xdist check included), never forced serial. A result already recorded for this tree
     (`python3 <skill dir>/../run-tests/suite-history.py result --kind wide`, which prints
     `<outcome>  <line>` or `none`) is reused, green or red, not run again. Otherwise have the
     command write the workers it got to the sidecar path the dispatch handed over (`sh -c 'echo
     "$EPF3_SLOTS" > <sidecar>; <command>'`, an absolute path in the main checkout, never one
     relative to the worktree), save the runner's summary lines with the shell to a file beside
     the ledger, and record the run: `python3 <skill dir>/../run-tests/suite-history.py record --ticket <n> --sha HEAD
     --workers <w> --summary <file> --kind wide --outcome green` (`red` on a failure), `<w>` the
     number in the workers file (`1` for a serial run, `unknown` for a runner that could not be
     read). The record appends one line to the suite history in the repo's git directory, which
     every worktree of the repo shares: with the ledger, the sidecar and the visual folder, the
     only writes outside the worktree that the implementer's invariant 1 allows. Copy the `Suite` line it prints into the ledger. A red wide run is fixed
     like a red radius run, then the wide run is taken again.

   **Visual audit**, last in Verify and only on a visual change (the ticket loaded the visual
   profile) in a repo whose `## Agent workflow` block declares a `Preview command`; with none, the
   implementer does not run it. It runs after the stack profile's commands, the two test runs above
   included, on the committed head. It goes through `epf3-slot` as a heavy command and writes its
   output to the implementer's visual folder, `.epf3/implement/<n>.visual/` in the main checkout
   beside the ledger:
   `python3 <skill dir>/../ship/visual-audit.py --preview "<the Preview command value>" --out
   <the visual folder> [--repo <the worktree>]`, `--preview` taking the value of the `Preview
   command:` line of the `## Agent workflow` block. Exit 0: no findings. Exit 1: measured findings;
   fix them in your own code as a commit, take one radius run over that fix (`--base` the head
   before the fix), and rerun the audit, at most twice. Exit 2: it could not run, which is the
   `unverified` case below.
   Cite the last audit report in the ledger and the report as evidence, and list every measured
   finding still open: ship's static fix waves take up what remains, and the ticket reports `done`.
   A declared preview that exits, does not answer its URL or has no browser to render in marks the
   audit `unverified` with that reason, and the ticket still reports `done`; ship holds it if the
   preview still fails there. Stress findings are advisory and need no fix.

   **The Demo**, when the ticket has one: run it once, on the committed head, before handing over,
   with a timeout, and put what it printed or showed in the report's `Demo` row. For a UI, start the
   app with the `Preview command` of the repo's `## Agent workflow` block (under `epf3-slot`, stopped
   afterwards by its process ID), and do the Demo's steps against its URL. A Demo that cannot run in
   the worktree (no Preview command, it needs a person, a credential or a service the worktree does
   not have, or a side effect outside the worktree) reads `not run: <reason>`, and the handover goes
   ahead. It is never faked by a test run.

7. **Unslop.** Read `unslop-code.md`, next to this file, now: this is its first read. Run it over
   `git diff <base>...HEAD` and the working tree. Fix what the diff introduced. Report what it did not.

8. **Commit.** Shaped per `../ship/commits.md`: one logical change per commit, a
   refactor before the behaviour it enables, each commit building on its own. Subject in the
   repo's style; a body that says why;
   `Refs: #<n>` on every commit and `Closes: #<n>` on the one that finishes the ticket; the
   co-author line the project conventions require. Commit by path, never `git add -A` or
   `git add .`. `git status --porcelain` is empty before the closing commit except for the
   ledger directory. Never push the branch: it stays local until `ship` merges it into the
   integration branch (`../manage-tickets/github.md`, Branch flow). Never squash or rebase. Step 6's
   test runs follow the last commit.

9. **Report.** Below. Then stop. The ticket stays `in-progress` until `ship` merges the branch and its after-merge run marks it done.

## Discovered work, divergence, blocked

- **Something wrong that the ticket did not ask about**: the rule in
  `../manage-tickets/SKILL.md`, Discovered work. Inside this ticket's covered spec items, whatever
  its size, fix it as its own typed commit on this ticket and name it under `Folded in`. Outside
  them, fold it in when tiny, name the open ticket or spec item that covers it, or write a
  `Noticed` line (`propose ticket` only when important). File nothing. This includes every place where the code you read disagrees with the profile.
- **The ticket or the spec says something the code cannot or must not do**: `manage-tickets`
  divergence. Stop on this ticket. Never reword the ticket, never edit the spec.
  A requirement that would break an invariant stated in `docs/ARCHITECTURE.md` is this case: the
  divergence quotes the requirement and the invariant, nothing is changed for that item, and the
  map is never edited to fit. An invariant the user decided to change, or one the covered spec
  item says changes, is not broken by it: build the requirement, and the map's refresh updates
  the section.
- **Cannot continue**: `manage-tickets` blocked, with what would unblock it. Stop on this
  ticket. Other tickets continue.
- **The fix needs a change inside an existing test file**: change no test. Commit the code part of
  the fix first (step 8), then report `blocked` with the `Test change` field of
  `agents/implementer.md`, Statuses: each test file and the spec item that requires its change,
  as the ticket's `Covers` line names it. The `blocked` comment carries the field.

**The tracker read, only for these writes.** Before the first write, and not earlier, read the
section for that one operation in `../manage-tickets/SKILL.md` (`### divergence <n>`
or `### blocked <n>`), and from `../manage-tickets/github.md` only the sections that operation
section names. Nothing else from either file, and nothing at all when the run makes no tracker
write. When the operation's section cannot be found, report `blocked` with that reason and run no
guessed command; the report says no comment was written, and the orchestrator writes it.

## Report

```
IMPLEMENTED #<n>  <KEY> · <title>

  Branch     <branch>, local. <k> commits: <sha> <subject> ...
  Base       <sha>
  Criteria
    - [x] Given <...>, then <...>.  Evidence: <command>, <what it printed>
    - [ ] Given <...>, then <...>.  Not verified: <why>
  Demo       <the Demo line>: <what it printed or showed> | not run: <reason> | none in the ticket
  Docs       <path> +<a> -<d>, the corrected lines only ... | none
  Files      touched <n>. added <n>: <path> (sibling <path>; <existing file> checked because <why>)
  Audit      <last audit report path, k measured findings open: <list> | unverified: <reason> | not run: no Preview command>   (a visual change only)
  Rulings    <n>. <one line each>
  Unslop     fixed <n> in the diff. pre-existing: folded in <n>, noticed <n>
  Folded in  <what, <path>> ... | none
  Noticed    <line, why it matters> [propose ticket] ... | none
  Ledger     .epf3/implement/<n>.md
```

The block goes into the ledger, with no `Status` row (the ledger header owns it, per `ledger.md`)
and no `Next:` line (the orchestrator adds both when it prints). The worker chooses the status
and writes it to the header: `done`, `done with concerns`, `blocked` or `divergence`.

`done with concerns` when every criterion holds but something in the diff or the ticket deserves
a second look, named. Never `done` with an unticked criterion and no reason.
