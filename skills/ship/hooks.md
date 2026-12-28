# The commit gate: git hooks and the agent guard

The mechanical half of what the user asked the pre-commit hook to do. The judgement half (is the
diff the right size for the ticket, does it reinvent something the repo has, is it too thin or
too built, does it follow the spec) is `ship`'s reviewer, once per branch, because those are
properties of the branch and not of a commit. Research: `.epf3/research/ship.md`, D1 to D6.

## The layers

| Layer | Fires on | Covers | Checks | Budget |
| --- | --- | --- | --- | --- |
| pre-commit | `git commit`, staged files only | everyone | not on `main` (main-only repos excepted); secrets (gitleaks); whitespace errors and conflict markers in added lines; files over 500 kB; YAML and JSON parse; agent ledgers, scratch and root notes; the stack's lint and format check once the repo has a baseline | a couple of seconds |
| commit-msg | `git commit`, `git merge` | everyone | subject in the repo's style, 72 characters at most; trailers split by blank lines joined into one block; a `Refs:` or `Closes:` trailer in the last paragraph, merges exempt; a `Fixes:` trailer names a commit and never an issue (`diagnose`) | instant |
| pre-push | `git push` | everyone | not the default branch; only `main`, `development`, `hotfix/` branches and tags go to origin; every commit the push adds names a ticket; the stack's type check | tens of seconds |
| guard | Claude Code `PreToolUse` on `Bash` | agents, subagents included | no `--no-verify` or `-n`, no `SKIP=`, `PREK_SKIP=`, `HUSKY=0`, `LEFTHOOK=0`, no `core.hooksPath`; no force push; no push to the default branch (except in a main-only repo, which has no integration branch); no push of any branch but `main`, `development` and `hotfix/`, and no deleting `main` or `development`; no squash or rebase merge | instant |
| `ship` | `/ship` | the branch | the same config over the whole range, both stages, then `checks.md` and the review | minutes |

A hook people learn to skip protects nothing, and the time budget is what keeps it on: "A hook
that lints every file takes 30 seconds on a large project and people will start using
--no-verify." Anything slower than the budget runs in `ship` and in CI. And since every hook is
skipped by a flag, `ship` runs the same config again over the range before a merge, so a commit
that went around it is caught there.

## Files

- `pre-commit-config.yaml`: the template. It becomes `.pre-commit-config.yaml` at the repo root.
- `guard-git.py`: the Claude Code guard. It runs from the linked skill, `.claude/skills/ship/hooks/guard-git.py`.

## Document paths

What the `agent-litter` hook enforces, and where each document a repo commits belongs.

**Root, fixed by tooling or ecosystem.** `README.md`, `CLAUDE.md`, `AGENTS.md`, `CHANGELOG.md`,
`CONTRIBUTING.md`, `LICENSE.md`, `SECURITY.md`. Each is read by something that looks for it at the
root and nowhere else: an agent harness, GitHub, a package registry. None of them moves, and
`CLAUDE.md` stays short and holds pointers, not prose.

**`docs/`, the doc paths.** Everything else a human is accountable for, the three canonical files
included: `docs/ARCHITECTURE.md` (`recon`), `docs/CONTEXT.md` (`brainstorm`) and
`docs/MISTAKES.md` (`diagnose`), alongside the repo's own `docs/adr/`, runbooks and schema notes.

**Gitignored, derived.** `.epf3/recon/index.md`, and the `.epf3/<skill>/` ledgers.

No new markdown at the root: the allowlist above is closed, plus whatever markdown a repo already
had at its root when it was onboarded (`../setup-skills/SKILL.md`, Onboard step 5, Root
documents). Anything else goes under `docs/`, or it is a ledger, a report or a ticket and is not
committed at all. There is one path per canonical file and never two, so no skill looks in two
places: a repo that carried one of the three at its root has it moved by Onboard, step 4.

## Install

`setup-skills` does all of it; this section is the reference it points at.

prek, once per machine (setup's Install installs it with uv, pipx or pip when it is missing;
this is the fallback). One binary; no
Python or Node needed:

