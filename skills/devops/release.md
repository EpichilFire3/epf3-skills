# Branches, promotion, tags and releases

Read by `devops` in Release mode. Ticket branches, commit trailers, merge methods and the rule
against pushing to the default branch are in `../manage-tickets/github.md`, and they are not
repeated here. This file owns what happens after a ticket merges: promotion between the
long-lived branches, tags, GitHub releases, hotfixes and branch cleanup.

## What to expect

- **The branches.** `development`, the integration branch; `main`, production; and short-lived
  ticket branches. There is no staging branch or environment: `development` is the last check
  before `main`. Under the default deploy path (`SKILL.md`) Jenkins deploys `development` and
  `main` when they move, so every merge into either is a deploy.
- **Who merges.** Only on the user's word, promotions included. Release opens the PR and stops;
  it merges when the user says so (`../manage-tickets/github.md`, Branch flow).
- **Any other long-lived branch** has no known purpose. Leave it alone and ask.
- **Stale branches** pile up when merged branches are not deleted. Branch cleanup (below) lists
  them.
- **No branch protection is possible** on private repos under GitHub Free, where the API answers
  403. Every rule in this file is kept by the agent.

## Promotion to production

Promote only when `development` is healthy (the health gate passes on its port) and the user
asks for a release. Per `github.md`: merge the target into the promoting branch first and
resolve conflicts there, then open a PR:

```bash
git fetch origin
git switch development && git merge --ff-only origin/development
git merge origin/main                       # resolve conflicts here, never on main
git push origin development                 # this push redeploys development
gh pr create --base main --head development --title "Release <version>" --body-file <file>
```

When the merge of `main` brought anything in, wait for the `development` build and run its
health gate again before going on.

The PR body is the release summary. Write it to `.devops/release-<repo>-<date>.md` (gitignored)
as well, so the ledger holds it:

```
Production release: <repo>, development at <sha> (<short date>)

What goes out    one line per ticket: #<n> <title>, from the trailers (command below)
Promote          development -> main, merge commit, then the production deploy for <repo>
Before deploy    database migrations to run, in order, with the file names | none
                 new environment variables for the production env file, names only | none
Check after      <health URL or page> answers; <one user-visible thing to look at>
Roll back        <the production image tag running now>
Dev evidence     development build #<b> SUCCESS on <sha>, health gate passed at <time>
```

```bash
git log origin/main..origin/development --format='%(trailers:key=Refs,valueonly)%(trailers:key=Closes,valueonly)' | sort -u
```

Never put a secret value, a password or a connection string in it: names only. A step in
`Before deploy` that only a person can do (a new value in the production env file) goes under
Human in the report, and the merge waits until the user says it is done.

The merge and the production deploy are prod tier: one gate block each, and the user's yes to
each. Under `SB_RUN_ID` each block, and the wait on a `Before deploy` step, is a gate per
`../harness-mode/gates.md`, with `--urgency high`. Record the running production tag first; it is the rollback. After the merge, wait for the
`main` build (or trigger the production job when the pipeline does not poll `main`), then run the
health gate on production. A failed gate rolls back to the recorded tag (`lifecycle.md`). Once
production is healthy, the tag, the release and the `manage-tickets` sweep below follow.

**When the health gate fails after a merge**, roll back the image first (`lifecycle.md`). That
takes minutes and touches nothing in git. The branch still holds the bad commit, though, and the
next merge into it deploys that commit again. So before anything else merges into that branch,
fix forward with a ticket or revert the merge: `git revert -m 1 <merge sha>` on a local `fix/`
branch that `ship` merges into `development`, or, on `main`, a `hotfix/` branch and its PR
(Hotfix, below).

## Tags

- **When.** After `main` is promoted, deployed, and production passed the health gate. Tag that
  merge commit on `main`. Never tag before that evidence.
- **Name.** `vMAJOR.MINOR.PATCH`, annotated. Never a lightweight tag: annotated tags carry the
  tagger, the date and a message, and `git describe` skips lightweight ones by default.
- **The version** follows the Conventional Commits the tickets already use. A breaking change
  (`!` after the type, or a `BREAKING CHANGE:` footer) bumps major, `feat` bumps minor, and
  anything else bumps patch. The commits since the last tag:

  ```bash
  last=$(git describe --tags --abbrev=0 origin/main 2>/dev/null || true)
  git log ${last:+$last..}origin/main --format='%s'
  ```

  The first tag in a repo, `v0.1.0` or `v1.0.0`, is the user's decision. The rules above apply
  from then on.
