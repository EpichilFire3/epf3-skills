---
name: manage-tickets
description: "Keeps GitHub issues true while work happens. Use when dispatching a ticket, when a ticket's commits reach the integration branch, before committing any work that has no ticket (minidiff included), when a bug turns up, after a merge to the default branch, and when a frozen spec gains an addendum or is superseded. Asks nothing. Every write is a gh command from github.md."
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
| done | `ship`, in its after-merge run | once the ticket branch is merged into the integration branch |
| file | any agent; `minidiff` always | before the first commit of work that has no ticket |
| bug | any agent; `diagnose` files the ones it diagnoses | a defect in work already done or closed |
| diagnosis | `diagnose` | a diagnosis ends without a fix commit to carry it |
| blocked | a worker | it cannot continue |
| divergence | a worker | the ticket or the spec says something the code cannot or must not do |
| sweep | `devops` Release, once `main` is promoted and deployed | after the production health gate passes |
| amend | `to-spec` | after appending an addendum to a frozen spec |
| supersede | `to-tickets` | after publishing a spec that supersedes another |

## Rules

1. **No ticket, no commit.** Work without a ticket gets one from `file` first.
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
   written. Ticking a checkbox is the only body edit, except `amend` appending to an epic.
8. **Touch only issues carrying an `epf3:` marker.** Other issues are linked to from new ones,
   never written to.
9. **Every body and comment opens with its marker and the agent line**, per `github.md`.

## Operations

Each operation is one command block, run as one Bash call (`github.md`, One call per operation).
Every block opens with the same prelude lines, so it runs on its own. Placeholders in angle
brackets are filled before the call; a comment body is the heredoc beside its `cm` line.

### claim `<n>`

Refuses when the ticket is closed, `done`, has a blocker that is open and not `done`, or already
has a claim comment. `in-progress` with no claim comment is a half-finished claim: the block
finishes it.

```bash
set -eu; W=; trap 'echo "claim #<n> FAILED. written before the failure:${W:- nothing}"' ERR
note() { W="$W $*;"; }; cm() { f=$(mktemp); cat >"$f"; gh issue comment "$1" --body-file "$f" >/dev/null; rm "$f"; }
s=$(gh issue view <n> --json state,labels,blockedBy,comments)
echo "$s" | jq -e '.state=="OPEN" and ([.labels[].name] | index("done") | not)' >/dev/null \
  || { echo "claim #<n> refused: closed or done"; exit 1; }
has=$(echo "$s" | jq '[.comments[].body | select(contains("epf3:comment kind=claim"))] | length')
[ "$has" = 0 ] || { echo "claim #<n> refused: already claimed"; exit 1; }
for b in $(echo "$s" | jq -r '.blockedBy.nodes[] | select(.state=="OPEN") | .number'); do
  gh issue view "$b" --json labels --jq '[.labels[].name] | index("done")' | grep -qv null \
    || { echo "claim #<n> refused: blocked by open #$b"; exit 1; }
done
gh issue edit <n> --add-label in-progress >/dev/null; note label in-progress
cm <n> <<'EOF'
<!-- epf3:comment kind=claim -->
> *AI agent: <role> | <KEY> | <branch>*

Claimed. Branch `<branch>`.
EOF
note claim comment
gh issue view <n> --json labels,comments --jq '"claim #<n> ok: labels " + ([.labels[].name] | join(",")) + ", claim comments " + ([.comments[] | select(.body | contains("kind=claim"))] | length | tostring)'
```

### done `<n>`

The criteria are ticked only with evidence, and the done comment carries it.

```bash
set -eu; W=; trap 'echo "done #<n> FAILED. written before the failure:${W:- nothing}"' ERR
note() { W="$W $*;"; }; cm() { f=$(mktemp); cat >"$f"; gh issue comment "$1" --body-file "$f" >/dev/null; rm "$f"; }
git fetch -q origin
git merge-base --is-ancestor <sha> origin/<integration>
git log origin/<integration> --format=%B | grep -q '^Closes: #<n>$' \
  || { echo "done #<n> refused: no Closes: #<n> commit on the integration branch"; exit 1; }
b=$(mktemp); gh issue view <n> --json body --jq .body >"$b"
for t in "<opening words of a verified criterion>"; do          # one entry per criterion with evidence
  awk -v t="$t" 'index($0,t) && /^- \[ \]/ {sub(/\[ \]/,"[x]")} 1' "$b" >"$b.new"; mv "$b.new" "$b"
done
gh issue edit <n> --body-file "$b" --remove-label in-progress --add-label done >/dev/null; note "criteria ticked, label done"
cm <n> <<'EOF'
<!-- epf3:comment kind=done -->
> *AI agent: implement worker | CR-03 | feat/412-report-preview*

On `development` in 3 commits: a1b2c3d, e4f5a6b, 0c9d8e7.

- [x] Given ..., then ... Evidence: `npm test -- report-preview`, 6 passed.
- [ ] Given ..., then ... Not verified: needs a real upload. See Demo.
EOF
note done comment
gh issue view <n> --json labels,body --jq '"done #<n> ok: labels " + ([.labels[].name] | join(",")) + ", ticked " + ([.body | scan("- \\[x\\]")] | length | tostring)'
```

