# Ship checks

Git state, commit messages, size and CI readiness, as commands with pass conditions. Read by
`ship`. A failed check is either repaired by `ship`, as written in its row, or it stops the
ticket with the reason. Branch rules, trailers and merge methods are in
`../manage-tickets/github.md`; tags and promotion belong to `../devops/release.md`. Neither is
repeated here.

## Setup

```bash
gh repo view --json nameWithOwner,defaultBranchRef --jq '.nameWithOwner + " " + .defaultBranchRef.name'
git fetch --prune origin
git ls-remote --exit-code --heads origin development >/dev/null   # none: not onboarded, stop, unless main-only (github.md)
BRANCH=$(git branch --show-current)
TARGET=development   # main in a main-only repo
```

Both go in the ledger header. Commit ranges are `origin/$TARGET..HEAD` (two dots); the diff is
`origin/$TARGET...HEAD` (three dots), so the review sees only what this branch adds.

### Worktree dependencies

A worktree made with `git worktree add` has the tracked files and nothing else, so the repo's
own commands fail in it for want of `node_modules` or a virtualenv. Right after `git worktree
add`, for each dependency directory the main checkout has (`node_modules`, `.venv`, and the same
under a project subdirectory such as `frontend/` or `backend/`):

```bash
MAIN=$(git rev-parse --show-toplevel)     # run from the main checkout
WT=<the worktree>
for dep in node_modules frontend/node_modules backend/node_modules; do
  [ -d "$MAIN/$dep" ] && [ ! -e "$WT/$dep" ] || continue
  lock=$(cd "$MAIN/$(dirname "$dep")" && ls package-lock.json 2>/dev/null | head -1)
  if [ -n "$lock" ] && cmp -s "$MAIN/$(dirname "$dep")/$lock" "$WT/$(dirname "$dep")/$lock"; then
    ln -s "$MAIN/$dep" "$WT/$dep"          # same lockfile: share the install
  else
    echo "$dep: lockfile differs in the worktree; install there with the repo's own command (npm ci, ...)"
  fi
done
for venv in .venv backend/.venv; do
  [ -d "$MAIN/$venv" ] && [ ! -e "$WT/$venv" ] || continue
  dir="$WT/$(dirname "$venv")"
  if [ -f "$dir/uv.lock" ]; then
    (cd "$dir" && uv sync)                 # a fresh venv in the worktree, from uv's cache
  else
    echo "$venv: make a fresh venv in the worktree with the repo's own install command (pip install -e ., poetry install, ...)"
  fi
done
```

A `node_modules` link is only safe when the lockfile matches, because a branch that changes
dependencies would otherwise run against the old ones. A differing lockfile means an install in
the worktree, never a link. `git worktree remove` deletes the link, not what it points to.

A Python venv is never linked, whatever the lockfile says. The venv holds the project's own
editable install, and its `.pth` points at a single source tree, so a matching lockfile does not
make it safe to share: the first `uv sync` or `pip install -e .` in any worktree repoints it, and
every checkout then runs that worktree's code. Each worktree gets its own venv.

## Git state

| # | Check | Command | Pass | On fail |
| --- | --- | --- | --- | --- |
| 1 | On a branch | `git branch --show-current` | not empty | detached HEAD: `git switch -c <ticket branch>` |
| 2 | Not a long-lived branch | same | not the default or integration branch, `main`, `master`, `development` | unpushed commits there (`git rev-list origin/<b>..HEAD` not empty): `git branch <ticket branch>`, `git reset --keep origin/<b>`, `git switch <ticket branch>`. The commits move; the reflog keeps the old tip. Commits already pushed to a long-lived branch: stop, that is a `devops` repair |
| 3 | Branch name | same | `<type>/<n>-<slug>`, type from `github.md`, and the branch the claim comment names | `git branch -m <right name>`, and the report names the old one, since the claim comment points at it |
| 4 | Hooks installed | `ls "$(git rev-parse --git-common-dir)/hooks"` | `pre-commit`, `commit-msg`, `pre-push` present and naming prek or pre-commit | config committed: `prek install`. No config in the repo: every hook run below uses `--config <skill dir>/hooks/pre-commit-config.yaml`, and the report says the repo lacks one |
| 5 | Clean tree | `git status --porcelain` | empty, except ignored agent directories | branch mode: anything else is leftover work, and the ticket stops until it is explained. Working-tree mode: this is the input |
| 6 | Local only | `git ls-remote --heads origin $BRANCH` | empty: ticket branches never go to origin (`github.md`, Branch flow) | the branch was pushed before this rule or by hand. Never push it again. When `origin/$BRANCH` holds commits HEAD lacks (`git rev-list HEAD..origin/$BRANCH` not empty), someone else pushed there: stop. Otherwise go on; step 13 deletes the remote copy and closes any open PR for it after the merge |
| 7 | Only this ticket's commits | `git log --no-merges --format='%h %s%x09%(trailers:key=Refs,key=Closes,valueonly,separator=%x2C)' origin/$TARGET..HEAD` | every commit names `#<n>` or a ticket the user approved during it | foreign commits: the branch was cut from the wrong base or took another ticket's work. Stop and list the SHAs. Never drop them by rewriting |
| 8 | Behind the target | `git rev-list --left-right --count origin/$TARGET...HEAD` | left is 0 | sync: below |
| 9 | Tags | `git tag --points-at HEAD`; `git tag --merged HEAD --no-merged origin/$TARGET` | both empty | a tag on unmerged work: report it and never push it. Release tags are annotated, semver, on the default branch, after health, and they are `devops`'s |
| 10 | Labels | `gh issue view <n> --json labels` | `in-progress`; an area label when the repo has a family | report only. `ship` changes a label only through `manage-tickets` done |

