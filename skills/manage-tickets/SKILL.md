---
name: manage-tickets
description: "Keeps GitHub issues true while work happens. Use when dispatching a ticket, when a ticket's commits reach the integration branch, before committing any work that has no ticket (minidiff included), when a bug turns up, when a feedback issue is to be worked, after a merge to the default branch, and when a frozen spec gains an addendum or is superseded. Asks nothing. Every write is a gh command from github.md."
---

# Manage tickets

The issue timeline is the audit trail. This skill keeps it complete: every piece of work has a
ticket before its first commit, every ticket says who is on it and where its commits are, and
nothing closes that did not reach the default branch.

It asks nothing. Each operation is a fixed sequence of `gh` writes. `github.md`, next to this file,
is the only reference for commands, labels, markers, titles, trailers and branch rules. Read it
once per session before the first write.

## Who calls what

| Operation | Called by | When |
| --- | --- | --- |
| claim | the orchestrator (`implement`, `diagnose`) | at dispatch, before a worker starts |
| scope | any caller, for a feedback issue the user asked to have worked | before its claim; the issue becomes the ticket, nothing new is filed |
| done | `ship`, in its after-merge run | once the ticket branch is merged into the integration branch |
| file | `minidiff` always; any other caller only for work the user approved | before the first commit of work that has no ticket |
| bug | any agent; `diagnose` files the ones it diagnoses | a defect in work already merged (`done`) or closed, never in a ticket still in flight |
| diagnosis | `diagnose` | a diagnosis ends without a fix commit to carry it |
| blocked | a worker | it cannot continue |
| divergence | a worker | the ticket or the spec says something the code cannot or must not do |
| sweep | `devops` Release, once `main` is promoted and deployed | after the production health gate passes |
| amend | `to-spec` | after appending an addendum to a frozen spec |
| supersede | `to-tickets` | after publishing a spec that supersedes another |

## Rules

1. **No ticket, no commit.** Work without a ticket gets one first: an open issue that already covers
   the change is `scope`d (a feedback issue) or claimed, and `file` runs only when none does. A
   ticket is the record of one change and carries as many commits as it takes; it is never cut per
   commit. Tickets are few and large: a semantic grouping of several commits. A small bug or
   deviation found on a ticket in flight is a typed commit on that ticket (Discovered work), never
   a ticket with its own reviews and gates.
2. **Workers never claim.** GitHub has no atomic claim, so two agents picking their own tickets can
   take the same one. The orchestrator claims and hands the number over.
3. **Three comments in a ticket's normal life:** claim, done, and blocked if it happens. The
   `Refs:` trailer already puts every commit on the timeline once it reaches GitHub. No progress comments. A
   `diagnosis` comment is added only when a diagnosis ends without a fix commit to carry it.
4. **Tick an acceptance criterion only with evidence:** the command run and what it showed, in the
   done comment. Code existing is not evidence. An unverified criterion stays unticked and says why.
5. **Never close by hand what a commit can close.** Hand closes are for sweep repairs, retro
   tickets, bounced minidiffs and superseded work, and each one gets a comment first.
6. **Never move backwards.** No reopening, no removing `done`, no deleting. A bug in closed work is
   a new ticket.
7. **Never reword what was agreed.** Titles, `What to build` and acceptance criteria text stay as
   written. Ticking a checkbox is the only body edit, except `amend` appending to an epic and `scope`
   adding a feedback issue's ticket marker and sections.
8. **Touch only issues carrying an `epf3:` marker.** Other issues are linked to from new ones,
   never written to.
9. **Every body and comment opens with its marker and the agent line**, per `github.md`.
10. **Bulk work looks for a batch or parallel way first.** Before a long loop over many issues, look
    for one: writes go in a batch request (many aliased GraphQL mutations in one call, each counted
    against the rate limit), reads may run in parallel. Writes never run in parallel
    (`github.md`, Writes).

## Operations

Each operation is one command block, run as one Bash call (`github.md`, One call per operation).
Every block opens with the same prelude lines, so it runs on its own. `-E` makes the `ERR` trap
reach into `mk` and `cm`; `cm <n> [<kind>]` posts the comment on stdin and, given a kind, skips
it when the issue already carries one, which is how a re-run avoids a second comment. Placeholders
in angle brackets are filled before the call; a comment body is the heredoc beside its `cm` line.