A re-run repeats the tick and label edit, which are idempotent. It adds a second done comment only
if the first run got past that step, which the `FAILED` line shows.

### file

Before the first commit of untracked work.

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
set -eu; W=; trap 'echo "file FAILED. written before the failure:${W:- nothing}"' ERR
note() { W="$W $*;"; }
repo=$(gh repo view --json nameWithOwner --jq .nameWithOwner)
f=$(mktemp); cat >"$f" <<'EOF'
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

A defect in the ticket you are working on is not a bug ticket. It is part of that work.

`diagnose` files a bug after its diagnosis, so `<orig>` is the ticket whose work introduced the
bug. When there is none (the code predates the tracker), the `Follow-up to` line is left out. The
fix commit carries `Refs: #<orig>` and `Closes: #<bug>`.

```bash
set -eu; W=; trap 'echo "bug FAILED. written before the failure:${W:- nothing}"' ERR
note() { W="$W $*;"; }
repo=$(gh repo view --json nameWithOwner --jq .nameWithOwner)
f=$(mktemp); cat >"$f" <<'EOF'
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
set -eu; W=; trap 'echo "diagnosis #<n> FAILED. written before the failure:${W:- nothing}"' ERR
note() { W="$W $*;"; }; cm() { f=$(mktemp); cat >"$f"; gh issue comment "$1" --body-file "$f" >/dev/null; rm "$f"; }
cm <n> <<'EOF'
<!-- epf3:comment kind=diagnosis -->
> *AI agent: diagnose | #<n> | <branch>*

<diagnosis block, outcome, next step>
EOF
note diagnosis comment
gh issue view <n> --json comments --jq '"diagnosis #<n> ok: " + ([.comments[] | select(.body | contains("kind=diagnosis"))] | length | tostring) + " diagnosis comment(s)"'
```

### blocked `<n>`

Comment `kind=blocked`: what stops the work and what would unblock it. When another issue is the
cause, add the blocking link. Leave `in-progress` on; the orchestrator decides what happens next.

```bash
set -eu; W=; trap 'echo "blocked #<n> FAILED. written before the failure:${W:- nothing}"' ERR
note() { W="$W $*;"; }; cm() { f=$(mktemp); cat >"$f"; gh issue comment "$1" --body-file "$f" >/dev/null; rm "$f"; }
cm <n> <<'EOF'
<!-- epf3:comment kind=blocked -->
> *AI agent: <role> | <KEY> | <branch>*

<what stops the work; what would unblock it>
EOF
note blocked comment
gh issue edit <n> --add-blocked-by <m> >/dev/null; note "blocked by #<m>"   # only when issue <m> is the cause
gh issue view <n> --json labels,blockedBy --jq '"blocked #<n> ok: labels " + ([.labels[].name] | join(",")) + ", blockers " + ([.blockedBy.nodes[].number] | map(tostring) | join(","))'
```

### divergence `<n>`

Comment `kind=divergence`: the criterion or spec item, what is actually true, and the evidence. Then
treat the ticket as blocked. Never reword the ticket and never edit the spec. A person resolves it
with an addendum or a superseding spec.

```bash
set -eu; W=; trap 'echo "divergence #<n> FAILED. written before the failure:${W:- nothing}"' ERR
note() { W="$W $*;"; }; cm() { f=$(mktemp); cat >"$f"; gh issue comment "$1" --body-file "$f" >/dev/null; rm "$f"; }
cm <n> <<'EOF'
<!-- epf3:comment kind=divergence -->
> *AI agent: <role> | <KEY> | <branch>*

<the criterion or spec item; what is actually true; the evidence>
EOF
note divergence comment
gh issue view <n> --json labels,comments --jq '"divergence #<n> ok: labels " + ([.labels[].name] | join(",")) + ", " + ([.comments[] | select(.body | contains("kind=divergence"))] | length | tostring) + " divergence comment(s)"'
```

### sweep

After a merge to the default branch. Three checks, each with its repair, one block. A re-run skips
what an earlier one finished: a closed ticket drops out of check 1, a SHA already in a `retro`
ticket drops out of check 2, a closed epic out of check 3.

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