### Sync with the target

Check 8 failing is the divergent-history case. Merge, never rebase (`github.md`, Branch flow):

```bash
git merge-tree --write-tree origin/$TARGET HEAD >/dev/null || echo "will conflict"   # predicts, touches nothing
git merge origin/$TARGET                                                            # on the ticket branch
```

Conflicts are resolved on the ticket branch. Read both sides' commits and tickets first. Keep
both intents where they are compatible and invent nothing that was on neither side. Lockfiles and
generated files are regenerated, never hand-merged. Where the two intents cannot both hold, stop:
`git merge --abort`, and the ticket is `blocked` naming the files and the ticket on the other side.
Never resolve a whole file with `--ours` or `--theirs`. (mattpocock `resolving-merge-conflicts`,
with a stop where it says never abort.)

The merge changed the tree, so what was verified before it is stale, and the target's new code
can interact with the ticket. A sync adds to the suite the radius run of the incoming diff, the
head before the merge to HEAD (`radius.py --base <that head, the merge commit's first parent>
--head HEAD`), and the wide run, whether or not `covers` says one is due (`SKILL.md` step 5, The
suite; a main-only repo leaves the wide run to the full run before the merge). It replaces nothing:
when a review already stands, the `SKILL.md` step 8 re-check runs, its radius run of the reviewed
head to HEAD with the sync's runs added, and `moved-target.md`, When the target moved, decides
whether anything is reviewed again. When no review stands yet, `SKILL.md` step 5 runs in full,
its radius run of the ticket's diff with the sync's runs added.

## Commit messages

For every commit in `origin/$TARGET..HEAD`, the same checks the `commit-msg` stage runs:

```bash
for c in $(git rev-list --no-merges origin/$TARGET..HEAD); do
  git log -1 --format=%B "$c" > <scratch>/msg
  prek run --hook-stage commit-msg --commit-msg-filename <scratch>/msg || echo "$c failed"
done
git log --format='%(trailers:key=Closes,valueonly)' origin/$TARGET..HEAD | grep -c "#<n>"   # at least 1
```

- **A failed message** is reworded: `git commit --amend` for HEAD, or a reshape per `commits.md`.
  Ticket commits are local until the merge, so every one of them can still be fixed. A commit
  already on origin (check 6) cannot: it is advisory, and the report says the hooks were not
  installed when it was made.
- **No `Closes: #<n>`** in the range: the next commit `ship` makes on the branch carries it. When
  `ship` makes none, `git commit --allow-empty` with the subject `chore(<scope>): close #<n>` and
  the trailer. This is the one empty commit allowed, and it exists only for the trailer.
- **Which style the subject follows** is the repo's, per `commits.md`. The hook config's
  `commit-subject` entry encodes the same choice.

## Hooks over the range

The whole branch through the same config every commit met, so a commit made with `--no-verify`,
or before the hooks were installed, is caught here:

```bash
prek run --from-ref origin/$TARGET --to-ref HEAD
prek run --hook-stage pre-push --from-ref origin/$TARGET --to-ref HEAD
```

`pre-commit run` takes the same flags where prek is absent.

## Size

```bash
git diff --numstat origin/$TARGET...HEAD -- . ':(exclude)<each generated path>' \
  | awk '{a+=$1; d+=$2; f++} END {print a" added, "d" deleted, "f" files"}'
```

Documentation corrected because the change made it wrong is not counted. The `Docs` row of the
implement ledger's report gives each corrected path with its corrected lines, `+<a> -<d>`: subtract
those from the added and deleted totals, never the file's other lines. A file leaves the file count
only when its whole diff is the correction. No row, nothing to subtract.