```bash
gh release download -R j178/prek -p 'prek-x86_64-unknown-linux-gnu.tar.gz' -p '*.tar.gz.sha256' -D /tmp/prek
(cd /tmp/prek && sha256sum -c prek-x86_64-unknown-linux-gnu.tar.gz.sha256 && tar xzf prek-*.tar.gz)
install -m 755 "$(find /tmp/prek -name prek -type f)" ~/.local/bin/prek
# alternatives: uv tool install prek | npm i -D @j178/prek | pipx install prek
```

The config, once per repo (setup's Onboard, step 5). It lands on a ticket branch in
its own commit, `chore(hooks): add the commit gate`, with the ticket's trailer:

```bash
cp <skills>/ship/hooks/pre-commit-config.yaml .pre-commit-config.yaml   # then adapt, below
prek run --all-files   # must pass before the config is committed
```

The hooks, once per clone (setup's Install): `prek install --hook-type pre-commit
--hook-type commit-msg --hook-type pre-push`. Worktrees share `.git/hooks`, so one install covers
every worktree of a clone.

The guard, once per clone (setup's Install): a `PreToolUse` entry in
`.claude/settings.local.json` that runs `.claude/skills/setup-skills/hooks/guards.py`, which runs
`ship/hooks/guard-git.py` on `Bash`, so it runs from
the skills checkout and no tracked file changes. Settings-file hooks fire inside subagents, so
dispatched workers are covered. Check it:

```bash
echo '{"tool_name":"Bash","cwd":".","tool_input":{"command":"git commit -m x --no-verify"}}' \
  | python3 .claude/skills/ship/hooks/guard-git.py      # prints a deny
```

## Adapt, per repo

### The subject style

Read `git log origin/<integration> --no-merges -50 --format=%s`. Where Conventional Commits are
the majority, the template stands. Where plain imperative sentences are, replace the
`commit-subject` entry with:

```yaml
        entry: '\A(Merge |Revert "|(?=[^\n]{1,72}(\n|\Z))[A-Z][^\n]*[^.\s](\n|\Z))'
```

Capitalised, no trailing period, 72 characters at most, merge and revert subjects allowed.

### Protected branch

`no-commit-to-branch` lists `main` only. `development` takes direct commits. A main-only repo
(`MAIN_ONLY_REPOS` in `hooks/guard-git.py`: epf3-skills, EpichilFire3) has no `no-commit-to-branch`
or `push-to-default` entry at all, because its work lands on `main`.

### Stack hooks, only after a baseline

A lint or format hook goes in only once `prek run <id> --all-files` passes on the integration
branch. Before that it blocks every commit that touches a file with an old finding, and the
author either mixes an unrelated cleanup into a behaviour commit or learns `--no-verify`. The
commit that brings a repo to its baseline is a `style:` commit of its own (`commits.md`, Apart
rule 3), and it belongs to `setup-skills` (`implement` D3 and D34). A repo whose `npm run lint`
and `tsc -b` (or `ruff check`) already pass on the integration branch has its baseline.

Python, with ruff:

```yaml
  - repo: https://github.com/astral-sh/ruff-pre-commit
    rev: v0.16.7
    hooks:
      - id: ruff-check        # no --fix: a hook reports, the author fixes
      - id: ruff-format
        args: [--check]
```

TypeScript, calling the repo's own tools so the versions match CI. Written, not run here: this
machine has no Node.

```yaml
  - repo: local
    hooks:
      - id: eslint
        name: eslint
        entry: npx --no-install eslint --max-warnings=0
        language: system
        files: '\.(ts|tsx|js|jsx|mjs|cjs)$'
      - id: prettier
        name: prettier --check
        entry: npx --no-install prettier --check
        language: system
        files: '\.(ts|tsx|js|jsx|json|css|scss|ya?ml)$'
      - id: tsc
        name: type check
        entry: npx --no-install tsc --noEmit -p tsconfig.json
        language: system
        pass_filenames: false
        files: '\.(ts|tsx)$'
        stages: [pre-push]
```

`tsc` sits at pre-push because it cannot check staged files alone: given file names it ignores
`tsconfig.json`, and a staged-only check misses the files that depend on the change.

Where `tsconfig.json` is a solution file, `"files": []` plus `references` as Vite's template writes
it, the entry is `npx --no-install tsc -b` instead. `--noEmit -p tsconfig.json` there exits 0
without reading a file: in a Vite app it passed a string assigned to a `number` in `src/`, which
`tsc -b` caught along with the same error in a Vite config.

### Projects in a subdirectory

Applies when a repo keeps its app in a subdirectory, such as `frontend/` or `backend/`. The config
stays at the repo root, and each stack hook changes into the project and strips the prefix
from the paths it receives:

```yaml
      - id: eslint
        name: eslint (frontend)
        entry: bash -c 'cd frontend && npx --no-install eslint --max-warnings=0 "${@#frontend/}"' --
        language: system
        files: '^frontend/.*\.(ts|tsx|js|jsx)$'
```

ruff needs no `cd`: it finds `backend/pyproject.toml` from the path, so the ruff block only gains
`files: '^backend/'`. prek's workspace mode, a nested config per project, did not run the nested
config on commit in 0.5.3, and plain pre-commit ignores nested configs, so neither is relied on.

## Per repo

Read the repo, then apply the row that matches; skip the rest.

| The repo has | Stack hooks now | Next |
| --- | --- | --- |
| a TypeScript backend with a lint script and no eslint config | none | eslint, prettier, tsc once a config and the baseline land |
| a TypeScript frontend with an eslint config | eslint, once `prek run eslint --all-files` passes | prettier, tsc |
| a Python backend with no ruff config | none | ruff after a baseline |
| a Vite frontend with a solution `tsconfig.json` | eslint once the baseline holds; check `--all-files` first | `tsc -b` at pre-push |
| an app in a subdirectory | each hook scoped to it (Projects in a subdirectory) | as its stack row |

The subject style follows the history: Conventional where the repo uses it, sentences otherwise
(`commits.md`). Long-lived branches are `main` and `development`, the only ones on origin. Ticket branches are never pushed, so no PR CI runs for a ticket: the hooks and `ship` are the only gates before the merge.

## What the hooks do not do

- **Size.** A property of the branch against its ticket. A per-commit cap only teaches more
  commits. `checks.md`, Size.
- **Reuse, too thin, too built, style beyond lint, the spec.** Judgement: `ship-reviewer`.
- **The full suite.** Minutes. Only a merge into `main` runs it: `devops` Release and a hotfix
  before their merges, and `ship` in a main-only repo. `implement` and `run-tests` run a radius
  run and a wide run.
- **The recon refresh.** Moved to `ship` (`recon`, Refresh).
- **Rewrite files.** No fixers: a whitespace or format fixer reformats the whole of every touched
  file and mixes formatting into behaviour commits.
- **Call a model.** A Claude Code `type: "agent"` hook on `git commit` exists (60-second default
  timeout). It was rejected because it would run on every worker commit, for agents only, seeing
  one commit at a time (research D1).
- **Lint the Jenkinsfile or the workflows.** That needs the controller; `ship` does it when the
  file changes.
- **Pair lockfiles with manifests.** That needs the package manager; `ship`'s deploy readiness
  checks it.

## Tested

2026-09-15, prek 0.5.3 with gitleaks 8.30.1 built by prek itself, git 2.43, in a scratch repo
with a bare origin and two clones. Thirty cases, all as expected once the pre-push range was
fixed:

- **Blocked:** commit on `main`; subject not Conventional; no trailer; subject over 72; trailer
  not in the last paragraph; a GitHub token in a staged file; `.epf3/implement/1.md` staged; `NOTES.md`
  at the root; trailing whitespace in an added line; a 600 kB file; push to the default branch; a
  push carrying a trailerless commit made in another clone; a bad message through `prek run
  --hook-stage commit-msg`; ruff on an unused import; each of the sentence style's failures
  (lowercase with a period, a Conventional subject, over 72); a subdirectory hook finding.
- **Passed:** a Conventional subject with `Refs:`; a cross-repo trailer; `docs/notes.md`; a
  `tsconfig.json` with comments; a git-style revert subject; a merge commit from the target; a push
  of the ticket branch after merging the target in; `prek run --from-ref origin/main --to-ref
  HEAD`; a good message through the commit-msg stage; `--config` from a repo with no config; ruff
  on a clean file; a 69-character sentence subject; a merge subject in the sentence style; a
  subdirectory hook on a clean file.

The first run found one bug, now fixed. The pre-push check walked `PRE_COMMIT_FROM_REF..TO_REF`,
which on a new branch includes the target commits merged in, so it rejected the ticket branch for
a commit already on `main`. It now checks `git rev-list <to> --not --remotes=<remote>`: exactly
what the push adds.

The guard: 27 commands through `guard-git.py`, deny and allow as expected, including `git -C`,
`env SKIP=`, chained commands, `HEAD:main`, `+` refspecs, `-fu`, and an `echo` that merely
mentions a force push.

Later on 2026-09-15, for `diagnose`: the `fixes-trailer` entry, extracted from this file and run
through bash with git 2.43, because prek is not installed on this machine. Twelve messages. It
passed a 12-character and a 40-character SHA with a subject, `unknown (omission)`,
`unknown (not bisectable)`, and a message with no `Fixes:`. It blocked `Fixes: #412`, lower-case
`fixes: #412`, an unknown reason, a 7-character SHA, a SHA with no subject, a cross-repo issue,
and a `Fixes: #12` line in the body rather than the trailers, since GitHub reads the whole message.
The `agent-litter` pattern, run through Python's `re`, blocks `.epf3/diagnose/` ledgers and evidence and
allows `docs/MISTAKES.md`.

Again on 2026-09-20, when the canonical documents moved under `docs/` (Document paths, above).
Only the `agent-litter` allowlist changed, so only that pattern was re-run, through Python's `re`
over twenty paths. It allows `docs/ARCHITECTURE.md`, `docs/CONTEXT.md`, `docs/MISTAKES.md`,
`docs/adr/0001-x.md`, `docs/notes.md`, a nested `packages/api/README.md`, and each root document
still on the list. It now blocks `ARCHITECTURE.md`, `CONTEXT.md` and `MISTAKES.md` at the root,
which is what keeps the three from drifting back, alongside `NOTES.md`, `.epf3/diagnose/1.md`,
`temp/x.md` and `scratch/y.md`. Not re-run under prek: the other hooks did not change.

On 2026-11-07, when ticket branches became local only (`../manage-tickets/github.md`, Branch
flow). The guard: 28 commands through `guard-git.py` in a scratch repo, deny and allow as
expected. Denied: `git push -u origin feat/3-x`, a bare `git push` and `git push origin HEAD` on
a ticket branch, `HEAD:refs/heads/feat/3-x`, the same through `git -C`, `main` and `HEAD:main`,
`--delete development`, `-d main`, `--force` and `+development` to `development`, `--all`, and a
ticket branch in epf3-skills. Allowed: `development` and `HEAD:refs/heads/development`, also
through `git -C`, a tag by name and by `refs/tags/`, `--delete` and `:` deletion of a ticket
branch, `hotfix/9-crash`, `--dry-run`, `-o ci.skip`, an `echo` that mentions a push, and `main`
in epf3-skills. The `push-long-lived-only` entry under prek 0.5.7, against a bare origin, one new
commit per push: it blocked a ticket branch with and without `-u`, and passed `development`, a
tag, `hotfix/5-e` and a branch deletion; `push-to-default` still blocked `HEAD:main`.

## Known gaps

- **A clone without prek commits unchecked.** `ship`'s range run catches it before the merge.
  Nothing on GitHub Free can catch it on the server.
- **The guard parses shell by heuristic.** A commit body line inside a heredoc that reads
  `git push origin main` is denied, a false positive fixed by rewording. A command built at run
  time (`eval`, a script file) is not seen.
- **prek skips pre-push for a ref that adds no commit.** Pushing an existing commit under a new
  branch name (`git push origin feat/3-z:refs/heads/copy` when `feat/3-z` is already on origin)
  ran no hook in prek 0.5.7, so `push-long-lived-only` does not see it. The guard does, for agents.
- **CI does not run the hooks.** A Jenkins stage running `prek run --from-ref` over the merge is
  `devops` Author's work, once a repo has the config.
