---
name: research
description: "Prior art. Works out what the available techniques for a problem are, then finds the libraries, repositories and implementations that already do it, in this language and in others, and ranks them on maintenance and fit. Two modes: shallow answers in the conversation, deep leaves a cited document. Use when starting on unfamiliar ground, before building something that probably exists, or when choosing between candidates. Use when the user says 'find me a tool', 'is there a library for this' or 'what do people use for'."
---

# Research

Find out how this problem is already solved before solving it again. That runs in two stages, and
most requests need both: work out what the approaches even are, then find who has built them.

The second stage without the first is the common failure. Searching for a library when you cannot
yet name the technique returns whatever the search engine thinks you meant.

This is not a general web researcher. It answers one shape of question. *What are the ways to do
this, which one fits us, and has someone already built it?*

It has two modes, shallow and deep. The caller may name one. If nobody names one, infer it.

## Goals

1. **Learn the field, not just the packages.** When the request lands on unfamiliar ground, the
   first deliverable is the vocabulary and the two or three named approaches people argue between.
   You cannot evaluate a library for a technique you cannot name.
2. **Stop reinvention.** The expensive failure is building for a week something that exists,
   maintained, in a package manager.
3. **Cross the language boundary.** A good implementation in another language is still prior art.
   Reading its design costs a morning. Rediscovering it costs a month.
4. **Judge the candidates honestly.** Popular and maintained are different properties, and the
   second one is what you are betting on.
5. **Leave something the next agent can use.** A finding that dies with the session was a search,
   not research.

## Non-goals

- **Not a general deep researcher.** The output is techniques, tools and implementations. Not
  market questions, not facts about the world.
- **Not `experiment`.** Research reads about candidates and may read their source. It never runs one
  against our problem. The moment you want to know whether it works *here*, that is `experiment`.
- **Not a decision.** It recommends. The caller decides, and for anything expensive the user does.
- **Not a licence filter.** See Licence below.
- **Not committed.** Everything it writes is gitignored.
- **Not a dispatcher of its own work.** A deep run asked from the main thread is handed to one
  background agent, and an agent running it never spawns another. See Dispatch.

## Shallow and deep

Not a gate. Two workflows, and picking the wrong one costs a little time, not correctness.

**Shallow** when the answer is a name and a sanity check. The technique is already known, one
ecosystem, a handful of obvious candidates, a decision that is cheap to revisit. Budget roughly
three to ten tool calls. It answers in the conversation and leaves no document.

**Deep** when the answer has to survive being acted on. Budget roughly ten to thirty tool calls,
more if the sweep genuinely fans out across ecosystems. It leaves a cited document.

**Inferring it.** Read the request, not the wording. Deep if any of these hold.

- **You cannot yet name the technique.** This one alone is enough. Unfamiliar ground means phase 1
  runs in full, and phase 1 is never shallow.
- The result gets built on rather than glanced at.
- More than about three candidates are live, or the field is one you cannot already name.
- The question spans ecosystems.
- The caller is a skill rather than a person typing.
- Being wrong means a rewrite rather than a different import line.

Say which mode you picked and why, in one line, before starting.

**The ratchet.** Shallow upgrades to deep the moment the ground shifts: the candidates multiply,
the obvious answer turns out to be unmaintained, or it becomes clear there is a technique choice
underneath the library choice. Say so and continue, in the same context if that is a subagent. On the main thread a shallow run
that upgrades stops reading there and hands the question to the Dispatch below: no deep reading
lands in the main context, and what shallow already read is not repeated in the handoff. Deep never
downgrades. A deep run that finds
one candidate in four tool calls still writes the document, because the document is what the caller
is waiting for.

## Process

Two phases. Phase 1 works out what the approaches are. Phase 2 works out who has built them. Skip
phase 1 only when the caller named the technique and you have reason to believe them.

### Phase 1: the landscape

The case where you do not know what you are looking for yet. This is the common one and it is what
this skill is for.

1. **Read the write-ups.** Broad web search first, then the articles it keeps pointing at:
   the writers list, HN essays and their threads, the long issue thread where a maintainer
   explains why the obvious approach fails, and arXiv or Hugging Face papers when the field is
   academic. See Where to look for which source answers what. You are not looking for a library
   yet. You are looking for the names of the approaches, the trade-off the field frames the
   problem around, and the failure mode everyone warns about.

2. **Extract the techniques.** Two to four named approaches, each with what it is good at and what
   it costs. If every write-up describes one approach, that is itself the finding: the field has
   settled, and the real question was always which implementation.

