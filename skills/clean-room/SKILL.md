---
name: clean-room
description: "Rebuild existing code from a spec instead of from its source. Two modes. port: translate code to another language or stack, keeping its licence, through a spec that pins every semantic difference. clean: reimplement code whose licence we cannot take, behind a mechanical barrier: a documenter agent reads the original in a quarantine outside the repo and writes a behaviour spec, a reviewer screens it for leaked expression, a person signs it off, and only the released spec reaches the build lane. Ends at a released spec; the normal pipeline builds it. Also answers spec gaps and verifies the result against held-out cases and the original."
disable-model-invocation: true
---

# Clean room

Existing code comes in. A spec the build lane can cut into tickets goes out, plus the fixtures
that check it. Nothing else crosses.

Two jobs share the machinery, and the first decision of every run is which one this is.

- **port**: the new code is a translation of the old, under the old code's licence. A
  translation is a derivative work under copyright law and under the GPL's own FAQ, so a port
  never changes the licence and needs no barrier. It goes through a spec anyway, because a
  line-by-line translation carries the source language's semantics into the target silently,
  and the spec is where each difference gets decided.
- **clean**: the new code must not be a derivative of the old, because we cannot or will not
  take its licence (copyleft we cannot ship, proprietary, no licence at all). The people and
  models who read the original never write the new code, and everything between the two
  passes a screen. The barrier is mechanical: `hooks/guard-quarantine.py` denies the clean
  side every path, URL, name and search that reaches the original.

This is not legal advice and it does not make a legal claim. A clean room is evidence of
independent creation, never proof, and no court has ruled on one run by language models. The
report says so every time.

When `SB_RUN_ID` is set, read `../harness-mode/SKILL.md` first. The documenter's
`needs input` and the clean-mode sign-off are gates, sent per `../harness-mode/gates.md`: the
first with the kind that fits, the sign-off as `--kind gate`, options `a: yes`, `b: stop`, the
sign-off block as the `--detail-file`. Only an `a` is a `yes`.

## Goals

1. **The mode is decided, not assumed.** Clean is never inferred from the request. Port never
   changes a licence.
2. **The barrier is a property of the tools**, not of the prompt. In clean mode, the clean
   side cannot read the source, its installed copies, the research that read it, its
   upstream pages, or search for it by name. Every denial lands in the audit log.
3. **The spec carries behaviour and interface, never expression.** No code, no pseudocode
   shaped like the source, no internal names, no comments, no copied prose, no layout.
   `leakage.md` is the contract.
4. **Every semantic difference is pinned.** Overflow, ordering, strings, numbers, errors,
   concurrency, time and the rest, per `semantics.md`, each decided and each checked by a
   fixture.
5. **Correctness is checked without the source.** Fixtures captured by running the original,
   some held back so the build cannot fit to them.
6. **The record survives.** Mode, source commit, licence, every spec version's hash, every
   review, the sign-off, every denial and the verification results, in a hash-chained log.

## Non-goals

- **Not a builder.** It ends at a released spec. `/to-tickets`, `/implement`,
  `/implement-tests`, `/run-tests` and `/ship` build it, unchanged, in a clean session.
- **Not a lawyer.** Relicensing is a person's decision, and for anything shipped outside the
  company, counsel's. The sign-off gate records that a person made it.
- **Not a licence laundry.** A clean run ends in a new name and a new version line, never "the
  next version" of the original. The rewrite that shipped as the original's next major release
  is the case every commentator on the chardet dispute agreed was the mistake.
- **Not a patent shield.** Independent creation is no defence to a patent. Say so when the
  original's domain is one where patents are common (codecs, compression, cryptography).
- **Not `research`.** Research finds and ranks candidates. This rebuilds one that research,
  or the user, already chose.

## Commands

| Command | Does |
| --- | --- |
| `/clean-room <source> [--clean] [--to <language>] [--as <name>] [--scope <surface>]` | Intake, document, review, sign off (clean), release |
| `/clean-room <slug> gap <#n or question>` | Answer a spec gap from the clean side with a reviewed addendum |
| `/clean-room <slug> verify` | After the build: held-out cases, similarity, memorisation review |

