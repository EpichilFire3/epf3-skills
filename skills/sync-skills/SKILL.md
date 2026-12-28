---
name: sync-skills
description: "Pull the epf3-skills checkout and bring this machine in line with what the pull changed, then reinstall every installed epf3 tool whose folder changed. Reads the new commits and their diff, then decides: re-run setup for the installed repos when skills, agents, hooks or plugins changed (or when installs are copies), flag repos whose committed onboarding (CLAUDE.md block, commit gate config) fell behind, and tell the user what changed in how they work. Moves the repo it runs in from the old top-level working folders to the working root, once, through the migration. Never discards local edits in the checkout. Use when the user types /sync-skills."
disable-model-invocation: true
---

# Sync skills

`/sync-skills` pulls the `epf3-skills` checkout and does whatever the pull calls for on
this machine. With links, a pull already updates every skill's text in every installed repo; what
it does not do is link a new skill, drop a deleted one, rewrite hook entries, change plugins, or
refresh copies. The agent reads what changed and does those, and names what only the user can
do.

| Command | Does |
| --- | --- |
| `/sync-skills` | Pull, then act on what changed |
| `/sync-skills check` | Fetch and report what a pull would bring and what it would do, tools included; change nothing |

It asks nothing, except where a step says so (step 4a asks once).

## 1. Find the checkout

The skill is linked into this repo from the checkout, so the checkout is two levels above this
file's real path:

```bash
S=$(cd "$(dirname "$(readlink -f <this skill's directory>/SKILL.md)")/../.." && pwd)
git -C "$S" remote get-url origin
git -C "$S" branch --show-current
git -C "$S" rev-parse --abbrev-ref @{u}
```

No origin, or no upstream for the current branch: report that there is nothing to pull, skip
the pull, go to step 4 with no diff, and still run step 5 (Tools).

## 2. Pull

```bash
OLD=$(git -C "$S" rev-parse HEAD)
git -C "$S" fetch origin
git -C "$S" log --oneline HEAD..@{u}
```

`check` stops here and goes to step 3 with `@{u}` in place of `NEW`, reading only.

- **Nothing new:** skip to step 4 with no diff; an earlier pull may never have been followed by
  setup.
- **Not on the default branch** (`gh repo view <origin> --json defaultBranchRef`): the skills
  are being worked on here. Do not switch branches. Pull the current branch if it tracks one,
  and report how far it is behind the default branch.
- **Pull:** `git -C "$S" pull --ff-only`. Local edits that the pull does not touch come through
  untouched.
- **It refuses** (local edits in files the pull changes, or local commits that diverged): never
  stash, reset, discard or force. Report the files and the commits on each side, and say what the
  user can choose: commit them on a branch, or drop them. Then stop, and say in the report that the
  tool step did not run: the checkout needs the user's attention first.

`NEW=$(git -C "$S" rev-parse HEAD)`.

## 3. Read what changed

```bash
git -C "$S" log --format='%h %s%n%b' "$OLD..$NEW"
git -C "$S" diff --name-status -M "$OLD" "$NEW"
```

Read the commit messages in full, and the diff of every file in the table below that changed.
Decide from what the diff does, not from the file name alone:

| Changed | Means | Action |
| --- | --- | --- |
| `skills/<x>/` or `agents/<x>.md` added, removed or renamed | a link to add or a stale one to drop | setup |
| text inside an existing skill or agent | already live through the links | none; copies: setup |
| `skills/setup-skills/setup.py` | hook entries, plugins or the `.gitignore` region may differ | setup |
| a file under `skills/vibe/` | the user-level `/vibe` and `/setup-skills` are written from it | setup |
| the `gitignore` fences in `skills/setup-skills/SKILL.md` | the region template changed, so every installed region is behind | setup |
| hook scripts (`skills/*/hooks/*.py`, `agents/*.md` frontmatter hooks) | live through the links, unless the change adds a hook event | setup when a hook event or matcher is new; else none |
| the `CLAUDE.md` block in `skills/setup-skills/SKILL.md`, or `skills/ship/hooks/pre-commit-config.yaml` | every onboarded repo's committed copy is now behind | onboard drift, step 6 |
| `skills/sync-skills/migrate.py` | the migration changed; it runs every sync anyway | step 4a |
| `README.md`, `.epf3/research/` | documentation | none |
| anything else | unknown | read it and decide; say what you decided and why |