### claim `<n>`

Refuses when the ticket is closed, `done` or already `in-progress`. An open blocker does not refuse
it: a blocker gates the merge, never the build (`github.md`, Ticket states). A claim that stops
after its label leaves `in-progress` and no comment: the `FAILED` line says so, and the
orchestrator posts the comment with the `cm` line alone.

```bash
set -Eeuo pipefail; W=; trap 'echo "claim #<n> FAILED. written before the failure:${W:- nothing}"' ERR
note() { W="$W $*;"; }; mk() { f=$(mktemp); cat >"$f"; }
cm() { c=$(gh issue view "${1}" --json comments --jq '.comments[].body' </dev/null)
  if [ -n "${2:-}" ] && grep -qF "epf3:comment kind=${2}" <<<"$c"; then return; fi
  gh issue comment "${1}" --body-file - >/dev/null; note "comment #${1}"; }
ok=$(gh issue view <n> --json state,labels --jq '.state=="OPEN" and ([.labels[].name] | map(select(. == "done" or . == "in-progress")) | length == 0)')
[ "$ok" = true ] || { echo "claim #<n> refused: closed, done or already in-progress"; exit 1; }
gh issue edit <n> --add-label in-progress >/dev/null; note label in-progress
cm <n> claim <<'EOF'
<!-- epf3:comment kind=claim -->
> *AI agent: <role> | <KEY> | <branch>*

Claimed. Branch `<branch>`.
EOF
gh issue view <n> --json labels,comments --jq '"claim #<n> ok: labels " + ([.labels[].name] | join(",")) + ", claim comments " + ([.comments[] | select(.body | contains("kind=claim"))] | length | tostring)'
```

### scope `<n>`

An open feedback issue (`epf3:feedback`, written by `../skill-feedback/SKILL.md`) the user asked to
have worked becomes a ticket without a new issue. The issue is the one record of the change:
`Closes: #<n>` on the finishing commit closes it, and no comment on any other issue links to it.
Claim it afterwards like any ticket.

Two edits to the body, in one write, and the original stays word for word between them. The
`epf3:ticket origin=<kind>` marker line goes above it, `<kind>` being `bug` when the feedback's own
`kind=` is `bug` and `discovered` otherwise. `What to build`, `Acceptance criteria` and `Demo` go
below it, written from the concern and the user's ruling in the session, the ruling quoted with its
date. A closed issue, or one with no `epf3:feedback` marker, is refused. A re-run writes only what
is missing, so a scoped issue is left untouched. The markers are read from the first two lines and
the headings as whole lines, never from anywhere in the text, because a feedback body may quote them.

```bash
set -Eeuo pipefail; W=; trap 'echo "scope #<n> FAILED. written before the failure:${W:- nothing}"' ERR
note() { W="$W $*;"; }; mk() { f=$(mktemp); cat >"$f"; }
b=$(mktemp); gh issue view <n> --json state,body --jq 'select(.state == "OPEN") | .body' >"$b"
head -2 "$b" | grep -qF 'epf3:feedback piece=' || { echo "scope #<n> refused: closed, or no epf3:feedback marker"; exit 1; }
mk <<'EOF'

## What to build
...
## Acceptance criteria
- [ ] Given ..., then ...
## Demo
...
EOF
{ head -1 "$b" | grep -qF 'epf3:ticket' || echo '<!-- epf3:ticket origin=<kind> -->'
  cat "$b"
  { grep -qx '## What to build' "$b" && grep -qx '## Acceptance criteria' "$b"; } || cat "$f"; } >"$b.new"
cmp -s "$b" "$b.new" || { gh issue edit <n> --body-file "$b.new" >/dev/null; note "body scoped"; }
gh issue view <n> --json body --jq '"scope #<n> ok: " + (.body | split("\n")[0]) + ", sections " + ([.body | split("\n")[] | select(. == "## What to build" or . == "## Acceptance criteria")] | length | tostring)'
```

### done `<n>`

The criteria are ticked only with evidence, and the done comment carries it.

