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
git ls-remote --exit-code --heads origin development >/dev/null   # none: not onboarded, stop
BRANCH=$(git branch --show-current)
TARGET=development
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
for dep in node_modules .venv frontend/node_modules backend/node_modules backend/.venv; do
  [ -d "$MAIN/$dep" ] && [ ! -e "$WT/$dep" ] || continue
  lock=$(cd "$MAIN/$(dirname "$dep")" && ls package-lock.json requirements.txt poetry.lock uv.lock 2>/dev/null | head -1)
  if [ -n "$lock" ] && cmp -s "$MAIN/$(dirname "$dep")/$lock" "$WT/$(dirname "$dep")/$lock"; then
    ln -s "$MAIN/$dep" "$WT/$dep"          # same lockfile: share the install
  else
    echo "$dep: lockfile differs in the worktree; install there with the repo's own command (npm ci, pip install -r ...)"
  fi
done
```

A link is only safe when the lockfile matches, because a branch that changes dependencies would
otherwise run against the old ones. A differing lockfile means an install in the worktree, never
a link. `git worktree remove` deletes the link, not what it points to.

## Git state

| # | Check | Command | Pass | On fail |
| --- | --- | --- | --- | --- |
| 1 | On a branch | `git branch --show-current` | not empty | detached HEAD: `git switch -c <ticket branch>` |
| 2 | Not a long-lived branch | same | not the default or integration branch, `main`, `master`, `development` | unpushed commits there (`git rev-list origin/<b>..HEAD` not empty): `git branch <ticket branch>`, `git reset --keep origin/<b>`, `git switch <ticket branch>`. The commits move; the reflog keeps the old tip. Commits already pushed to a long-lived branch: stop, that is a `devops` repair |
| 3 | Branch name | same | `<type>/<n>-<slug>`, type from `github.md`, and the branch the claim comment names | unpushed: `git branch -m <right name>`. Pushed: advisory in the report; a rename is a delete and a push, and the claim comment points at the old name |
| 4 | Hooks installed | `ls "$(git rev-parse --git-common-dir)/hooks"` | `pre-commit`, `commit-msg`, `pre-push` present and naming prek or pre-commit | config committed: `prek install`. No config in the repo: every hook run below uses `--config <skill dir>/hooks/pre-commit-config.yaml`, and the report says the repo lacks one |
| 5 | Clean tree | `git status --porcelain` | empty, except ignored agent directories | branch mode: anything else is leftover work, and the ticket stops until it is explained. Working-tree mode: this is the input |
| 6 | Level with its own remote | `git rev-list --left-right --count origin/$BRANCH...HEAD` | left (behind) is 0 | behind only: `git merge --ff-only origin/$BRANCH`. Behind and ahead: diverged, someone else pushed. Stop. Never force, never rebase. No remote branch yet: pass, the push sets it |
| 7 | Only this ticket's commits | `git log --no-merges --format='%h %s%x09%(trailers:key=Refs,key=Closes,valueonly,separator=%x2C)' origin/$TARGET..HEAD` | every commit names `#<n>` or a `discovered` ticket filed during it | foreign commits: the branch was cut from the wrong base or took another ticket's work. Stop and list the SHAs. Never drop them by rewriting |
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

The merge changed the tree, so everything verified before it is stale: the hook run, the checks
from 5 on, and the suite run again.

## Commit messages

For every commit in `origin/$TARGET..HEAD`, the same checks the `commit-msg` stage runs:

```bash
for c in $(git rev-list --no-merges origin/$TARGET..HEAD); do
  git log -1 --format=%B "$c" > <scratch>/msg
  prek run --hook-stage commit-msg --commit-msg-filename <scratch>/msg || echo "$c failed"
done
git log --format='%(trailers:key=Closes,valueonly)' origin/$TARGET..HEAD | grep -c "#<n>"   # at least 1
```

- **A failed message on an unpushed commit** is reworded: `git commit --amend` for HEAD, or a
  reshape per `commits.md`.
- **A failed message on a pushed commit** cannot be fixed. It is advisory, and the report says the
  hooks were not installed when it was made.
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

The budget is `implement` D7's: 500 changed lines and 10 files, generated files excluded. Over it,
the report says so with the reason from the implement ledger, and the Standards reviewer is told.
Over 1000 lines, or a modest line count spread across many files, the reviewer is asked whether
this should have been two tickets. Size is never a hook: a per-commit limit only teaches an agent
to make more commits.

## CI readiness

### What each step will trigger

| Ship step | Look in | Typically |
| --- | --- | --- |
| push the ticket branch | `.github/workflows/*.yml` `on.push.branches`; the Jenkinsfile's branch allowlist | a Jenkinsfile that builds only `development` and `main`: a ticket push triggers nothing |
| open the PR | `on.pull_request.branches` | whatever quality gate a workflow runs on PRs into the target; one that fails whatever the change (a pinned runtime the code has outgrown) is named, not chased |
| merge into the target | `on.push.branches`; the Jenkinsfile allowlist | a merge into `development` builds and deploys the dev stack |

```bash
grep -n -A8 '^on:' .github/workflows/*.yml 2>/dev/null
grep -n -iE "branch|when|pollSCM|githubPush" Jenkinsfile 2>/dev/null | head -20
```

When Jenkins does not build PR branches, a PR into `development` shows no checks at all.
`ship`'s own run is the only gate before that merge, which is why it is run fresh.

### Run the triggered pipeline here first

For each pipeline a step will trigger, run every `run:` or `sh` step that can run on this machine,
with the same command, before the push, PR or merge that triggers it: install from the lockfile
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

Any row that needs a human step before the deploy can work holds the merge. The report names the
step and the user decides.

### The PR

```bash
gh pr view <pr> --json number,state,isDraft,baseRefName,mergeable,mergeStateStatus,statusCheckRollup
gh pr checks <pr> --watch --fail-fast       # background, bounded; exit 8 means pending
```

Hand the PR over for review only on `mergeable` `MERGEABLE` and `mergeStateStatus` `CLEAN`.
`UNKNOWN` is still being computed: poll. `UNSTABLE` (a check that did not pass), `DIRTY`, `BEHIND`
and `DRAFT` are stops. GitHub Free cannot require a check, so GitHub would allow a merge past
a red one; `ship` never reports such a PR as ready.

### After the merge

Run by `/ship <n>` right after it merges on the user's word, or once the PR was merged another way (`SKILL.md`, Resume).

- **Actions**: `gh run list --branch $TARGET --limit 3 --json databaseId,headSha,status,conclusion,workflowName`,
  then `gh run watch <id> --exit-status` in the background with a timeout.
- **Jenkins**: the one-build query in `../devops/jenkins.md`, polled in the background until a
  build's `lastBuiltRevision` equals the merge SHA, for at most ten minutes, or longer when the job's
  poll interval is longer. SUCCESS means the image built and the container started. It says nothing about health,
  which is `devops` Observe's check.
- **A red build after the merge**: the ticket is still done, because its commits are on the
  integration branch. `manage-tickets` bug with the build URL, and the report sends the rollback
  to `devops`. `ship` never reverts on its own.