`<source>` is a git URL, a local path, or a package name to resolve to its repository.
`--to` defaults to the target repo's stack language. `--as` is the new name, required in clean
mode and defaulted to the original's in port mode. `--scope` narrows the work to the surface
this repo uses, named as the public entry points; the default is the whole public surface.

## Where things live

Everything that has seen the original lives outside every repo and every worktree, so no
checkout can carry it by accident.

```
~/.cleanroom/<slug>/          ($EPF3_CLEANROOM_HOME overrides ~/.cleanroom)
  manifest.json      mode, target repo, source, licence, upstream, names, copies, research
  sessions           the dirty sessions. Written by the guard, never by hand
  audit.jsonl        the record. Written by the guard, never by hand
  source/            the original at its pinned commit
  work/              where the documenter builds and runs the original
  notes/             the documenter's working notes. Dirty
  handoff/           spec.md, addendum-<n>.md, fixtures/. What the screen reviews
  holdout/           cases the clean side never sees
  reviews/           leak scans and reviewer reports
  verify/            similarity reports and the held-out run
```

The slug is the new name, lower-case, hyphenated. The target repo sees only what release copies
into `.spec/`.

## Sides

**Dirty**: the `clean-room-documenter` and `clean-room-reviewer` agents, wherever they run, and
every session registered with `: cleanroom-open <slug>`. Every command of this skill registers
its session first, gap and verify included, so any session that ran it is dirty, and stays
dirty. The guard lets all of them through.

**Clean**: everything else. The build lane runs in a **new session**, started after release,
that has never run this skill. `guard-dispatch.py` refuses to dispatch `implementer`,
`test-author`, `test-triager`, `ship-reviewer` or `debugger` from a registered session, so
building in the dirty session fails mechanically rather than quietly.

The main thread here is dirty by registration, but keep it to paths anyway. It moves files by
path, runs the scans and reads what the screen reads: the handoff, the leak scan, the reviewer
reports. It never opens `source/`, `work/` or `notes/`. Whatever the main thread reads, you read
in its replies, and you are the other way the original reaches the clean side.

In port mode none of this is enforced: the manifest says `port` and the guard ignores it. The
layout, the spec, the review and the fixtures are the same.

## Intake

`--clean` is known from the command, so the first two steps run before anything is read.

1. **Clean mode: switch off project memory.** A project memory replays one session's work
   into later sessions in the same repo, dirty into clean. Write no auto-memory about the
   original from a dirty session. If `claude plugin list`, run in the target repo, shows
   `claude-mem` enabled, disable it there with
   `claude plugin disable claude-mem@thedotmack -s local`. The running session loaded its hooks
   at start and is being recorded anyway, so stop: this session cannot restart itself. Tell the
   user to start a new session and run the same command again. It stays disabled while the
   clean room is live; the report says how to turn it back on.

2. **Register this session.** Run exactly `: cleanroom-open <slug>` as its own Bash call. The
   guard records the session and opens the audit log. Then check that
   `~/.cleanroom/<slug>/sessions` has a line. If it does not, the guard is not firing: the
   skill is not linked, the repo folder is not trusted, or python is missing. Stop and say
   which; in clean mode there is no barrier without it. Registration comes before the source
   arrives because the guard treats a quarantine with no manifest yet as clean-mode, and
   denies it to every session it does not know.

3. **Resolve the source.** Clone or copy it to `source/`, pin the commit, and read its licence
   from the licence file and the package metadata. Several licences, or none: record exactly
   what was found. No licence at all means all rights reserved.

4. **Decide the mode.**
   - `--clean` given: clean.
   - Not given: port. Then check that a port is possible. It is not when the source has no
     licence, is proprietary without a licence to us, or is copyleft and this repo is not
     under a compatible licence. Stop and say which, and that the choices are to take the
     licence or rerun with `--clean`. Never switch to clean on your own.
   - Either mode: a licence that forbids reverse engineering, or a source we have no lawful
     copy of, stops the run. Name the term.