```bash
set -Eeuo pipefail; W=; trap 'echo "done #<n> FAILED. written before the failure:${W:- nothing}"' ERR
note() { W="$W $*;"; }; mk() { f=$(mktemp); cat >"$f"; }
cm() { c=$(gh issue view "${1}" --json comments --jq '.comments[].body' </dev/null)
  if [ -n "${2:-}" ] && grep -qF "epf3:comment kind=${2}" <<<"$c"; then return; fi
  gh issue comment "${1}" --body-file - >/dev/null; note "comment #${1}"; }
git fetch -q origin
git merge-base --is-ancestor <sha> origin/<integration> \
  || { echo "done #<n> refused: <sha> is not on origin/<integration>"; exit 1; }
[ -n "$(git log origin/<integration> -1 --format=%h --grep='^Closes: #<n>$')" ] \
  || { echo "done #<n> refused: no Closes: #<n> commit on origin/<integration>; make the closing commit on the ticket branch before going on"; exit 1; }
b=$(mktemp); gh issue view <n> --json body --jq .body >"$b"
for t in "<opening words of a verified criterion>"; do          # one entry per criterion with evidence
  awk -v t="$t" 'index($(0),t) && /^- \[ \]/ {sub(/\[ \]/,"[x]")} 1' "$b" >"$b.new"; mv "$b.new" "$b"
done
gh issue edit <n> --body-file "$b" --remove-label in-progress --add-label done >/dev/null; note "criteria ticked, label done"
cm <n> done <<'EOF'
<!-- epf3:comment kind=done -->
> *AI agent: <skill> <role> | <KEY> | <branch>*

On `<integration>` in <k> commits: <short shas>.

- [x] <criterion> Evidence: <command run>, <what it showed>.
- [ ] <criterion> Not verified: <why>. See Demo.
EOF
gh issue view <n> --json labels,body --jq '"done #<n> ok: labels " + ([.labels[].name] | join(",")) + ", ticked " + ([.body | scan("- \\[x\\]")] | length | tostring)'
```

A re-run repeats the tick and label edit, which are idempotent, and skips the done comment when
one exists.

### Discovered work

No skill or agent files a ticket for something it found on its own. A ticket is in flight from
its claim until its branch merges into the integration branch. First
think hard about overlap: is it part of the ticket in hand, an open issue of any kind (a feedback
issue included), a spec item, or a file this change already touches? Then:

0. **Inside a ticket in flight** (a bug, a deviation from the spec, a missed case or a wrong test in
   behaviour that ticket's covered spec items state, whatever its size): a typed commit on that
   ticket (`fix:`, `test:`, `refactor:`, `docs:`) under its `Refs:` trailer, named in the report
   under `Folded in`. No ticket, and no review or gate of its own: the ticket's own run and review
   carry the commit. A role that does not edit (a reviewer, a triager) routes it as a finding to
   that ticket's fix path. A fix that needs a decision the spec does not make is a `divergence` on
   the ticket, not a ticket.
1. **Tiny and fits this commit** (about 10 changed lines or fewer, in a file this change touches
   or right beside it, no behaviour that would need its own acceptance criterion): fix it in this
   commit, under this ticket's trailer, and name it in the report under `Folded in`. No ticket.
2. **Already covered** by an open issue or spec item: name that number in the report. No ticket.
3. **Anything else**, which is work outside every in-flight ticket's covered spec items: one line
   in the report under `Noticed`, saying why it matters. Mark it
   `propose ticket` only when you judge it actually important; most notices are not, and a small
   fix never is: no ticket is proposed for one. A subagent
   stops there. The main thread puts every proposal to the user in one batched question, and
   `file` runs only for what the user approves.

Exceptions, because the ticket is the job itself: `to-tickets` cutting tickets from a spec or
epic, `bug` for a defect in done work, the variant tickets of a `diagnose` plan the user approved
at the gate, and a minidiff's own ticket all file as before. In a pauseless `/one-shot` run (its
ledger reads `running`) there is no user to ask, so the main thread files its own `propose ticket`
items; fold-in and overlap still apply, and plain `Noticed` items stay in the report.

Every filing but `to-tickets`' opens with the check under `file`: an open issue that already covers
the change is scoped or claimed instead of a new ticket being cut. A filing made anyway names the
issues it checked and why none covered the change.

### file

Before the first commit of untracked work the user approved (or a minidiff or bug ticket the user
asked for). Never for something an agent found on its own: see Discovered work above.