Also note, for the report, every change in how the user works: a command added, renamed or
removed, a new gate or question, a new prerequisite, a new environment variable, a lane moved.
Commit bodies usually say; the diff of the skill's description and command table always does.

In `check`, stop after this step and report what steps 4 to 6 would do; run the migration (step 4a) with
`--check`, the tool step (step 5) in its `check` form, and the xdist note step (step 7), which `check` includes.

## 4. Re-run setup

When step 3 calls for setup, or when any repo's install is copies (`"mode": "copy"` in its
`.git/epf3-install.json`). When unsure, run it: it is idempotent, and its one tracked change is
the `.gitignore` region, which it leaves uncommitted and names in a `YOURS` line.

The repos installed from this checkout are the sibling repos whose install record points here:

```bash
python3 - "$S" <<'EOF'
import json, os, subprocess, sys
root = os.path.realpath(sys.argv[1])
parent = os.path.dirname(root)
for d in sorted(os.listdir(parent)):
    r = os.path.join(parent, d)
    if os.path.realpath(r) == root or not os.path.exists(os.path.join(r, ".git")):
        continue
    common = subprocess.run(["git", "-C", r, "rev-parse", "--path-format=absolute", "--git-common-dir"],
                            capture_output=True, text=True).stdout.strip()
    rec = os.path.join(common, "epf3-install.json")
    if common and os.path.exists(rec) and os.path.realpath(json.load(open(rec)).get("skills_root", "")) == root:
        print(r)
EOF
```

A repo installed by path from outside that folder is not listed; add it by hand. Then:

```bash
python3 "$S/skills/setup-skills/setup.py" <repo> ...
```

With no installed repos listed, run it from `$S` with no arguments, which installs into the
sibling repos with the same GitHub owner. On Windows without `python3`, use `python`.

Read its output: `PROBLEM` lines are failures to report, `YOURS` lines are the user's to do, each
with its reason, `CLASH` lines are the repo's own skill or agent shadowing ours. A new skill that
clashes is not installed in that repo; say so. An `ASK` line is not asked here, since a sync does
not ask: report under Yours that the browser is not connected and that `/setup-tools browser`
connects it.

## 4a. Migrate this repo

Every run, after step 4, in the repo this session is in and in no other: step 4 reaches every
installed repo, but moving folders under a session in another repo is the machine-wide cutover
this design rejected, so each repo migrates when sync runs there. `check` runs the same command
with `--check`, which changes nothing.

```bash
python3 "$S/skills/sync-skills/migrate.py" "$(git rev-parse --show-toplevel)"      # check: add --check
```

It moves each old top-level working folder's files under the working root `.epf3/`, rewrites the
old paths in them and in the repo's `CLAUDE.md` agent workflow block and pre-commit agent-litter
entry, replaces the old exclude and `.gitignore` blocks with Install's region, removes the merged
clean `worktree-agent-*` worktrees and their branches, and commits its tracked changes on the
integration branch in at most three commits under one ticket it files, or in none when nothing
tracked changed. A repo already migrated gets one line saying so and nothing changes. By its exit:

- **0:** show its lines under Done. A `CLASH` line goes under Yours: the folder named stayed where
  it was, nothing was overwritten, and the user resolves the clash by hand and runs `/sync-skills`
  again; the session brief keeps its GAPS line until then. An `agent branch left` line goes under
  Yours too.
- **1:** a `BLOCKED` line names what is in flight, or what else must be put right, and nothing was
  moved. Under Problems, with its words about `/recover drop`. Never clear a run ledger or a
  journal by hand, and never retry the migration around a blocker: it has no override.
- **4:** it listed open tickets whose spec path names an old folder, and changed nothing. Ask the
  user once, naming those tickets, whether to rewrite their `Spec:`, `Supersedes:` and `Covers`
  paths. On yes, run the same command again with `--confirm`. On no, change nothing and say under
  Yours that the migration is waiting: run `/sync-skills` again once the tickets may be edited.