5. **Find the other copies** in the target repo, for the manifest.
   - Installed copies: `node_modules/<name>`, `site-packages/<name>` under any virtualenv in the
     repo, `vendor/<name>`, found with `find <repo> -type d -name <name> -not -path '*/.git/*'`.
   - Tracked copies: `git -C <repo> ls-files | grep -i <name>`. **In clean mode a tracked copy
     blocks release.** Every worktree checks it out, and ripgrep searches tracked files, so no
     guard keeps a clean agent from stumbling over it. It has to leave the repo on its own
     ticket before the clean lane starts. Say so now, not at release.
   - Research that read it: `grep -il <name> <repo>/.research/*.md`, each checked for a
     `Clean room:` header line or a dossier on the original. See `research`, Licence.

6. **Write `manifest.json`.**

   ```json
   {
     "slug": "<slug>", "mode": "clean | port", "repo": "<absolute target repo path>",
     "source": {"origin": "<url or path>", "commit": "<sha>", "licence": "<as found>"},
     "target": {"language": "<language>", "name": "<new name>", "licence": "<target repo licence>"},
     "scope": "<whole public surface | the entry points named>",
     "upstream": ["<repo URL>", "<registry page>", "<docs site>"],
     "names": ["<distinctive name>"],
     "local_copies": ["<absolute path>"],
     "research": ["<absolute path>"]
   }
   ```

   `names` holds only names distinctive enough that blocking them costs nothing: the package
   and repository names. A name that is also an ordinary word (`requests`, `yaml`) goes in
   `upstream` as its URLs instead, or every search for the ordinary word is denied.

7. **Log the intake.** `: cleanroom-log <slug> intake <mode> <origin>@<commit> <licence>`.

## Document

Dispatch the documenter per `documenter-prompt.md`: blocking, `subagent_type:
clean-room-documenter`, the payload is paths and the mode. It studies the original, runs it in
`work/`, captures fixtures, and writes `handoff/spec.md` and `handoff/fixtures/`, with the
held-back cases in `holdout/`. Its contract is its own system prompt.

`needs input` from it is something only a person has: which of two public behaviours the
target should keep, whether a deprecated entry point is in scope. Ask the user, then resume the
same agent with the answer.

## Screen

Three layers, in order. Each round's results go to `reviews/`.

**1. Leak scan (clean mode).** Mechanical, by the main thread, with existing tools:

```bash
Q=~/.cleanroom/<slug>; R=$Q/reviews; n=<round>
# identifiers of six or more characters the spec shares with the source
grep -rhoE '[A-Za-z_][A-Za-z0-9_]{5,}' "$Q/source" | sort -u > "$R/source-idents"
grep -rhoE '[A-Za-z_][A-Za-z0-9_]{5,}' "$Q/handoff" | sort -u > "$R/handoff-idents"
comm -12 "$R/source-idents" "$R/handoff-idents" > "$R/shared-idents-$n"
# runs of eight words the spec shares with the source's comments, strings and docs
shingles() { tr -cs 'A-Za-z0-9' '\n' | tr 'A-Z' 'a-z' |
  awk '{w[NR%8]=$0} NR>=8{s=w[(NR-7)%8]; for(i=NR-6;i<=NR;i++) s=s" "w[i%8]; print s}' | sort -u; }
find "$Q/source" -type f -exec cat {} + | shingles > "$R/source-shingles"
cat "$Q/handoff/spec.md" | shingles > "$R/spec-shingles"
comm -12 "$R/source-shingles" "$R/spec-shingles" > "$R/shared-shingles-$n"
wc -l "$R/shared-idents-$n" "$R/shared-shingles-$n"
```

The scan does not judge. A shared identifier is often a public name the interface needs, or an
ordinary word; a shared eight-word run is almost never innocent. The reviewer sorts them.