**Check first.** List the open issues (`gh issue list --state open --limit 1000 --json
number,title,labels`) and read the bodies of the ones that look close. An open issue that already
covers the change is the ticket: a feedback issue is `scope`d, any other epf3 ticket is claimed by
whoever does the work now, and nothing is filed. Filing anyway, the report line names the issues
checked and why none covered the change.

- **During a spec's work** (you hold claimed ticket #c): a sub-issue of #c's epic, labelled
  `discovered`, key the next unused number for that spec, body opening `Discovered during #c.` If
  it must land before #c can finish, add the blocking link.
- **Outside any spec** (`minidiff`, a hotfix, a direct request): a standalone ticket with no parent,
  marker `origin=minidiff` or `origin=discovered`.
- Body: `What to build` (two sentences), `Acceptance criteria`, `Demo`.
- If the filer does the work now, add `in-progress` at creation. Work filed for later stays ready.
- The commit that finishes it carries `Closes: #<new>`. It closes when that commit reaches the
  default branch, like every other ticket.
- **A minidiff that bounces to `brainstorm`:** comment `kind=closed` saying so, then close with
  `--reason "not planned"`.

```bash
set -Eeuo pipefail; W=; trap 'echo "file FAILED. written before the failure:${W:- nothing}"' ERR
note() { W="$W $*;"; }; mk() { f=$(mktemp); cat >"$f"; }
repo=$(gh repo view --json nameWithOwner --jq .nameWithOwner)
mk <<'EOF'
<!-- epf3:ticket origin=discovered -->
> *AI agent: <skill> <role> | #<c> | <branch>*

Discovered during #<c>.

## What to build
...
## Acceptance criteria
- [ ] Given ..., then ...
## Demo
...
EOF
url=$(gh issue create --title "<title>" --label discovered --body-file "$f")   # in a spec add --parent <epic>; filer working it now adds in-progress to --label
case "$url" in https://github.com/$repo/issues/*) ;; *) echo "file stopped: wrong repo $url"; exit 1;; esac
new=${url##*/}; note "created #$new"
gh issue edit <c> --add-blocked-by "$new" >/dev/null; note "#<c> blocked by #$new"   # only when #<c> cannot finish without it
gh issue view "$new" --json state,labels --jq '"file ok: #'"$new"' " + .state + " labels " + ([.labels[].name] | join(","))'
```

### bug

A defect in done or closed work. A new ticket, label `bug`, marker `origin=bug`, body opening
`Follow-up to #<orig>.` That line puts a link on the original's timeline without writing to it.
Under an open epic it is a sub-issue of that epic; otherwise standalone. Never reopen the original.

A defect in the ticket you are working on, or in any ticket still in flight (claimed, its branch
not yet merged), is not a bug ticket. It is part of that work: a typed commit on that ticket's
branch, per Discovered work, item 0.

`diagnose` files a bug after its diagnosis, so `<orig>` is the ticket whose work introduced the
bug. When there is none (the code predates the tracker), the `Follow-up to` line is left out. The
fix commit carries `Refs: #<orig>` and `Closes: #<bug>`.

```bash
set -Eeuo pipefail; W=; trap 'echo "bug FAILED. written before the failure:${W:- nothing}"' ERR
note() { W="$W $*;"; }; mk() { f=$(mktemp); cat >"$f"; }
repo=$(gh repo view --json nameWithOwner --jq .nameWithOwner)
mk <<'EOF'
<!-- epf3:ticket origin=bug -->
> *AI agent: <skill> <role> | #<orig> | <branch>*

Follow-up to #<orig>.

## What to build
...
## Acceptance criteria
- [ ] Given ..., then ...
## Demo
...
EOF
url=$(gh issue create --title "<title>" --label bug --body-file "$f")   # under an open epic add --parent <epic>
case "$url" in https://github.com/$repo/issues/*) ;; *) echo "bug stopped: wrong repo $url"; exit 1;; esac
new=${url##*/}; note "created #$new"
gh issue view "$new" --json state,labels --jq '"bug ok: #'"$new"' " + .state + " labels " + ([.labels[].name] | join(","))'
```

### diagnosis `<n>`

Comment `kind=diagnosis`, from `diagnose`, only when the diagnosis ends without a fix commit:
diagnosis only, design, or a spec that does not decide. The body is the diagnosis block with
symbols and module names in place of paths, the outcome, and the next step. Labels stay as they
are.

