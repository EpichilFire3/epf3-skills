# GitHub conventions for epf3 repos

Shared by `to-tickets` and `manage-tickets`. Every tracker write either skill makes is one of the
`gh` commands in this file. There is no wrapper script and no MCP server: `gh` 2.94 or later is the
whole interface (this machine has 2.98.0). The GitHub MCP server is not used because it cannot
write issue dependencies, and the frontier depends on them.

## What these repos are

- Every repo lives under one personal GitHub account, the owner of the repo's `origin`
  (`gh repo view --json owner --jq .owner.login`), on GitHub Free, with no organisation.
- **No issue types.** Types are organisation-only. Never pass `--type`.
- **No branch protection, no rulesets, no required checks.** A private repo under Free cannot have
  them (the API answers 403), and a public one does without them: `ship` pushes each merge straight
  to the default branch, which a pull-request requirement would refuse. Nothing on GitHub stops a
  push to the default branch or a merge past a red check. Every rule in this file is kept by the
  agent and by local hooks, never by GitHub.
- All three merge methods stay enabled. Repos merge with merge commits; the rule against squash and
  rebase is the agent's.

## Repo and branches

Resolve the repo from the checkout, never from memory:

```bash
gh repo view --json nameWithOwner,defaultBranchRef --jq '.nameWithOwner + " " + .defaultBranchRef.name'
```

**Default branch.** Where a ticket closes. `main`, or whatever `defaultBranchRef` names
(`master` in an older repo).

**Integration branch.** Where a ticket is done. `development`, in every epf3 repo. It
promotes to the default branch. There is no staging branch: `development`, `main` and ticket
branches are the only branches. A repo without `development` on its remote is not onboarded:
say so and stop, and the fix is `setup-skills` Onboard, never a ticket branch aimed at the
default branch. The one exception is a main-only repo (`MAIN_ONLY_REPOS` in `../ship/hooks/guard-git.py`:
epf3-skills, and the profile repo EpichilFire3): it has no integration branch, and its work
lands on `main`, which is then its target.

```bash
git ls-remote --exit-code --heads origin development >/dev/null || echo "no development branch: not onboarded"
```

## Description and topics

Every active repo carries a one-line description (what it is, its stack, the repo it pairs
with) and topics from four families: product (`<product>`, one per project), layer (`backend`,
`frontend`, `tooling`), domain (`<domain>`), and one per framework or language. Topic names are
visible outside the repo, so never a client's name. Find a repo's counterpart by topic, never by
guessing its name:

```bash
gh repo list "$(gh repo view --json owner --jq .owner.login)" --topic <product> --json name,description
```

When a repo's stack or pairing changes, update both when that change merges:
`gh repo edit --description "<line>" --add-topic <t>`, and `--remove-topic` for one that no
longer holds.

## Branch flow

1. Branch from `development`, the integration branch. Name it
   `<type>/<issue>-<slug>`, type one of `feat`, `fix`, `perf`, `docs`, `chore`, `refactor`,
   `test`. Example: `feat/412-report-preview`.
2. Commit on it. Every commit carries trailers (see Commits).
3. Before merging, bring the target in: `git fetch origin && git merge origin/<target>`. Resolve
   conflicts on the ticket branch, never on the target.
4. **The ticket branch stays on this machine.** It is never pushed to origin, so there is no PR
   for it. `ship` checks and reviews it locally and, when its merge gate holds, merges it into
   the target with `git merge --no-ff` and pushes the target. It stops at ready for the user
   instead on a deploy stop (the push of `main` would deploy) or when the user ran
   `/ship <n> ready`; the user reviews the branch (`git diff origin/<target>...<branch>`) and says
   merge. The merge commit is the first time the ticket's commits reach GitHub, and
   `git revert -m 1 <merge sha>` undoes it.
5. Promotion from `development` to `main` is a PR, since both are long-lived and on origin: merge
   the higher branch into the lower first, resolve there, then a PR the user says merge on.

**Only `main` and `development` live on origin.** No ticket, fix, test or devops branch is pushed,
and none is deleted from origin except one pushed before this rule or by hand. Work that exists
only on this machine is lost with it; that is the accepted cost of keeping origin to the two
branches. The guard denies any other branch push for agents (`../ship/hooks/guard-git.py`), and
the commit gate's pre-push hook does for everyone (`../ship/hooks.md`).

**Who decides a merge.** A ticket branch merges when `ship`'s merge gate holds: both review axes
approved or every blocking finding addressed and the rest of the gate holds, as `../ship/SKILL.md`
defines it (the one definition). The user decides where a merge would deploy
from `main` (a deploy stop) and wherever they asked `ship` to stop at ready: they say merge, in
the session or as `/ship <n> merge`. Every promotion PR is the user's to merge. No other skill
merges: it takes a branch as far as checked and mergeable, then stops and says so. This is a
working rule, not a hook.

**Never push to the default branch.** Everything reaches it through a promotion PR.

**`main` and production go through `devops` Release.** Promoting `development` to `main`, tagging it and
running the production deploy happen only on the user's explicit yes to a gate block, in that
turn (`../devops/release.md`). No other skill opens a PR into `main`, merges into it or triggers a
production build.