3. **Collect the synonyms.** The same technique carries a different name in every ecosystem, and
   this list is the input to every search in phase 2. A phase 2 sweep is only ever as good as this
   step.

4. **Pick the technique, or narrow to two.** Against our use case, out loud, with the reason.
   Searching for implementations of the wrong technique is the most expensive way to waste this
   run. When two survive honestly, carry both into phase 2 and let the state of their
   implementations break the tie.

### Phase 2: the candidates

5. **Sweep the registries.** Structured search before web search, because it returns facts rather
   than opinions and it does not rank by SEO.

   - `gh api -X GET search/repositories -f q='<terms> language:<lang> stars:>N' -f sort=stars`
   - `gh api -X GET search/code -f q='<distinctive symbol or phrase>'` when the thing is a
     technique rather than a package.
   - `https://api.deps.dev/v3alpha/systems/<npm|go|cargo|pypi|maven>/packages/<name>` for versions,
     publish dates and dependents.
   - The language's own registry for downloads and deprecation.
   - context7 for a candidate's current docs and API surface, `hf-models` for ML models, and
     Stack Overflow for the failure modes people hit with it. See Where to look.

   GitHub search is capped at 30 requests per minute. Batch the query terms, do not fire one search
   per synonym.

6. **Order the ecosystems.** The language we are implementing in comes first, always, and gets the
   most attention. Then sweep at least one other. Do not stop at the first ecosystem even when it
   yields a good answer: the point is to see what the state of the art looks like, not to find any
   answer. Say which ecosystems you swept and which you did not.

7. **Evaluate.** The rubric below. Shallow reads the README, the docs index, the public API surface
   and the release history. Deep may clone. See Reading depth.

8. **Report.** Shallow answers in the conversation. Deep writes the document, then reports the
   verdict and the path.

## Where to look

Every source here is free, needs no key and no login, and was reachable on 2026-11-07. Query the
APIs through the helper, never with raw curl: it prints one line per hit (score, date, title,
link), so a response's kilobytes of JSON never land in context.

```bash
R=$(dirname "$(readlink -f <this skill's directory>/SKILL.md)")
python3 "$R/search.py" <source> "<query>" [--limit N]    # --help lists each source's flags
```

| Source | Use it when | How | Trust it for |
|---|---|---|---|
| Web search | Opening phase 1: you need the names of the approaches | WebSearch, standard mode | Leads. Prefer pages other write-ups cite over listicles |
| Writers | You want how practitioners actually work, or what they think of a tool | `search.py writers [category]`, then WebSearch with that list as `allowed_domains`, one category per search | One engineer's experience. Find a second before calling it a consensus |
| HN essays | You want the well-received essays on a topic and the argument against them | `search.py essays "<q>"`, then WebFetch the thread of the best two or three | Points measure attention, not correctness. The thread is the counter-view |
| HN | Launches, Show HN, war stories from people who ran it in production | `search.py hn "<q>"`, `--comments` with `--days` to narrow comment search | Experience reports, not benchmarks |
| Stack Overflow | Phase 2: the failure modes, edge cases and quirks people hit with a candidate | `search.py so "<q>"`; `--site ai`, `datascience`, `stats` or `softwareengineering` for those Stack Exchange sites | Answers age. Check the date against the version you are evaluating |
| dev.to | Hands-on tutorials and practitioner write-ups on a narrow topic | `search.py devto <tag>`. Tag only, no keyword search: for keywords, WebSearch with `allowed_domains: ["dev.to"]` | Uneven quality. How someone used it, not whether it is good |
| arXiv | The technique comes from research, and you want its original description | `search.py arxiv "<q>"` | What the authors claim. A paper is not an implementation |
| Hugging Face | ML work: `hf-papers` for papers the community upvotes, `hf-models` for models implementing a technique | `search.py hf-papers "<q>"`, `search.py hf-models "<q>"` | Downloads are the last 30 days. Upvotes are attention |
| GitHub issues | The thread where a maintainer explains why the obvious approach fails | `gh search issues "<q>" --sort comments --limit 10` | Primary on the project's own behaviour |
| context7 | Phase 2: a candidate's current docs and API surface, without cloning | its resolve-library-id tool, then its docs tool | Popular libraries only. Fall back to the repo's own docs |

**Which first.** Shallow: one web search plus the one structured source that fits (registry and
`gh` for a library, `so` for a known failure, `hf-models` for a model). Deep, phase 1: web search,
writers, essays, and arXiv or `hf-papers` when the field is academic. Deep, phase 2: `gh`,
deps.dev, context7, `so`. Stop on saturation as usual, not when every row is used.