**2. Review.** Dispatch `clean-room-reviewer` per `reviewer-prompt.md`, mode `spec`, blocking,
with the handoff, the source and the scan files. It returns `approved`, `findings` or `blocked`.
Log it: `: cleanroom-log <slug> review <n> <status> <sha256 of handoff/spec.md>`.

On findings, resume the documenter with the report path; it fixes and returns. Then the scan
and the review again, as round `n+1`. Three rounds without `approved` stops the run: report what
keeps coming back. The main thread never edits the handoff. A spec the orchestrator repaired is
a spec nobody screened.

**3. Sign-off (clean mode).** A person, every time. Show, in one block: the mode, the source
and licence, the new name, the spec path and its sha256, the reviewer's status and advisories,
the scan counts with what the reviewer ruled on each, and the disclosure below. Ask for `yes`.
Anything else stops the run and leaves the handoff where it is.

On `yes`: `: cleanroom-log <slug> signoff <sha256> <who, from git config user.name>`.

Port mode has no sign-off: the review's `approved` releases it.

## Release

1. **Clean mode: no tracked copy is left in the target repo.** Recheck; if one is, stop.
2. **Copy by path**, never by reading and rewriting:
   `mkdir -p <repo>/.spec/<slug>`, `cp "$Q/handoff/spec.md" <repo>/.spec/<slug>.md` and
   `cp -r "$Q/handoff/fixtures" <repo>/.spec/<slug>/fixtures`.
3. **Check the hash.** `sha256sum` of the released spec equals the signed-off one (clean) or
   the approved one (port). A mismatch means something edited it in between: stop.
4. **Log it.** `: cleanroom-log <slug> release <sha256> <fixture count> <holdout count>`.
5. **Report**, below, and stop.

`.spec/` is gitignored, and a released spec is edited only by addenda from `gap`, never by hand
and never by `to-spec`.

## The spec

`to-spec`'s template and writing rules, with these differences. The documenter's prompt carries
them; they are here so the orchestrator knows what it is releasing.

**Header.**

```
# Spec: <new name>

Source: clean room <slug>
Written: <YYYY-MM-DD>
Review: approved by clean-room-reviewer before release
Clean room: <clean | port> <slug>
Fixtures: .spec/<slug>/fixtures/
```

The `Review:` line is written by the documenter and true of every released copy, because
nothing is released without the reviewer's `approved`; the audit log holds the dates.
`to-tickets` needs the line to be there.

Port mode adds `Port of: <origin>@<commit>, <licence>. The port keeps this licence and its
notices.` and `Original: ~/.cleanroom/<slug>/source`, which the port's implementers may read.
Clean mode names no path on the dirty side.

**Sections added**, between `## Solution` and `## Behaviour`: `## Interface`, the public
surface as signatures and data shapes. In clean mode, only what interoperability needs: the
entry points callers use, the formats on the wire and on disk, the error types callers catch.
After `## Data flow`: `## Semantics`, the table from `semantics.md`, every row decided. After
that: `## Examples`, what the fixtures cover, per Behaviour item, and their format.

**Sections changed.** `## Data flow` in clean mode stays at the level of what goes in and what
comes out; the original's internal stages are its structure, and structure is expression.
`## Rejected options` holds what the original does that we deliberately do not reproduce: its
bugs, its deprecated entry points, its undocumented quirks, each with the reason.
`## Technical constraints` in clean mode always carries the identity constraint: the new name,
a version line that starts fresh, and a README line saying it is an independent
implementation of the interface, naming the original only as the interface it is compatible
with.

## Gap

A clean-side worker could not build something because the spec does not say. It arrives as a
`needs context`, a divergence on a ticket, or a `SPEC` verdict from `run-tests`. Register the
session first, as in Intake step 2.

1. Read the question from the ticket, or take it from the command. Questions flow from the
   clean side to the dirty side freely; only answers are screened.
2. Resume or dispatch the documenter, mode `gap`, with the question. It writes
   `handoff/addendum-<n>.md` in `to-spec`'s addendum shape, plus any new fixtures.