**Never squash or rebase merge.** Both put different commits on the default branch than the ones
the issue timelines already point at, and a squash can drop the trailers that close the tickets.

## Ticket states

| State | Means | Recorded as |
| --- | --- | --- |
| ready | open, no state label, every blocker closed or `done`: nothing holds its merge | derived, never written |
| in-progress | work has been dispatched on it | label `in-progress`, claim comment |
| done | its commits are merged into the integration branch on origin | label `done` replaces `in-progress`, done comment |
| closed | its commits are on the default branch | GitHub closes it from the `Closes:` trailer |

Blocked is derived from `blockedBy` links and is never a label. A blocker counts while it is open
and not labelled `done`. It gates the merge, never the build: a blocked ticket is claimed, built and
tested while its blocker is in flight, against the contract its spec defines, and `ship` merges it
only once every blocker is `done`. A `done` blocker's commits are on the integration branch, which
the ticket syncs with before its review, so reviewers read the diff on top of them.

## Labels

Five labels belong to these skills. Where a repo already uses a name, the name is reused.

| Label | Goes on | Precedent |
| --- | --- | --- |
| `Epic` | the epic issue | the usual name for an "Epic: ..." issue |
| `in-progress` | a claimed ticket | common |
| `done` | a ticket on the integration branch | common |
| `discovered` | a ticket the user approved for work found mid-task | new |
| `retro` | a ticket filed after the commits it covers | new |

Create one only when the repo lacks it, and never with `--force`, which overwrites a colour and
description someone chose:

```bash
gh label list --limit 200 --json name --jq '.[].name'
gh label create Epic        --color 3E4B9E --description "Spec summary; its tickets are sub-issues"
gh label create in-progress --color FBCA04 --description "Claimed; work under way"
gh label create done        --color 0E8A16 --description "On the integration branch, not yet on the default branch"
gh label create discovered  --color C5DEF5 --description "Untracked work found mid-task"
gh label create retro       --color D4C5F9 --description "Filed after the commits it covers"
```

Also apply, when the repo has them:

- `bug` on bug tickets.
- One area label from the family the repo already uses: `epic:<area>`, or plain `frontend`,
  `backend`, `api`, `database` and the like. Choose from `gh label list`. Never create an area
  label.

Never apply `blocked`, `owner:*`, `reviewer:*`, priority labels (`P0` to `P2`, `priority:*`) or
milestones. The user sets those.

## Titles

- **Epic:** `Epic: <spec title>`.
- **Ticket:** `<KEY> · <title>` (`BE-7 · Read endpoints`). The separator is a middle dot, U+00B7, and it is the one non-ASCII
  character these skills write. KEY is a 2 to 5 letter uppercase abbreviation of the spec slug, a
  hyphen and a two-digit number: `CR-03`. Before choosing the abbreviation, check no existing issue
  title in the repo starts with it.
- **Standalone** (minidiff, bug, retro, discovered outside a spec): the title alone, no key.
- Under 72 characters. Glossary terms from `docs/CONTEXT.md`, exactly.

## Markers

The first line of every body and comment these skills write is a hidden marker. It is the
identity: re-runs find tickets by marker, never by title.

```
<!-- epf3:epic spec=<slug> -->
<!-- epf3:ticket spec=<slug> key=<KEY> -->
<!-- epf3:ticket origin=<discovered|minidiff|bug|retro> -->
<!-- epf3:comment kind=<claim|done|blocked|divergence|superseded|closed|diagnosis|feedback> -->
<!-- epf3:feedback piece=<skill|agent|hook> kind=<bug|friction|gap|rule> -->
```

The `feedback` marker is only on the epf3-skills repo, written by `../skill-feedback/SKILL.md`. A
feedback issue worked as a ticket (`SKILL.md`, scope) carries both: the `ticket` line goes above the
`feedback` one, so the stage gates that test for `epf3:ticket` accept it, and a find by
`contains("epf3:feedback piece=")` still returns it.

Find by marker with a local filter. `--search "in:body"` strips punctuation and misses.

```bash
gh issue list --state all --limit 1000 --json number,state,title,labels,body \
  --jq '[.[] | select(.body | contains("epf3:ticket spec=<slug> "))]'
```

## Who wrote it

Every write goes out as the `gh` login (`gh api user --jq .login`). Agents are told apart by the line
directly under the marker, on every body and every comment:

```
> *AI agent: <skill> <role> | <KEY or #n> | <branch>*
```

Examples: `> *AI agent: to-tickets | spec custom-report*`,
`> *AI agent: implement worker | CR-03 | feat/412-report-preview*`,
`> *AI agent: minidiff | #431 | fix/431-empty-state-copy*`.

## Commits

Conventional Commits subject where the repo's history uses them; otherwise the repo's own majority
style, such as imperative sentences (`implement` D28). What
goes in each commit, and the rest of the message, is `../ship/commits.md`. Issue references are
trailers in the last paragraph:

```
feat(reports): preview a custom report before export

<body>

Refs: #410
Closes: #412
Co-Authored-By: <as usual>
```