**Unreachable, and staying that way.** Reddit, Medium, X and Discord give no direct access:
Reddit and Medium answer 403 or 429, X reads are paid and its search covers seven days, Discord
is closed.

- Reach them only through web search excerpts, and an HN thread when an essay is on Medium. An
  excerpt is a lead and a secondary source, never a fact about a candidate.
- Never use a scraper, a mirror, a proxy reader or a paid API to get around a block.
- When one thread clearly matters and a person is driving the run, ask them to paste it. A run
  called by a skill or a schedule records it under dead ends instead.

**Blocked means stop.** On a 403 or 429 the helper prints `BLOCKED` and exits 3. Do not retry,
change the user agent, or route around it. List the source under `Not checked`, or under dead ends
in a deep document. Budgets: Stack Exchange allows 300 calls a day without a key, arXiv asks for
one call every three seconds, GitHub search 30 a minute.

**The writers list.** `writers.txt`, next to this file: one domain per line with a category, and
`vendor` for a company's own blog. Read a vendor as an interested party: its write-up of how it
works is useful, its benchmark of its own product is not evidence. The list is committed and this
skill writes only gitignored files, so never edit it. When `essays` prints writer candidates, or a
domain keeps turning up with good write-ups, add a `Writers to add:` line to the report, with the
domain and why. The user decides.

## Reading depth

**Shallow does not clone.** README, docs, the public API listing, the last few releases, the open
issue count. That is enough to answer whether something exists and is alive.

**Deep may clone**, into `.epf3/research/scratch/<slug>/`, shallow depth, to read the source and see how
the thing actually works. Read the entry points, the public surface, and whatever the write-ups
told you was interesting. Building it or running its test suite is allowed when it is cheap and
answers something the source does not.

**Clean up.** Every clone and every scratch file is deleted before the run ends, including on the
path where the run is abandoned (`../setup-skills/cleanup-policy.md`; where that file is not
installed, as in the vibe setup, this paragraph is the whole rule). Generated data of any kind,
such as downloaded files, build output and measurements, is kept under `.epf3/research/scratch/` and
nowhere else in `.epf3/research/`, so one deletion clears it. `.epf3/research/scratch/` is empty when you
are done. What survives is the dossier and the index line, which means anything you learned from
the clone has to be written down rather than left in the working tree.

Never run a candidate against our own problem or wire it into this repo. That is `experiment`.

## The rubric

Fixed fields, on every candidate, in the document and in your head during a shallow run.

| Field | Why |
|---|---|
| Name, language, link | |
| Technique | Which of the phase 1 approaches it implements. Candidates are not comparable across techniques. |
| Licence | Recorded, never a filter. See below. |
| Last release, last commit | The two together. A repo with commits and no releases is a different risk from one with neither. |
| Distinct committers, last year | The bus factor. One name is a signal, not a disqualification. |
| Issue and PR responsiveness | Are recent issues answered, or is the tracker a graveyard? |
| Dependency weight | What adopting it drags in. |
| Public API shape | What using it would look like in our code. One or two lines. |
| Adoption | Downloads, dependents, stars. |
| Fit | Does it solve our problem, a superset, or a neighbouring one? |

**Invent the fields the question needs**, and say why you added them. A rate limiter is judged on
its clock source and its behaviour under contention. A parser is judged on its error messages and
its grammar coverage. The fixed fields tell you whether a project is alive. They do not tell you
whether it is the right one, and the fields that do are specific to the problem every time. Phase 1
is usually where they come from: the trade-off the field argues about is the column that matters.

**Maintenance outranks popularity.** Stars may be recorded and may break a tie. They are never
evidence of health, and a stale high-star project is the most common trap in this work. Stanford's
STORM carries the highest star count in its field and has been quiet for the better part of a year.
Rank on whether it is alive, then on fit, then on how widely it is used.

**Fit outranks quality.** The best-engineered library that solves a neighbouring problem is worse
than a plain one that solves ours.

## Licence

**Record it. Never filter on it.** Do not narrow the search to permissive licences, do not drop a
candidate because it is copyleft, and do not skip the proprietary implementation whose blog post
explains the algorithm. What makes a candidate matter is often the design rather than the code, and
a licence has no bearing on whether an idea is worth reading.

Note what the licence implies for adoption in one line, and move on. Deciding what to do about a
non-permissive candidate belongs to whoever makes the adoption call, not to this skill.