3. Screen the addendum exactly as a spec: scan, review, sign-off in clean mode.
4. Release: the addendum file opens with its own `## Addendum <n> (<date>)` heading, so
   `cat "$Q/handoff/addendum-<n>.md" >> <repo>/.spec/<slug>.md`, then `cp -rn` the new
   fixtures. Log `: cleanroom-log <slug> release-addendum <n> <sha256 of the addendum>`.
5. Report. Next, in a clean session: `manage-tickets` amend with the spec path, so the tickets
   pick it up: `Next: manage-tickets amend .spec/<slug>.md`.

## Verify

After the clean lane has built and shipped. Register the session first, as in Intake step 2.

1. **Held-out cases.** Resume or dispatch the documenter, mode `verify`, with the repo's
   integration branch. It runs `holdout/` against the new implementation through its public
   interface only and reports each case as pass or fail, a failure described as behaviour.
   Every failure is a gap: run Gap on it.
2. **Similarity, same language only.** Across languages no token-level tool means anything;
   say so and skip to 3. `copydetect` needs only pip:

   ```bash
   pip install copydetect
   copydetect -t <repo>/<new code dir> -r "$Q/source" -e <ext> -d 0.2 -a -O "$Q/verify/copydetect.html"
   ```

   Or JPlag, which needs Java 25. Each root holds one directory per codebase:

   ```bash
   java -jar jplag-<ver>-jar-with-dependencies.jar -l <python3|java|javascript|typescript|go|rust|cpp|csharp> \
     --new <root holding the new code> --old <root holding the source> -t 12 \
     -r "$Q/verify/jplag" --csv-export --mode run --overwrite
   ```

   Run the same tool once against an unrelated codebase in the same language, as the baseline a
   reader needs to judge the number. A low number is supporting evidence, not proof:
   functions reproduced from memory are routinely missed by token-level tools.
3. **Memorisation review.** Dispatch `clean-room-reviewer`, mode `verify`, with the new code's
   paths and the source. It reads both and names every place where the new code follows the
   original more closely than the spec explains: the same decomposition, the same unusual
   constants, the same order of special cases, the same bugs.
4. **Act.** A finding becomes a ticket, filed from a clean session with `manage-tickets` file,
   that names the Behaviour items and the file to reimplement independently, and never
   describes the original. A held-out failure becomes a gap.
5. **Log** each result: `: cleanroom-log <slug> verify <holdout pass/total> <similarity %> <findings>`.

## Report

```
CLEAN ROOM <slug>  <clean | port>

  Source     <origin>@<commit>  <licence>
  Target     <name>, <language>, <licence>
  Spec       .spec/<slug>.md  sha256 <hash>
  Behaviour  <n> requirements, <n> failure cases, <n> semantics rows pinned
  Fixtures   <n> released, <n> held out
  Screen     scan <n> shared identifiers, <n> shared runs; review <status> in <n> rounds
  Sign-off   <who> <date> | not required (port)
  Guard      <n> denials logged | not enforced (port)
  Memory     claude-mem disabled in this repo until the clean room is done, then
             claude plugin enable claude-mem@thedotmack -s local | not enabled here | port

  <disclosure, clean mode>

In a NEW session in <repo>:
Next: /to-tickets .spec/<slug>.md
```

The report ends with the one line that applies: release as above; gap
`Next: manage-tickets amend .spec/<slug>.md`; Intake step 1's stop `Next: /clean-room <the same
arguments>`; verify and every other stop `Next: none`.

The disclosure, verbatim, in every clean-mode report and in the sign-off block:

> The implementing models were trained on public code and may have seen the original. The
> barrier separates what they are shown, not what they learned. This record is evidence of
> independent creation, not proof, and not legal advice. The code's licence is decided by
> the person who signed off.

## Formatting rules

- **Paths yes** in the report and the log. **Never a dirty path in the spec** in clean mode.
- **Line numbers never.**
- **No code bodies** anywhere this skill writes. The spec carries signatures and data shapes.
- **Plain ASCII.** No emoji, no em dashes, no curly quotes. Write `->` for an arrow.