```bash
set -eu; W=; trap 'echo "sweep FAILED. written before the failure:${W:- nothing}"' ERR
note() { W="$W $*;"; }; cm() { f=$(mktemp); cat >"$f"; gh issue comment "$1" --body-file "$f" >/dev/null; rm "$f"; }
D=<default>; git fetch -q origin
for n in $(gh issue list --state open --label done --limit 1000 --json number --jq '.[].number'); do   # check 1
  sha=$(git log origin/$D --format=%h -1 --grep="^Closes: #$n\$")
  [ -n "$sha" ] || continue
  cm "$n" <<EOF
<!-- epf3:comment kind=closed -->
> *AI agent: manage-tickets | #$n | $D*

Closing: the closing commit $sha is on \`$D\`.
EOF
  gh issue close "$n" --reason completed >/dev/null; note "closed #$n"
done
first=$(gh issue list --state all --limit 1000 --json createdAt,body --jq '[.[] | select(.body | startswith("<!-- epf3:")) | .createdAt] | min')   # check 2
known=$(gh issue list --state all --label retro --limit 1000 --json body --jq '.[].body')
r=$(mktemp)
git log origin/$D --since="$first" --no-merges --format='%H%x09%s%x09%(trailers:key=Refs,key=Closes,valueonly,separator=%x2C)' \
  | awk -F'\t' '$3 == ""' | while IFS=$'\t' read -r h s _; do grep -qF "$h" <<<"$known" || echo "- $h $s"; done >"$r"
if [ -s "$r" ]; then
  f=$(mktemp); { printf '<!-- epf3:ticket origin=retro -->\n> *AI agent: manage-tickets | sweep | %s*\n\nCommits on `%s` with no `Refs:` or `Closes:` trailer:\n\n' "$D" "$D"; cat "$r"; } >"$f"
  url=$(gh issue create --title "Retro: unreferenced commits on $D" --label retro --body-file "$f")
  gh issue close "${url##*/}" --reason completed >/dev/null; note "retro #${url##*/}"
fi
for e in $(gh issue list --state open --label Epic --json number,subIssuesSummary --jq '.[] | select(.subIssuesSummary.total > 0 and .subIssuesSummary.total == .subIssuesSummary.completed) | .number'); do   # check 3
  cm "$e" <<EOF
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
highest, each a sub-issue of the existing epic. Wire blocking links, including onto existing
tickets. Then one edit to the epic body: append the new tickets under `Tickets`, headed
`Addendum <n> (<YYYY-MM-DD>)`.

One call, shaped like the `to-tickets` Publish block without the epic: each new ticket created with
`--parent <epic>` and its number kept, the blocking links added, then the epic body edited, all in
the same call. The block shows one ticket; repeat its create and link lines per ticket.

```bash
set -eu; W=; trap 'echo "amend FAILED. written before the failure:${W:- nothing}"' ERR
note() { W="$W $*;"; }
epic=<epic>; e=$(mktemp); gh issue view $epic --json body --jq .body >"$e"
if ! grep -q 'Addendum <n> (' "$e"; then                        # a re-run finds the epic already edited
  t1=$(gh issue create --title "<KEY> · <title>" --label <labels> --parent $epic --body-file <body1>); t1=${t1##*/}; note "created #$t1"
  gh issue edit $t1 --add-blocked-by <blocker> >/dev/null; note "link #$t1 blocked by #<blocker>"   # per blocking link
  printf '\nAddendum <n> (<YYYY-MM-DD>)\n- <KEY> · <title> #%s\n' "$t1" >>"$e"
  gh issue edit $epic --body-file "$e" >/dev/null; note "epic body"
fi
gh issue view $epic --json subIssuesSummary --jq '"amend ok: epic #'"$epic"' has " + (.subIssuesSummary.total | tostring) + " tickets"'
```

A re-run after a failure finds already-created tickets by marker (`github.md`, Markers) and skips
their create; the `FAILED` line names what exists.

### supersede `<old> <new>`

The new spec's epic is published. For each ticket under the old epic:

- **Open with no state label:** comment `kind=superseded` pointing at the new epic, then close with
  `--reason "not planned"`.
- **`in-progress`:** comment only. The orchestrator stops or finishes it, and it closes normally.
- **`done` or closed:** untouched. That work exists.

Then the old epic: comment, then close with `--reason "not planned"`.

```bash
set -eu; W=; trap 'echo "supersede FAILED. written before the failure:${W:- nothing}"' ERR
note() { W="$W $*;"; }; cm() { f=$(mktemp); cat >"$f"; gh issue comment "$1" --body-file "$f" >/dev/null; rm "$f"; }
old=<old>; new=<new>
sup() { cm "$1" <<EOF
<!-- epf3:comment kind=superseded -->
> *AI agent: manage-tickets | #$1 | supersede*

Superseded by #$new.
EOF
}
while read -r n labels; do
  case ",$labels," in
    *,done,*) ;;                                                    # that work exists
    *,in-progress,*) sup "$n"; note "commented #$n" ;;              # the orchestrator stops or finishes it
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