**When the answer is to rebuild it.** Sometimes the best candidate is one we cannot adopt, and
the recommendation is to reimplement it, or to port it to our language. Say which in the
verdict and name the command: `/clean-room <source> --clean` when its licence cannot come with
it, `/clean-room <source>` for a port that keeps it. Then two rules, because this document has
read the source and a clean build must never read it.

- **Mark the document.** Add `Clean room: <candidate>` to its header. `clean-room` intake lists
  every such document in its quarantine manifest, and from then on the quarantine guard denies
  it to every clean-side session and agent.
- **Keep the internals out of the report.** Report the candidate, its licence, the verdict and
  the command. Not how it works: the report lands in the caller's context, and a caller that
  goes on to build is on the clean side. The dossier holds the rest.

## Sources

**Secondary sources own the landscape. Primary sources own the facts.**

A write-up, a blog post or an essay on HN, is the right tool for phase 1 and often the only one. It is how you learn that the
technique has a name, that the field splits three ways, and why the obvious approach fails. For
what the approaches are called and how practitioners frame the trade-off, the write-ups are the
evidence. Read several, prefer the ones other write-ups cite, and notice when they all trace back
to one original.

They are not evidence about a specific candidate. Never state what a library does, how fast it is,
or whether it is maintained on a blog post's word when the repository, the docs or the source is
reachable. Never carry a benchmark number you did not trace to the thing that produced it. Where a
lead cannot be confirmed against a primary source, say so rather than dropping the claim or
laundering it.

Cite every claim in a deep document, and mark each source primary or secondary.

Cite only pages opened during this run, in both modes. A search hit, a snippet, a link on another
page and an address remembered from before are leads: open the page, or do not cite it.

## Termination

Stop on **saturation**: two consecutive searches, along different lines, return nothing you have
not already seen. This is the normal exit and it usually arrives sooner than it feels like it
should. Phase 1 saturates on its own terms, when new articles stop introducing new names.

Stop on the **cap** otherwise. At most eight candidates in the funnel, at most four with a full
dossier. Past that you are writing a survey, not answering a question.

Say which of the two stopped you, in the document.

**Two kinds of empty result, and both are findings.**

The field has no name for this, so there is nothing to search for. Report what you searched, the
nearest neighbouring problem that does have a name, and stop. This is rare and usually means the
problem is really a composition of two named ones. Say which two.

The technique is well known and nobody has packaged it. Common, and often the most useful outcome
this skill produces. The document carries phase 1 in full and no candidates.

```
NO IMPLEMENTATION FOUND
  Technique: <the named approach, and where it is described>
  Searched: <ecosystems, terms, the synonyms tried>
  Closest: <the nearest miss and why it misses>
  Read: <the write-ups that describe the approach even though nobody packaged it>
  Confidence: <what would change this. A name we did not think of, usually.>

Next: none
```

Write that and stop. Do not keep searching for something that is not there, and do not pad the
report with irrelevant candidates to avoid an empty result.

## Output

### Shallow

Answer in the conversation. No document. Working files, if you made any, go in
`.epf3/research/scratch/` and are deleted before you answer.

```
PRIOR ART (shallow)
  Technique: <the approach, one line. "Already named by the caller" if phase 1 was skipped.>
  <one-line verdict.>

  <name>   <lang>  <licence>  <last release>   <one line on what it is and how it fits>
  <name>   <lang>  <licence>  <last release>   <...>

  Recommend: <which, and the one reason.>
  Not checked: <ecosystems or angles skipped, and sources that answered BLOCKED, so the caller
               knows what this is worth.>
  Writers to add: <domain, and why. Only when a candidate turned up; omit the line otherwise.>

Next: none
```

Append one line to `.epf3/research/index.md`: the date, the question, the verdict. That is the whole
durable trace of a shallow run.

### Deep

`.epf3/research/<slug>.md`, gitignored, plus the index line. Sections in this order.

- **Question.** What was asked, restated in one sentence, and the date.
- **Verdict.** The technique and the recommendation, with the one reason, before any evidence.
  Whoever reads this next may read nothing else.
- **The approaches.** Phase 1. The named techniques, what each is good at, what it costs, and which
  one we picked with the reason. This section stands on its own and is the part that stays useful
  after every candidate below it has been rejected or gone stale.
- **Vocabulary.** The synonyms, per ecosystem. Cheap to write and it is what makes the next run on
  this topic fast.
- **Candidates.** The rubric as a table, one row each, ordered by the recommendation.
- **Dossiers.** One per surviving candidate. What it does, how it is built, the API shape, what
  reading it taught us, what it gets wrong. Pin the version or commit evaluated.