```bash
set -Eeuo pipefail; W=; trap 'echo "diagnosis #<n> FAILED. written before the failure:${W:- nothing}"' ERR
note() { W="$W $*;"; }; mk() { f=$(mktemp); cat >"$f"; }
cm() { c=$(gh issue view "${1}" --json comments --jq '.comments[].body' </dev/null)
  if [ -n "${2:-}" ] && grep -qF "epf3:comment kind=${2}" <<<"$c"; then return; fi
  gh issue comment "${1}" --body-file - >/dev/null; note "comment #${1}"; }
cm <n> diagnosis <<'EOF'
<!-- epf3:comment kind=diagnosis -->
> *AI agent: diagnose | #<n> | <branch>*

<diagnosis block, outcome, next step>
EOF
gh issue view <n> --json comments --jq '"diagnosis #<n> ok: " + ([.comments[] | select(.body | contains("kind=diagnosis"))] | length | tostring) + " diagnosis comment(s)"'
```

### blocked `<n>`

Comment `kind=blocked`: what stops the work and what would unblock it. When another issue is the
cause, add the blocking link. Leave `in-progress` on; the orchestrator decides what happens next.

```bash
set -Eeuo pipefail; W=; trap 'echo "blocked #<n> FAILED. written before the failure:${W:- nothing}"' ERR
note() { W="$W $*;"; }; mk() { f=$(mktemp); cat >"$f"; }
cm() { c=$(gh issue view "${1}" --json comments --jq '.comments[].body' </dev/null)
  if [ -n "${2:-}" ] && grep -qF "epf3:comment kind=${2}" <<<"$c"; then return; fi
  gh issue comment "${1}" --body-file - >/dev/null; note "comment #${1}"; }
cm <n> <<'EOF'
<!-- epf3:comment kind=blocked -->
> *AI agent: <role> | <KEY> | <branch>*

<what stops the work; what would unblock it>
EOF
gh issue edit <n> --add-blocked-by <m> >/dev/null; note "blocked by #<m>"   # only when issue <m> is the cause
gh issue view <n> --json labels,blockedBy --jq '"blocked #<n> ok: labels " + ([.labels[].name] | join(",")) + ", blockers " + ([.blockedBy.nodes[].number] | map(tostring) | join(","))'
```

### divergence `<n>`

Comment `kind=divergence`: the criterion or spec item, what is actually true, and the evidence. Then
treat the ticket as blocked. Never reword the ticket and never edit the spec. A person resolves it
with an addendum or a superseding spec.

```bash
set -Eeuo pipefail; W=; trap 'echo "divergence #<n> FAILED. written before the failure:${W:- nothing}"' ERR
note() { W="$W $*;"; }; mk() { f=$(mktemp); cat >"$f"; }
cm() { c=$(gh issue view "${1}" --json comments --jq '.comments[].body' </dev/null)
  if [ -n "${2:-}" ] && grep -qF "epf3:comment kind=${2}" <<<"$c"; then return; fi
  gh issue comment "${1}" --body-file - >/dev/null; note "comment #${1}"; }
cm <n> <<'EOF'
<!-- epf3:comment kind=divergence -->
> *AI agent: <role> | <KEY> | <branch>*

<the criterion or spec item; what is actually true; the evidence>
EOF
gh issue view <n> --json labels,comments --jq '"divergence #<n> ok: labels " + ([.labels[].name] | join(",")) + ", " + ([.comments[] | select(.body | contains("kind=divergence"))] | length | tostring) + " divergence comment(s)"'
```

### sweep

After a merge to the default branch. Three checks, each with its repair, one block. A re-run skips
what an earlier one finished: a closed ticket drops out of check 1, a SHA already in a `retro`
ticket drops out of check 2 (a `retro` ticket left open by a failed close is closed first), a
closed epic out of check 3, and a `closed` comment already on an issue is not posted twice.

1. **Missed closes.** Every open ticket labelled `done` whose `Closes: #<n>` commit is on
   `origin/<default>` should have been closed by GitHub. Comment `kind=closed` naming the SHA, then
   close with `--reason completed`.
2. **Unreferenced commits.** Non-merge commits on the default branch since the repo's first
   `epf3:` issue was created, carrying neither trailer. Drop any SHA already listed in a `retro`
   ticket. For the rest, one `retro` ticket listing the full SHAs and subjects, closed at once with
   `--reason completed`. GitHub cannot attach an old commit to a new issue, so the SHAs in the body
   are the link.