- **Create and push one tag.** Pushing is prod tier.

  ```bash
  git tag -a v1.4.0 <merge sha> -m "v1.4.0" -m "<one line per ticket>"
  git push origin v1.4.0
  ```

  Never `git push --tags`, which pushes every local tag, stray ones included.
- **Tags never move.** No `git tag -f`, and no force push of a tag: both are never tier. A wrong
  tag gets a new patch version. Deleting a remote tag
  (`git push origin --delete <tag>`) happens only on the user's request, behind a gate block.
- **Images.** Until a registry exists, release notes name the image the tag is running as, for
  example "deployed as <app>:main-<build>".

## GitHub releases

Publish a draft first, then make it public after review. Publishing is prod tier.

```bash
gh release create v1.4.0 --verify-tag --draft --title "v1.4.0" --generate-notes
gh release view v1.4.0 --json tagName,url,isDraft,body
gh release edit v1.4.0 --draft=false
```

`--verify-tag` stops `gh` from creating a tag that was never pushed. `--generate-notes` lists
the PRs merged since the previous release. For a first release, add
`--notes-start-tag <tag>` or write the notes by hand.

## Changelog

The GitHub releases are the changelog. There is no `CHANGELOG.md`, and none gets written: every
promotion would conflict in it, and it would drift from the PRs it restates. The release notes
come from PR titles, which carry the ticket key and the Conventional Commit type. Anyone who
needs a changelog gets the release notes:
`gh release view <tag> --json body --jq .body`.

## Hotfix

When production is broken and `development` has work that is not ready to ship:

1. **Roll production back first**, when an earlier image is known good: an Operate action, prod
   tier, behind its own gate block (`lifecycle.md`).
2. **A bug ticket**, per `manage-tickets`.
3. **Branch `hotfix/<n>-<slug>` from `origin/main`.** This is a deliberate exception to
   `github.md`, which branches from the integration branch and never pushes a branch. The ledger
   says so. `hotfix/` is the one prefix the guard and the pre-push hook let through, because
   `main` takes no pushes and a fix that skips `development` has to reach it as a PR.
4. **Push the branch and open a PR into `main`** with the release summary (above) naming the
   branch instead of `development`. Merging it and deploying production are prod tier: a gate
   block each, on the user's yes, then the health gate.
5. **Once production is healthy**, open a PR merging `main` back into `development`, and merge it
   on the user's word, so the fix is not lost and the next promotion does not conflict. Then tag
   the patch version, and delete `hotfix/<n>-<slug>` from origin once it is an ancestor of `main`.

## Branch cleanup

Only `main` and `development` live on origin (`../manage-tickets/github.md`, Branch flow), plus
a `hotfix/` branch while its PR is open. Anything else on origin was pushed before that rule or
by hand, and is listed for deletion:

```bash
git fetch --prune origin
git for-each-ref --sort=committerdate refs/remotes/origin \
  --format='%(committerdate:short) %(refname:short) %(authorname)' \
  | grep -vE ' origin(/(HEAD|main|master|development))? '
git branch -r --no-merged origin/development \
  | grep -vE 'origin/(HEAD|main|master|development)$'   # holds work development lacks
```

- **Deleting remote branches is prod tier.** List them in one gate block, which one yes covers,
  marking each one the second command lists as holding unmerged work. Then run
  `git push origin --delete <b1> <b2> ...`. The guard denies deleting a long-lived branch.
- **Never delete**: the default branch, the integration branch, a branch with an open PR
  (`gh pr list --head <b> --state open`), or a branch named in an `in-progress` ticket's claim
  comment. `ship`'s after-merge run closes the PR of a branch it merged.
- **Local branches**: where the ticket branches live. `git branch --merged origin/development`
  lists the merged ones; `git branch -d`, never `-D`. Local tier. `ship`'s after-merge run
  already deletes the branch it merged, so this is for branches merged some other way.
- **GitHub's "Automatically delete head branches" stays off** in every repo. A promotion PR's
  head is `development`, and with no branch protection on GitHub Free, that setting
  would delete the branch the moment the promotion merged.

## Validate

- `git show --no-patch <tag>`: the tagger, the date, the message, and the commit it points to.
- `git ls-remote --tags origin <tag>`: the tag reached the remote.
- `gh release view <tag>`: the release exists, and is a draft or public as intended.