- **Sources.** Everything read, each marked primary or secondary.
- **Dead ends and open questions.** Ecosystems not swept, leads not confirmed, sources that
  answered BLOCKED, threads that could not be read, what stopped the search. Never fill a gap
  with a plausible guess. End with a `Writers to add:` line when a candidate turned up.

Then report to the caller: the technique, the verdict, the candidates one line each, and the path.
Not the document. The caller reads it if it needs the detail. Last line `Next: none`: a
`/clean-room` command in the verdict is the caller's to choose, not the next step. Under the
main-thread dispatch (see Dispatch) the summary cap of five lines wins over this shape: the
document holds the candidate lines.

### Suggestions

Some questions ask for ideas rather than a technique: what do comparable projects do that this
one does not? Run them deep. The comparable projects are the candidates, and the document is
written as usual. The report to the caller ends with a suggestion list instead of the candidate
lines, at most eight, best first. Under the main-thread dispatch the five-line summary cap wins
and the full list stays in the document.

```
SUGGESTIONS  <the question, one line>
  1. <short, imperative title>   <S | M>   <one line: what it gives this repo>
  2. <...>
  Document: .epf3/research/<slug>.md

Next: none
```

- **Size** is `S` or `M`. `S` is a `minidiff`: a change to a flow that already exists, contained
  enough that being wrong costs one revert. `M` is one ticket: new behaviour that goes through
  `brainstorm` and comes out as a single ticket an implementer finishes in one fresh context
  window. Bigger than `M`: name its first slice of size `M` or less.
- **Each suggestion is the user's to take up.** An `S` goes to `minidiff`, an `M` to `/brainstorm`.
  Research files nothing.

### The index

`.epf3/research/index.md`, gitignored, one line per run, newest first.

```
2026-09-06  deep     cross-process rate limiting   -> sliding window log; uber-go/ratelimit. .epf3/research/rate-limiting.md
2026-09-06  shallow  markdown AST in Rust          -> comrak, maintained. no document
```

Read it before starting. A question already answered this month does not need answering again, it
needs its document read and its date checked. This is the whole reason the index exists.

## Staleness

Research records what was true on the day it was written, and a stale finding is worse than none
because it gets trusted. Every document carries its date in the header and pins the version or
commit of each candidate it evaluated.

The two halves rot at different speeds. The approaches section ages in years. The candidate table
ages in weeks. On reading an existing document, check the date, then re-check the last release and
the last commit for anything you are about to act on, and leave the rest. Say in your report that
you refreshed it.

## Dispatch

**Model-invocable.** Any skill or agent may reach for this.

**It never dispatches itself from a subagent.** If you are already running as a subagent, do the
work yourself. Do not spawn a background agent to do the research you were asked to do. This is
not a style preference: the upstream version of this skill omits the rule, and a single research
task has been measured spawning three overlapping runs and burning roughly 450k tokens, with the
duplicate finishing half an hour later out of view. A subagent may not spawn, so a deep run never
fans out per ecosystem: one agent reads every ecosystem.

**The caller chooses the dispatch.** The skill runs in whatever context invokes it.

- `brainstorm` dispatches a deep run in the background, non-blocking, and folds the finding into a
  later round.
- Any other main-thread caller, a user asking directly or a skill handing a question over
  (`experiment`, for one), runs shallow inline. When the mode inference rules it deep, or a shallow
  run upgrades, the main thread does not run it: it dispatches one general-purpose agent named
  `sonnet`, in the background, told to follow this skill in deep mode and to return the document's
  path and a summary of at most five lines. That cap overrides the report shapes under Output. The
  main thread makes no search or WebFetch call of its own for that run, passes the path and summary
  on, and reasons on them if asked. A dispatch that returns no document is reported to the caller;
  the main thread never redoes the run inline.

A research dispatch is information gathering, so it names `sonnet` (the rubric in the session
brief's MODELS block). It is never a pipeline role, so no row of the model table (MODEL_TABLE in
`skills/setup-skills/hooks/guard-dispatch.py`) applies to it. Unnamed, it falls to the default
subagent model, or to the session's model when that is unset.

## Formatting rules

- **Links yes**, unlike everywhere else in this repo. The sources are external and a claim without
  its source is unusable here.
- **Paths and versions yes.** Pin what you evaluated.
- **Line numbers never.** They are stale before you finish typing them, and they point into a
  checkout that gets deleted at the end of the run.
- **No code bodies.** Signatures, data shapes and behaviour. A dossier explains how something
  works. It is not a place to park somebody else's implementation.
- **Plain ASCII.** No emoji, no em dashes, no curly quotes, no arrow glyphs. Write `->` for an
  arrow.