3. **Finished epics.** An `Epic` whose `subIssuesSummary` shows every ticket closed: comment, then
   close with `--reason completed`.

The two comment heredocs are unquoted so `$n`, `$e`, `$sha` and `$D` expand; their text carries no
backtick or other `$`.

```bash
set -Eeuo pipefail; W=; trap 'echo "sweep FAILED. written before the failure:${W:- nothing}"' ERR
note() { W="$W $*;"; }; mk() { f=$(mktemp); cat >"$f"; }
cm() { c=$(gh issue view "${1}" --json comments --jq '.comments[].body' </dev/null)
  if [ -n "${2:-}" ] && grep -qF "epf3:comment kind=${2}" <<<"$c"; then return; fi
  gh issue comment "${1}" --body-file - >/dev/null; note "comment #${1}"; }
D=<default>; git fetch -q origin
repo=$(gh repo view --json nameWithOwner --jq .nameWithOwner)
for n in $(gh issue list --state open --label done --limit 1000 --json number --jq '.[].number'); do
  sha=$(git log origin/$D --format=%h -1 --grep="^Closes: #$n\$")
  [ -n "$sha" ] || continue
  cm "$n" closed <<EOF
<!-- epf3:comment kind=closed -->
> *AI agent: manage-tickets | #$n | $D*

Closing: the closing commit $sha is on $D.
EOF
  gh issue close "$n" --reason completed >/dev/null; note "closed #$n"
done
for r in $(gh issue list --state open --label retro --limit 1000 --json number --jq '.[].number'); do
  gh issue close "$r" --reason completed >/dev/null; note "closed retro #$r"
done
first=$(gh issue list --state all --limit 1000 --json createdAt,body --jq '[.[] | select(.body | startswith("<!-- epf3:")) | .createdAt] | min')
known=$(gh issue list --state all --label retro --limit 1000 --json body --jq '.[].body')
r=$(mktemp)
git log origin/$D --since="$first" --no-merges --format='%H%x09%s%x09%(trailers:key=Refs,key=Closes,valueonly,separator=%x2C)' \
  | awk -F'\t' '$(3) == ""' | while IFS=$'\t' read -r h s _; do grep -qF "$h" <<<"$known" || echo "- $h $s"; done >"$r"
if [ -s "$r" ]; then
  mk < <(printf '<!-- epf3:ticket origin=retro -->\n> *AI agent: manage-tickets | sweep | %s*\n\nCommits on `%s` with no `Refs:` or `Closes:` trailer:\n\n' "$D" "$D"; cat "$r")
  url=$(gh issue create --title "Retro: unreferenced commits on $D" --label retro --body-file "$f")
  case "$url" in https://github.com/$repo/issues/*) ;; *) echo "sweep stopped: wrong repo $url"; exit 1;; esac
  note "retro #${url##*/} created"
  gh issue close "${url##*/}" --reason completed >/dev/null; note "closed retro #${url##*/}"
fi
for e in $(gh issue list --state open --label Epic --limit 1000 --json number,subIssuesSummary --jq '.[] | select(.subIssuesSummary.total > 0 and .subIssuesSummary.total == .subIssuesSummary.completed) | .number'); do
  cm "$e" closed <<EOF
<!-- epf3:comment kind=closed -->
> *AI agent: manage-tickets | #$e | $D*

Every ticket is closed.
EOF
  gh issue close "$e" --reason completed >/dev/null; note "closed epic #$e"
done
echo "sweep ok:${W:- nothing to repair}"
```

### amend `<spec>`

The spec has a new `## Addendum <n>`. Read only the addendum. Cut tickets for its items with the
slicing rules, sweep and templates in `../to-tickets/SKILL.md`, keys continuing from the epic's
highest, each a sub-issue of the existing epic. The items are cut into as few tickets as those rules
allow, by default one; an addendum is not a ticket per item. Wire blocking links, including onto existing
tickets. Then one edit to the epic body: append the new tickets under `Tickets`, headed
`Addendum <n> (<YYYY-MM-DD>)`.

One call, shaped like the `to-tickets` Publish block without the epic: each new ticket created with
`--parent <epic>` and its number kept, the blocking links added, then the epic body edited, all in
the same call. The block shows one ticket; repeat its lookup, create and link lines per ticket. A
re-run finds each ticket by its key marker before creating it, adds only the links that are
missing, and edits the epic body only while it lacks the `Addendum <n> (` heading.