- Every commit carries at least one `Refs:` or `Closes:` trailer. No ticket, no commit: file one
  first.
- `Closes: #N` goes on the commit that finishes ticket N. Every other commit for it carries
  `Refs: #N`. Bug fixes use `Closes:` too; one keyword keeps the check simple.
- A bug fix from `diagnose` also carries `Fixes: <sha12> ("<subject>")` for the commit that
  introduced the bug, and `Refs: #<orig>` for the ticket whose work did. `Fixes:` takes a SHA and
  never an issue number: GitHub reads "Fixes" as a closing keyword, so `Fixes: #N` would close N.
  With no proven commit it reads `Fixes: unknown (omission | pre-history | not bisectable)`. The
  `fixes-trailer` hook in `../ship/hooks/` enforces it; the body is in `../diagnose/fixing.md`.
- Every ticket gets at least one commit of its own. One commit may name several tickets.
- An issue in another repo: `Refs: <owner>/<repo>#N`, with the owner as above. It links but never closes.
- Merge commits need no trailer. `ship`'s ticket merge carries `Refs: #<n>` anyway, as the last
  line of its body.
- Check a message: `git interpret-trailers --parse <msgfile> | grep -E '^(Refs|Closes): '`.

## Writes

Rules for every write:

- One `gh` command per write, run one after another, never in parallel. A bulk change is the one
  case for several writes in a command: aliased mutations in one `gh api graphql` call (`SKILL.md`,
  Hard rule 10). GitHub allows 80 content writes a minute, each mutation counted, and `gh` does not
  retry.
- Bodies and comments go through `--body-file`, never `--body`, written with a quoted heredoc
  (`<<'EOF'`) so backticks and `$` survive.
- Take a new issue's number from the URL `gh issue create` prints, and check the URL's repo is the
  one you resolved. Stop on a mismatch rather than pass a wrong number on.
- Confirm a write by reading it back, never by exit code. A call's last line is that read-back.
- On a rate-limit error (403 or 429 naming a rate limit), stop and report what was written. Every
  write is keyed by marker or label, so running the same step again resumes it.

| Action | Command |
| --- | --- |
| create epic | `gh issue create --title "Epic: <title>" --label Epic --body-file <f>` |
| create ticket | `gh issue create --title "<KEY> · <title>" --label <a,b> --parent <epic> --body-file <f>` |
| create standalone | `gh issue create --title "<title>" --label <a,b> --body-file <f>` |
| blocking link | `gh issue edit <blocked> --add-blocked-by <blocker>` |
| attach to epic | `gh issue edit <epic> --add-sub-issue <n>` |
| set state | `gh issue edit <n> --add-label in-progress` / `--remove-label in-progress --add-label done` |
| comment | `gh issue comment <n> --body-file <f>` |
| edit body | `gh issue edit <n> --body-file <f>` |
| close by hand | comment first, then `gh issue close <n> --reason completed` |
| close unbuilt | comment first, then `gh issue close <n> --reason "not planned"` |
| read back | `gh issue view <n> --json state,labels,parent,blockedBy,subIssuesSummary` |
| blocker state | `gh issue view <m> --json state,labels`, for each open `blockedBy` node of #n |

Frontier of an epic: open children with no blocker that is open and not `done`, and no state
label. `blockedBy` nodes carry no labels, so the query takes the `done` set from the same list and
matches blockers by node id.

```bash
gh issue list --state open --limit 1000 --json id,number,title,labels,parent,blockedBy \
  --jq '([.[] | select([.labels[].name] | index("done")) | .id]) as $done
        | [.[] | select(.parent.number == <epic>)
          | select([.blockedBy.nodes[] | select(.state == "OPEN" and (.id | IN($done[]) | not))] | length == 0)
          | select([.labels[].name] | (index("in-progress") or index("done")) | not)
          | {number, title}]'
```

The open tickets of an epic, which an epic run builds whatever their blockers, are the same query
without its blocker `select`.

## One call per operation

An operation in `manage-tickets/SKILL.md` is one Bash call: its `gh` writes chained under
`set -Eeuo pipefail` (`-E` so the `ERR` trap reaches the helper functions), writes still in
sequence, `>/dev/null` on every write so only a summary is echoed, and the read-back inside the
same call. The blocks in `SKILL.md` are the pattern:

- The prelude is `set -Eeuo pipefail; W=; trap 'echo "<op> FAILED. written before the failure:${W:- nothing}"' ERR`
  and `note() { W="$W $*;"; }`. Each write is followed by `note <what>`, so a failure prints what
  was recorded as written. Exit code 0 only feeds that list; the read-back is the confirmation.
- A re-run checks the marker or label before each write, so it resumes: a comment is skipped when
  the issue carries its `kind`, a ticket is found by its key marker before it is created.
- The last line is the read-back, printing one summary line.
- A comment is a quoted heredoc on stdin, passed by `--body-file -` (no temp file to remove); a body
  edit goes through a `mktemp` file, passed by `--body-file`; a block
  that needs a variable inside it says so and keeps the text free of backticks.

This is not a wrapper script: the blocks are `gh` commands written out. `gh` stays the whole
interface.