## 5. Tools

Always, after step 4 and whatever it reported (a `PROBLEM` there does not stop it), even when the
pull brought nothing: work merged on the checkout never arrives through a pull. Not after a refused
pull. One program decides, the same one `/setup-tools` runs:

```bash
python3 "$S/skills/setup-tools/tools.py" sync          # in check: sync check
```

It compares each installed tool's tool stamp with the tree hash of `tools/<tool>` at the checkout's
HEAD and reinstalls a tool that differs or has no stamp, without asking. It never installs a tool
that is not installed, names each tool new to this machine once, and in `check` changes nothing
and names no new tool. It skips reinstalls off the default branch, says so when there is no main
checkout, and names an installed tool whose folder left the repo. Show its output as it is,
installer output of a failed reinstall included; the other tools are still processed. A failure goes
under Problems. After a reinstall of wsl-notify it asks for a VS Code window reload; pass that on
under Yours.

## 6. Onboard drift

Only when step 3 found a change to an onboard block or the commit gate config. For each installed
repo, compare what it has committed on `origin/development` with the new version:

- the `## Agent workflow` block in `CLAUDE.md` against the block in `skills/setup-skills/SKILL.md`, where the optional `Wide-run command:`, `Always-run tests:` and `Preview command:` lines (commented out in the template) are not drift whether the repo's block carries them, filled in or not, or lacks them;
- `.pre-commit-config.yaml` against `skills/ship/hooks/pre-commit-config.yaml`, ignoring what
  Onboard adapts per repo (subject style, the branch list, the root document allowlist).

A repo that differs is behind. That is a commit through a ticket and `/ship`,
which is `/setup-skills onboard`, typed by the user in a session in that repo. Name the repo
and the command, and list what differs. Do not commit it from here.

## 7. The xdist note

Every run, `check` included, for each installed repo that uses pytest, whether or not step 4 ran.
Run the xdist check of `../implement-tests/profiles/python-pytest.md`, Commands, against that repo's
full command. When it reads not available, the report carries one line under Yours:
`<repo>: pytest-xdist not found; adding it as a dev dependency lets the full run go parallel`.
Nothing is changed in the repo and no record is kept, so the line returns on every sync while xdist
is missing. A repo with xdist, or a stack other than pytest, gets no line.

## 8. Report

```
epf3-skills  <OLD short> -> <NEW short>, <n> commits   (or: up to date)

What changed for you
- <one line per change in how the user works; "nothing" when there is none>

Done
- setup re-run in <repos>: <new skills linked, stale removed, plugins changed, or "no change">
- migration in <this repo>: <folders moved, tickets edited, the ticket filed and its commits, or "already migrated">
- tools: <each reinstalled, each that would be reinstalled in check, each new to this machine, or "none out of date">
- <or: setup not needed, and why>

Yours
- <each YOURS line from setup, with its reason>
- migration: <each CLASH to resolve by hand, each agent branch left, or the tickets it is waiting on>, then run /sync-skills again
- open a new Claude session in each repo: the current one keeps the skills, agents and hooks it
  loaded at start           (only when something was installed, removed or re-hooked)
- /setup-skills onboard in <repo>: <what differs>
- <repo>: pytest-xdist not found; adding it as a dev dependency lets the full run go parallel
- reload VS Code windows (only after wsl-notify was reinstalled)

Problems
- <BLOCKED lines of the migration, with its words about /recover drop; PROBLEM lines, a failed tool reinstall with the installer's output, an installed tool whose folder
  is gone, tool reinstalls skipped, a refused pull and "the tool step did not run", anything that
  stopped the run>
```

Leave out an empty section.

## Rules

- **Never lose local work in the checkout.** Fast-forward only; no stash, reset, checkout of
  another branch, or force.
- **Never commit to a product repo from here,** except the migration's own commits (step 4a), which
  go under one ticket in the repo this session is in. Drift in committed files goes through
  `/setup-skills onboard`.
- **Setup is the only installer.** Every change to an installed repo goes through `setup.py`,
  never a hand-made link or a hand edit to `settings.local.json`.
- **Plain ASCII.** No emoji, no em dashes, no curly quotes.