The budget is `implement` D7's: 500 changed lines and 10 files, generated files and those corrections excluded. Over it,
the report says so with the reason from the implement ledger, and the Standards reviewer is told.
Over 1000 lines, or a modest line count spread across many files, the reviewer is asked whether
this should have been two tickets. Size is never a hook: a per-commit limit only teaches an agent
to make more commits.

## CI readiness

### What each step will trigger

| Ship step | Look in | Typically |
| --- | --- | --- |
| merge into the target, the push of the target (`development`, or `main` in a main-only repo) | `.github/workflows/*.yml` `on.push.branches`; the Jenkinsfile's branch allowlist | a merge into `development` builds and deploys the dev stack |

The ticket branch is never pushed and there is no PR, so `on.pull_request` workflows never run
for a ticket. A quality gate that lives only there runs here, in the next section, or nowhere.

```bash
grep -n -A8 '^on:' .github/workflows/*.yml 2>/dev/null
grep -n -iE "branch|when|pollSCM|githubPush" Jenkinsfile 2>/dev/null | head -20
```

`ship`'s own run is the only gate before that merge, which is why it is run fresh.

### Deploy stop

The target alone decides it. When the target is `main` (a main-only repo) and a pipeline the
push of `main` triggers has a deploy step (an image push, a `deploy`, `ssh` or `kubectl` step, a
Jenkins deploy stage), the merge is a deploy stop: `ship` stops at `ready, awaiting review` with
`Stopped  merge triggers a deploy: <pipeline and step>`, and only the user's `merge` passes it.
A deploy that a push of `development` triggers is not a deploy stop: the dev stack exists to take
merges, and production is reached through `devops` Release, which has its own gate. No pipeline,
or one with no deploy step: no deploy stop.

### Run the triggered pipeline here first

For each pipeline a step will trigger, run every `run:` or `sh` step that can run on this machine,
with the same command, before the merge that triggers it: install from the lockfile
(`npm ci`, `pip install -r`), lint, type check, tests, build. Name every step that cannot run here
(an image build without docker, Sonar, the deploy) as not run. A step that fails here fails there.

### Deploy readiness

Before a merge into a branch that deploys:

| Check | How | Pass |
| --- | --- | --- |
| New environment variables | added lines matching `process\.env\.[A-Z_]+`, `os\.environ`, `os\.getenv`, `ConfigService.*get\(`, new settings fields | each is in `.env.example`, and the report lists it as a host env file or Jenkins credential to add before the merge. The adding is a human step (`wizard`); an unlisted variable holds the merge |
| Dependencies | the dependency sections of `package.json`, `requirements.txt` or `pyproject.toml` changed | the lockfile changed in the same commit, and the runtime constraint (`engines`, `requires-python`) still matches the Dockerfile's base image |
| Migrations | added files under the migration paths | the report says how the deploy applies them. When the pipeline applies none, it names the manual step |
| Infra files | the diff touches a Dockerfile, compose file, Jenkinsfile or workflow | `devops` Author's rules hold. A changed Jenkinsfile goes through the validate endpoint in `../devops/jenkins.md` when the controller is reachable; a changed workflow through `actionlint` when installed |
| Generated files | the diff touches a generated path | the regeneration command is in the implement ledger (unslop sensor 16) |

Any row that needs a human step before the deploy can work holds the merge. The merge gate fails and
the status is `held`: the report names the step, `merge` does not pass it, and it has to be done
first.

### Before the merge

What GitHub's mergeability check did for a PR, done locally. Run at the hand-over and again
right before `merge`:

```bash
git fetch origin
git merge-base --is-ancestor origin/$TARGET HEAD     # the target is in the branch: no sync needed
git merge-tree --write-tree origin/$TARGET HEAD >/dev/null   # predicts a clean merge, touches nothing
git ls-remote --heads origin $BRANCH                 # still empty, or check 6's repair
```

Merge, or report the branch ready, only when all three hold. The target moving since the sync
is handled once, by `moved-target.md`, When the target moved (and by step 12's single retry when
it happens at the push), never by a second pass of its own.

### After the merge

Run by `/ship <n>` right after it merges, or once the branch was merged another
way (`SKILL.md`, After the merge).

- **Actions**: `gh run list --branch $TARGET --limit 3 --json databaseId,headSha,status,conclusion,workflowName`,
  then `gh run watch <id> --exit-status` in the background with a timeout.
- **Jenkins**: the one-build query in `../devops/jenkins.md`, polled in the background until a
  build's `lastBuiltRevision` equals the merge SHA, for at most ten minutes, or longer when the job's
  poll interval is longer. SUCCESS means the image built and the container started. It says nothing about health,
  which is `devops` Observe's check.
- **A red build after the merge**: the ticket is still done, because its commits are on the
  integration branch. `manage-tickets` bug with the build URL, and the report sends the rollback
  to `devops`. `ship` never reverts on its own.