```bash
set -Eeuo pipefail; W=; trap 'echo "amend FAILED. written before the failure:${W:- nothing}"' ERR
note() { W="$W $*;"; }; mk() { f=$(mktemp); cat >"$f"; }
repo=$(gh repo view --json nameWithOwner --jq .nameWithOwner)
lookup() { gh issue list --state all --limit 1000 --json number,body \
  --jq "first(.[] | select(.body | contains(\"${1}\")) | .number) // empty"; }
link() { gh issue view "${1}" --json blockedBy --jq "any(.blockedBy.nodes[]; .number == ${2})" | grep -qx true \
  || { gh issue edit "${1}" --add-blocked-by "${2}" >/dev/null; note "link #${1} blocked by #${2}"; }; }
epic=<epic>; e=$(mktemp); gh issue view $epic --json body --jq .body >"$e"
t1=$(lookup "epf3:ticket spec=<slug> key=<KEY> ")
if [ -z "$t1" ]; then
  mk <<'EOF'
<!-- epf3:ticket spec=<slug> key=<KEY> -->
> *AI agent: to-tickets | spec <slug>*

<ticket body per the to-tickets template>
EOF
  url=$(gh issue create --title "<KEY> · <title>" --label <labels> --parent $epic --body-file "$f")
  case "$url" in https://github.com/$repo/issues/*) ;; *) echo "amend stopped: wrong repo $url"; exit 1;; esac
  t1=${url##*/}; note "created #$t1"
fi
link $t1 <blocker>                                              # per blocking link
if ! grep -q 'Addendum <n> (' "$e"; then
  printf '\nAddendum <n> (<YYYY-MM-DD>)\n- <KEY> · <title> #%s. Split: <window | gate KEY>\n' "$t1" >>"$e"   # one line per ticket
  gh issue edit $epic --body-file "$e" >/dev/null; note "epic body"
fi
gh issue view $epic --json subIssuesSummary --jq '"amend ok: epic #'"$epic"' has " + (.subIssuesSummary.total | tostring) + " tickets"'
```

### supersede `<old> <new>`

The new spec's epic is published. For each ticket under the old epic:

- **Open with no state label:** comment `kind=superseded` pointing at the new epic, then close with
  `--reason "not planned"`.
- **`in-progress`:** comment only. The orchestrator stops or finishes it, and it closes normally.
- **`done` or closed:** untouched. That work exists.

Then the old epic: comment, then close with `--reason "not planned"`. A re-run skips the comment
on any issue that already has one, and closed tickets drop out of the list.

The `sup` heredoc is unquoted so `${1}` and `$new` expand; its text carries no backtick or other `$`.

```bash
set -Eeuo pipefail; W=; trap 'echo "supersede FAILED. written before the failure:${W:- nothing}"' ERR
note() { W="$W $*;"; }; mk() { f=$(mktemp); cat >"$f"; }
cm() { c=$(gh issue view "${1}" --json comments --jq '.comments[].body' </dev/null)
  if [ -n "${2:-}" ] && grep -qF "epf3:comment kind=${2}" <<<"$c"; then return; fi
  gh issue comment "${1}" --body-file - >/dev/null; note "comment #${1}"; }
old=<old>; new=<new>
sup() { cm "${1}" superseded <<EOF
<!-- epf3:comment kind=superseded -->
> *AI agent: manage-tickets | #${1} | supersede*

Superseded by #$new.
EOF
}
while read -r n labels; do
  case ",$labels," in
    *,done,*) ;;
    *,in-progress,*) sup "$n" ;;
    *) sup "$n"; gh issue close "$n" --reason "not planned" >/dev/null; note "closed #$n" ;;
  esac
done < <(gh issue list --state open --limit 1000 --json number,labels,parent \
  --jq ".[] | select(.parent.number == $old) | \"\(.number) \([.labels[].name] | join(\",\"))\"")
sup $old; gh issue close $old --reason "not planned" >/dev/null; note "closed epic #$old"
echo "supersede ok:$W"
```

## Report

One line per write, `#<n> <operation>: <what changed>`. On failure, list what was written before it
stopped. Running the same operation again resumes it.
