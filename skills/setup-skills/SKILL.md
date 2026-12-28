---
name: setup-skills
description: "Install the epf3 skills, agents and hooks into epf3 repos on this machine, or onboard a repo once. Install runs setup.py beside this file: it detects everything (repos, symlink support, python, prek, gh, folder trust, dependency directories, whether the repo ships a UI, clashes, contradicting repo rules), links everything into each repo's .claude/, installs the repo's plugins at local scope (a language server plugin per language the code is in, frontend-design plus the Chrome DevTools and Playwright MCP plugins in a UI repo, superpowers and mattpocock-skills removed, context7 and claude-mem retired at local scope), builds trail-code from an audited source commit and wires its MCP server and a post-commit and post-merge map rebuild, writes one marked region into .gitignore (left uncommitted, and the only tracked file it changes). Onboard commits what every clone needs, through a ticket and /ship: the development branch, the CLAUDE.md block, the .gitignore region Install wrote, the commit gate config adapted to the repo, contradicting rules removed, the first recon map. Use when setting up a machine, after a pull adds a skill or agent, or when a repo was never onboarded."
disable-model-invocation: true
---

# Setup skills

The skills, agents and hooks live only in `epf3-skills`. Clone it once and install; a
`git pull` there updates every repo installed into. Nothing is copied into a product repo's
history.

| Command | Does |
| --- | --- |
| `/setup-skills` | Install into the repo this session is in; from a session in `epf3-skills`, into every sibling repo with the same GitHub owner |
| `/setup-skills <repo> ...` | Install into these repos |
| `/setup-skills vibe [<repo>]` | Install the vibe setup into a project (Vibe mode, below) |
| `/setup-skills check [<repo> ...]` | Report what Install would do; change nothing |
| `/setup-skills remove [<repo> ...]` | Undo Install exactly |
| `/setup-skills onboard` | Onboard the repo this session is in |

## Install

Run the script beside this file, with the arguments given (`check` is `--check`, `remove` is
`--remove`, `vibe` is `--vibe`), and show its output:

```bash
python3 <this skill's directory>/setup.py [--check | --remove | --vibe] [<repo> ...]
```

On Windows without `python3`, use `python`. Without Claude Code at all, run the same
command from a terminal in the `epf3-skills` clone:
`python3 skills/setup-skills/setup.py`.

What the script detects, so nobody configures it:

| Detected | How | Then |
| --- | --- | --- |
| Which repos | the current repo; else sibling repos whose `origin` owner matches `epf3-skills`' | installs into each. A checkout with no GitHub origin matches nothing, and the run stops and asks for paths. A path that is not the top of a git checkout with a GitHub origin is skipped, with exit 1 |
| Symlink support | a probe link in a temp directory | links; copies when the machine cannot link, and the session brief says when copies fall behind the checkout |
| Python | `python3`, then `python`, version 3.9 or later | the hook commands name it |
| prek | on the PATH | installs it with `uv`, `pipx` or `pip --user` when missing; runs `prek install` in a repo that has a commit gate config |
| gh | on the PATH, 2.94 or later, `gh auth status` | a `YOURS` line when missing or logged out |
| Folder trust | `~/.claude.json`, the repo's exact path | a `YOURS` line when untrusted: Claude Code skips the agents' guard hooks until the trust prompt is accepted |
| Dependency directories | `node_modules`, `.venv`, and under `frontend/` or `backend/` | `worktree.symlinkDirectories`, unless the repo already sets it |
| Whether the repo ships a UI | tracked paths only, none under a test folder (`tests`, `test`, `__tests__`): a `package.json` naming a frontend framework, then `.tsx .jsx .vue .svelte .astro`, then `.html` beside a stylesheet | adds the three design plugins and Chromium for the visual audit; `EPF3_FRONTEND=1` or `0` overrides the detection |
| The languages the code is in | tracked paths outside `node_modules/`, `vendor/` and `third_party/`, at least 3 files of the language | one language server plugin each (Language servers, below), and a `YOURS` line for a server binary not on the PATH |
| Node.js | `node` 20 or later and `npm` on the PATH | builds trail-code (trail-code, below); a `YOURS` line when missing, and the repos get no trail wiring |
| Plugins already enabled | `enabledPlugins` in the repo's `.claude/settings.local.json`, the repo's `.claude/settings.json`, and the user's `settings.json` (`~/.claude/settings.json`, or directly in `CLAUDE_CONFIG_DIR` when that is set) | installs only what is missing, so a second run costs nothing |
| trail wiring already there | the repo's local-scope `mcpServers` in `~/.claude.json`, the `post-commit` and `post-merge` hooks, the map folder | adds what is missing, replaces what is ours and out of date, reports a `trail` server or a hook that is not ours as a clash and leaves it |
| Clashes | a skill or agent of the same name the repo already has | leaves the repo's own in place and reports it |
| Stale installs | the install record against the current skills | removes what a pull deleted |
| Repo rules that contradict the pipeline | tracked `.claude/` files, `CLAUDE.md`, `AGENTS.md` | reported as Onboard items, never edited |
| Onboard state | `origin/development`, the `CLAUDE.md` block, `.pre-commit-config.yaml`, `docs/ARCHITECTURE.md` | reported as Onboard items |

What it writes, all untracked except the `.gitignore` region:

- `.claude/skills/<name>` and `.claude/agents/<name>.md`, links into the checkout (or copies).
- Hooks in `.claude/settings.local.json`: `SessionStart` runs `hooks/session-brief.py` beside
  this file twice, for the rules text and, with `--runs`, the runs text, each its own hook output,
  and `PreToolUse` runs one process, `hooks/guards.py`, which runs the guards of the tool:
  `ship/hooks/guard-git.py` and, advisory only, `hooks/suite-advice.py` on `Bash`,
  `hooks/guard-dispatch.py` on `Agent` (which refuses `isolation: worktree`), `hooks/guard-limits.py` on `Agent` and `Workflow`,
  `clean-room/hooks/guard-quarantine.py` on the file, shell and web tools, the dispatch journal on
  `Agent` and `SubagentHandback`, and, by `agent_type`, the `implementer`, `test-author` and `ui-tester` guards. `hooks/edit-counter.py`, advisory only, runs on `UserPromptSubmit` and `PostToolUse` (`Agent`, `Task`, `Workflow`, `Edit`, `Write`, `NotebookEdit`). `hooks/typed-commands.py`, advisory only, runs on `UserPromptSubmit` and names the slash commands typed on a message's later lines. `hooks/context-nudge.py`, advisory only, runs on `Stop`. The dispatch journal, `recover/hooks/journal.py`, runs on `SessionStart`,
  `SubagentStart`, `SubagentStop`, `UserPromptSubmit`, `PreToolUse` (`Agent`, `SubagentHandback`) and `PostToolUse`
  (`Agent`, `Workflow`); it writes `.epf3/dispatch/` for `/pause` and `/recover`, and on `UserPromptSubmit` tells the user of an old process's undelivered report. The `Stop` hooks of `test-author` and `debugger` stay in their frontmatter and
  run their scripts from the linked skills; they need nothing here.
- `skillOverrides` in that same `.claude/settings.local.json`: `ship-local` and `steward` set to
  `off`, so epf3's `/ship` replaces Claude Code's bundled `/ship` and `/steward` (the bundled one
  takes the name of a skill of yours otherwise). Merged with what is there: an entry already
  present is left as it is, and `--remove` drops the two `off` entries. The session brief names a
  repo that lacks either as a gap.
- `"disableBundledSkills": true` in that same file, because switched off the bundled `/ship` still
  holds the name and epf3's `/ship` never loads. It turns off every skill bundled with Claude Code;
  none is used by epf3. A value already there (`false` included) is kept, `--remove` drops it only
  when setup added it, and the session brief names a repo that lacks it as a gap.
- A link `~/.local/bin/epf3-slot` to `epf3-slot.py` beside this file, so `epf3-slot -- <command>` and `epf3-slot --status` run from any
  repo and worktree. Machine-wide, not per repo, and kept by `--remove`.
- `enabledPlugins` in that same `.claude/settings.local.json`, through
  `claude plugin install -s local`. Local scope is the repo's own: `project` scope would write the
  tracked `.claude/settings.json`, and `user` scope would reach every repo on the machine.
- A `trail` MCP server at local scope, through `claude mcp add-json -s local`. Claude Code keeps
  local-scope servers in `~/.claude.json` under the repo's path: neither tracked nor machine-wide.
- `.git/hooks/post-commit` and `post-merge` (or the ones under `core.hooksPath`), which rebuild the
  trail map in the background after each commit or merge, and the first map, in `.trail/cache/` or `graft/`.
- A marked region in `.gitignore` hiding all of it plus the working root, the worktree root, the trail
  map and `.trail/` learnings (The `.gitignore` region, below). It is the one tracked file Install
  changes, and the edit is left uncommitted. Nothing goes into `.git/info/exclude`.
- `.git/epf3-install.json`, the record `--remove` and the brief read, and that the `trail` skill
  reads `trail_cli` from.

Once per machine, outside every repo: the trail-code build, in `~/.cache/epf3/trail-code`
(`$XDG_CACHE_HOME` when set; `%LOCALAPPDATA%\epf3\trail-code` on Windows), and, when a repo ships a
UI, Chromium for the visual audit in Playwright's shared browser cache (`~/.cache/ms-playwright`; Chromium for the audit, below).

It verifies before it reports: no tracked file changed and `git status` shows no new line, bar
`.gitignore`, whose region edit is Install's own and is named in the output. A failure there is a
`PROBLEM` line and a non-zero exit.

### The `.gitignore` region

Install writes one marked region into the repo's `.gitignore` and rewrites it in place on every
run, so a repo whose region lacks a line the template has gets that line and nothing is appended
twice. The region runs from `# >>> epf3 ignore list (setup-skills; generated, rewritten on every run)`
to `# <<< epf3 ignore list`, and is added at the end of the file when there is none. Lines outside
it are never changed. The blocks below are the template, the one copy: `setup.py` reads these
fences. The cache blocks go in only where the stack calls for them, as the text after each says.

```gitignore
# epf3 working files
.epf3/
.worktrees/
.trail/
graft/
.claude/*
!.claude/settings.json
!.claude/rules/

# temp files
tmp/
temp/
*.tmp
*.swp
*.swo
*~
nohup.out
```

`.epf3/` is the working root: every skill's working folder sits under it, so a skill added later
adds no ignore line. `.worktrees/` is the worktree root, kept apart from it. `.claude/` holds Install's links and `settings.local.json`; the two negations keep what a repo
may commit there, its shared `settings.json` and its rules. `.trail/` and `graft/` are the trail
map. The temp block keeps scratch folders, editor swap files and `nohup` output out of every commit.

A repo with Python in it (`pyproject.toml`, `requirements.txt`, or any tracked `*.py`) also
gets this block, because every test run and every `python3 -m` writes bytecode caches beside
the source, pytest, ruff, mypy and coverage write theirs at the root, `uv sync` makes `.venv/`,
and an unignored cache fails the clean-tree checks in `implement`, `run-tests` and `ship`:

```gitignore
# python caches
__pycache__/
*.py[cod]
.venv/
.pytest_cache/
.hypothesis/
.ruff_cache/
.mypy_cache/
.coverage
htmlcov/
*.egg-info/
```

A repo with TypeScript or Node in it (`package.json`, `tsconfig.json`, or any tracked `*.ts` or
`*.tsx`) gets this block, for the same reason: installs, incremental builds, lint runs and
coverage runs write beside the source:

```gitignore
# node caches
node_modules/
coverage/
*.tsbuildinfo
.eslintcache
```

Build output (`dist/`, `build/`) is left to the repo: some commit it.

Install never commits. The run names `.gitignore` under `YOURS` as the file to commit, and the
edit is an ordinary uncommitted change to every other check (`one-shot`'s clean-tree preflight,
`/ship`'s clean-tree check). A region with a start line and no end line is left as it is and
reported as a `PROBLEM`: its extent is unknown, and a guess would change the repo's own lines.
`--remove` removes the region the same way, leaves every other line in place and the edit
uncommitted, and deletes a `.gitignore` that Install created and nothing else is in. Install never
writes `.git/info/exclude`; an exclude block an earlier install wrote stays there until `--remove`
takes it out.

### Plugins

A repo that ships a UI gets three plugins. All of it is local scope, so a repo carries its own
set and nothing is decided for the machine.

| Plugin | Where | Why |
| --- | --- | --- |
| `frontend-design@claude-plugins-official` | repos that ship a UI | makes generated UI commit to a design rather than defaulting to the same gradient |
| `chrome-devtools-mcp@claude-plugins-official` | repos that ship a UI, unless the `browser` tool is installed | a real browser to inspect: the console, the network, a rendered page |
| `playwright@claude-plugins-official` | repos that ship a UI | drives that browser, so `run-tests` and `diagnose` can see what a change did |

`claude-mem`, which earlier runs installed, is retired at local scope, and its `thedotmack`
marketplace declaration goes with it. Its stored memories in `~/.claude-mem` are left alone.

Two are removed wherever they are found, because each is a second pipeline competing with this
one. `superpowers` brings its own brainstorming, subagent dispatch and review loop, which is what
the agents here already are; `mattpocock-skills` brings its own spec and ticket flow, which is
what `manage-tickets` and `spec` already are. Running both means two sets of instructions
disagreeing inside one session.

- Local scope: removed.
- User scope: removed too, and the line says so. It is your machine-wide setting, but it
  loads in every repo, so leaving it there would defeat the removal in all of them.
- The repo's tracked `.claude/settings.json`: reported as an Onboard item and left alone. It
  is committed, and Install edits no tracked file outside its `.gitignore` region.

`context7` is retired: earlier runs installed it everywhere, but its MCP server kept asking to be
logged in, and every skill that uses it falls back to the docs site. It is uninstalled at local
scope, where those runs put it, and left alone at user scope and in a tracked settings file.

A second run installs nothing: the script reads `enabledPlugins` first and acts only on what is
missing. `--remove` uninstalls exactly what it installed and takes the marketplace declaration
back out. It does not put `superpowers` back; nobody asked for that undo.

While the `browser` tool is installed (The Windows browser, below), `chrome-devtools-mcp` is a
second copy of the server it registers: Install does not add it, and removes it at local scope.
The user's own user-scope or tracked setting is left alone.

### The Windows browser

The run prints one `browser` line, read from the tool's data folder and the platform alone:
`connected (<browser>)`, `declined`, `not available here` or `not connected`. Only the last one,
outside `remove`, adds an `ASK` line.

On `ASK`, after Install and never for `check`: ask the user once whether to connect their Windows
browser, saying plainly that every session on this machine will be able to act in the browser they
are signed in to. `<checkout>` is the path on the run's first line.

- Yes: `python3 <this skill's directory>/../setup-tools/tools.py browser`, and show its output.
- No: `python3 <checkout>/tools/browser/install.py --decline`.
- No answer: connect nothing and record nothing.

### Chromium for the visual audit

When any repo of the run ships a UI (the detection above), Install makes sure Chromium for the
audit's pinned Playwright is present, once for the machine: Playwright keeps its browsers in one
shared cache (`~/.cache/ms-playwright`, `PLAYWRIGHT_BROWSERS_PATH` when set). The pin is the
`PLAYWRIGHT` constant of `../ship/visual-audit.py`, the one place that names it. Install asks
`uv run --no-project --with <pin> python -m playwright install --dry-run chromium` where each
download belongs, and downloads (`... install chromium`) only when one of them lacks its
`INSTALLATION_COMPLETE` marker, so a second run, or a second repo, costs nothing. `--check` never
downloads. Without `uv` on the PATH there is a `YOURS` line and the audit has no browser. Nothing is
added to any repo.

### Language servers

Claude Code's `LSP` tool stays inactive until a code intelligence plugin for the language is
installed. With one, Claude gets definitions, references, implementations, call hierarchies and
workspace symbol search from the compiler's view of the code, plus the type errors its own edits
introduce, without running a build. It is live, so it is never stale.

| Language (tracked files) | Plugin | Server binary |
| --- | --- | --- |
| Python (`.py .pyi`) | `pyright-lsp` | `pyright-langserver` |
| TypeScript and JavaScript (`.ts .tsx .mts .cts .js .jsx .mjs .cjs`) | `typescript-lsp` | `typescript-language-server` |
| Go | `gopls-lsp` | `gopls` |
| Rust | `rust-analyzer-lsp` | `rust-analyzer` |
| Java | `jdtls-lsp` | `jdtls` |
| Kotlin | `kotlin-lsp` | `kotlin-lsp` |
| C and C++ | `clangd-lsp` | `clangd` |
| C# | `csharp-lsp` | `csharp-ls` |
| PHP | `php-lsp` | `intelephense` |
| Ruby | `ruby-lsp` | `ruby-lsp` |
| Swift | `swift-lsp` | `sourcekit-lsp` |
| Lua | `lua-lsp` | `lua-language-server` |

All from `claude-plugins-official`, at local scope like the rest. The plugin only names the
server; the binary is the machine's, and the script installs no system packages, so a missing
one is a `YOURS` line with the install command. A language needs 3 tracked files, so a lone
`eslint.config.js` does not make a Python repo a JavaScript one. Language servers do not start
in cloud sessions.

### trail-code

A prebuilt call graph of the repo, served over MCP: callers and callees to any depth in one call,
a file's API without its bodies, the repo's hubs. The `trail` skill says when to reach for it
instead of `LSP` or `Grep`. Setup wires two things and nothing else of what `trail init` would:

- **The MCP server** (`node <build>/dist/bin/trail.js mcp`), with `GRAFT_NO_REFRESH=1`: a query
  never rebuilds the map, so the map describes the last commit.
- **The `post-commit` and `post-merge` hooks**, which run `trail build` in the background so the
  commit never waits. A merge runs only `post-merge`, and ticket branches land by merge. Structural only, never `--deep`. Install builds the first map so a session has one
  before the first commit.

Not wired, on purpose: `trail init`'s hooks on every prompt and tool call, the statusline, the
learned-skills offers, the teammate branch checks, the `--deep` and `blast --name` LLM passes, and
the Trail cloud workspace. A learning is written by hand with `trail note` and stays local.

Nothing leaves the machine, by construction rather than by setting:

- **Built from source, never from npm.** The PostHog key that lets trail-code send usage events is
  stamped in only when its maintainers publish to npm, and the published package's postinstall
  step sends an install event at once. The source holds an empty key, so this build has none to
  send with. `trail_ready` refuses a build whose key is not empty.
- **No install scripts.** `npm ci --ignore-scripts`, then `npm run build`. A grammar without a
  prebuilt binary falls back to its WASM parser, so no compiler is needed either.
- **`DO_NOT_TRACK=1` and an empty `GRAFT_POSTHOG_KEY`** on every process setup starts, which also
  turns off the daily npm registry version check.
- **`GRAFT_NO_GITIGNORE=1` and `GRAFT_NO_IGNORE=1`**, so trail-code never writes the tracked
  `.gitignore` or an untracked `.ignore`; the `.gitignore` region hides the map instead.

`TRAIL_COMMIT` pins the commit whose network paths were read: telemetry, the Trail cloud
(`team.trailhq.com`, only after `init --connect`), the LLM providers (only `--deep` and
`blast --name`), GitHub (only `init`'s review mining and the PR app). Moving it to a newer commit
means the same read first.

`--remove` takes the MCP server and the hook back out and deletes the map. Learnings in
`.trail/learnings/` stay, and the line says so: they are yours, and without the region git
status shows them.

### After it runs

The `YOURS` lines are what only you can do, each with its reason: accepting the trust prompt
in a repo, installing or logging in to `gh`, putting prek on the PATH, installing a language
server binary or Node.js. Say each one plainly and do nothing else about them. Everything else in
the output is done or is an Onboard item.

## Vibe mode

A setup for a project the user wants to code in freely, chosen with `/setup-skills vibe`. It
installs `brainstorm`, `research`, `experiment`, `wizard`, `wait-what`, `browser`, `unslop` and
`whats-left`, with the `Explore` and `experimenter` agents, links and `.gitignore` region as above.
No plugin, no trail wiring, no hook that enforces or nudges, and no GitHub origin is needed.

- **The rules, as advice.** Two `SessionStart` hooks put `../implement/profiles/core.md` and
  `../implement/profiles/frontend-visual.md` into each session.
- **Two hard stops, as git hooks** (`pre-commit`, `pre-merge-commit`, `pre-push`, running
  `../vibe/vibe.py`), so they hold in a terminal too: a commit that holds a secret, and a force-push
  over `main`, or over the default branch in a repo that has no `main`; deleting that branch is
  refused too. The scanner is the commit gate's gitleaks, run through prek; when it is missing or
  broken the commit goes through and says it was not scanned.
- **Where the hooks sit.** In `.git/epf3-hooks`, named as the repo's own `core.hooksPath`. That
  folder runs the stops and then every hook the project had, in `.git/hooks` or in the folder
  `core.hooksPath` named before, so no project file changes. The value from before is recorded and
  put back by `--remove` and on moving up. A tool that resets `core.hooksPath` (husky does on
  install) turns the stops off: the next session says so, and `/setup-skills vibe` turns them on.
- `epf3-slot` is linked as above; the `experimenter` agent runs through it.
- **A project with the full setup has no vibe mode.** `vibe` changes nothing there; name `minidiff`.
- **Moving up.** A plain `/setup-skills` run inside a vibe project installs the full setup and takes the vibe
  hooks out. When its output says `moved up`, run Onboard straight after: it adds the commit
  gate and writes the map. Earlier commits are neither rewritten nor checked. The full setup
  needs a GitHub origin; without one the project stays on vibe. A run from outside
  the project, a sweep or `/sync-skills` naming it, refreshes it and leaves it on vibe.

Every run also writes two commands into the user's skills folder (`~/.claude/skills`, or under
`CLAUDE_CONFIG_DIR`), so they can be typed in a project with no epf3 files: `/setup-skills`, and
`/vibe`, which gives one session of a project with no epf3 setup the same advice and hard stops
and leaves nothing in the project. `--remove` keeps both: they are the machine's, not the repo's.

## Onboard

Once per repo. It commits, so it goes the way every change goes:
`manage-tickets` file a standalone ticket, a `chore/<n>-onboard-skills` branch from
`development`, one commit per step below per `../ship/commits.md`, then `/ship`. Install must be
done in this checkout first, and `python3 <this skill's directory>/setup.py --check .` lists what
is missing. Skip every step it does not list, except step 3, which runs when Install left
`.gitignore` uncommitted, and step 8, which `--check` never lists and which runs in every pytest repo. Detect, never ask, except where a step says so.

1. **`development` on the remote.** Missing: find the default branch with
   `gh repo view --json defaultBranchRef --jq .defaultBranchRef.name`. Creating a long-lived branch
   is a push to the remote, so ask once, then `git push origin origin/<default>:refs/heads/development`.
   Every integration branch is `development` (`../manage-tickets/github.md`).
2. **`CLAUDE.md`.** Create it or append this block, and nothing else:

   ```markdown
   ## Agent workflow

   This repo uses the epf3 skills. Install them once per clone: clone epf3-skills
   next to this repo and run `python3 skills/setup-skills/setup.py` there. The session brief
   lists the lanes; start work through them.

   - Codebase map: docs/ARCHITECTURE.md (committed) and .epf3/recon/index.md (derived). Ask Explore where
     things live; it reads the map first.
   - Recurring bug classes and what prevents them: docs/MISTAKES.md. Read the entries whose Where matches the files you are changing.
   - Integration branch: development. Only main is protected: nothing is committed on main directly.
   - When compacting, keep the run's slug, its ledger paths and the pending question; the ledgers hold the rest.
   <!-- Optional. Uncomment and fill in only when the repo needs them:
   - Wide-run command: <the command a stage runs as the wide run; without this line the full command is the wide run>
   - Preview command: <command that serves the UI>, then <the URL it serves>
   - Always-run tests: <tests that read source or data as text, kept by hand, one path or id per entry>
   -->
   ```

3. **The `.gitignore` region.** Install wrote it (The `.gitignore` region, above); Onboard writes no
   line. When `git status` shows `.gitignore` modified by Install, commit that file as it stands,
   alone: it is what lets clones and CI that never ran Install ignore the same files. Nothing to
   commit when `.gitignore` is clean.

4. **The canonical documents under `docs/`.** `../ship/hooks.md`, Document paths, fixes where
   each one lives: `docs/ARCHITECTURE.md`, `docs/CONTEXT.md`, `docs/MISTAKES.md`. When the repo
   already carries one of the three at its root, `git mv` it into `docs/` now, before the gate
   below starts rejecting it, and grep the repo for references to the old path. There is one path
   per file and never two, so no skill has to look in both places. Every other root document the
   repo had stays where it is; the next step allows it.

5. **The commit gate config.** Copy `../ship/hooks/pre-commit-config.yaml` to
   `.pre-commit-config.yaml` and adapt it from what the repo shows, per `../ship/hooks.md`, Adapt:

   | Setting | Detect with | Rule |
   | --- | --- | --- |
   | Subject style | `git log origin/development --no-merges -50 --format=%s` | Conventional when most subjects match `^(feat\|fix\|docs\|style\|refactor\|perf\|test\|build\|ci\|chore\|revert)(\(.+\))?!?: `; otherwise swap in the sentence entry |
   | Protected branch | the repo itself | `no-commit-to-branch` lists `main` only. In a main-only repo (`MAIN_ONLY_REPOS` in `../ship/hooks/guard-git.py`: epf3-skills, EpichilFire3), which takes work on `main`, drop the `no-commit-to-branch` and `push-to-default` entries |
   | Root documents | `git ls-files '*.md' ':!:*/*'` | add each to the `agent-litter` allowlist, so editing them is not blocked. Never `ARCHITECTURE.md`, `CONTEXT.md` or `MISTAKES.md`: step 4 moved those under `docs/`, and the gate blocking them at the root is what keeps them there |

   No lint or format hooks: they come after the repo's cleanup commits (below).
   `prek run --all-files` passes before the commit, and `prek install` follows it.
6. **Contradicting repo rules**, the `onboard` lines of `--check` that quote a file. Remove each
   rule from the file that carries it; move any rule that is true about the code (no Axios, one
   API client) into `CLAUDE.md` as one short line. The commit body gives the reason per rule.
7. **The first map.** A `recon` refresh; `docs/ARCHITECTURE.md` in its own `docs` commit.

8. **The xdist note, pytest repos only.** Always run, listed by `--check` or not. Run the xdist check of
   `../implement-tests/profiles/python-pytest.md`, Commands, against the repo's full command. When it
   reads not available, the report carries one line: `pytest-xdist not found; adding it as a dev
   dependency lets the full run go parallel`. Nothing is committed for it: the repo's dependencies and
   pytest options stay as they are. A repo with xdist, or a stack other than pytest, gets no line.

Report the ticket, the branch, the commits, the xdist line when step 8 gave one, and `/ship`'s result.

### Not yet

- **The lint layer.** `ruff.toml`, `eslint.config.js`, `.prettierrc`, the lint target, the CI
  stage and the stack hooks in the commit gate. Each repo first gets its cleanup commits to a
  clean `--all-files` baseline (`../ship/hooks.md`, Stack hooks); Onboard adds the lint layer
  only after those have merged.
- **Mutation testing and the remaining sensors** (`jscpd`, dependency-cruiser, import-linter,
  `knip`, `vulture`, `deptry`, `lizard`, `mutmut`, Stryker).
- **`implement`'s write-scope hooks and `.claude/rules/` templates**
  (`.epf3/research/implement-backend-profile.md`, D3 and D42 to D45).

## Rules

- **Install changes no tracked file except its own marked region in `.gitignore`, and adds
  nothing else `git status` shows.** The script checks both and fails the run otherwise. It never
  commits the region.
- **Never overwrite a repo's own skill, agent or setting.** A clash is reported, not resolved.
- **Never set folder trust.** Accepting the prompt is your decision about the folder.
- **Plugins go in at local scope, through the `claude` CLI.** Never `-s project`: that is the
  repo's tracked settings file. The one exception is removing `superpowers` and
  `mattpocock-skills` from user scope, which the output names every time it happens.
- **The design plugins follow detection, not a question.** A wrong call is corrected with
  `EPF3_FRONTEND=0` or `1`, and the run prints the reason it decided either way.
- **trail-code comes from `TRAIL_COMMIT`, built from source.** Never `npm i -g`, never
  `trail upgrade`, never `trail init`, and nothing setup starts passes `--deep`.
- **Plain ASCII.** No emoji, no em dashes, no curly quotes.

## Tested

2026-09-17, Python 3.12, on scratch clones of three repos (a NestJS backend, a Vite frontend and a
FastAPI backend) next to a copy of this repo, with a stub prek:

- discovery picked the three repos with this checkout's owner and skipped another owner's;
- `--check` changed nothing and reported the repo's own `ship` skill as a clash and all four
  contradicting rules in the frontend's hooks;
- install twice: tracked files unchanged, no new status line, hook entries not duplicated, the
  repo's permissions kept, `frontend/node_modules` detected, prek installed only where a config
  existed;
- copy mode (`EPF3_FORCE_COPY=1`): real copies, and the brief flagged them once the checkout
  moved ahead; a skill deleted from the checkout was removed on the next run; a checkout moved on
  disk was re-linked; an invalid `settings.local.json` was left untouched with exit 1;
- install then `--remove` on fresh clones: `git status` and the file tree identical to before;
- live, headless `claude -p` in an installed clone: the brief reached the session, the agents
  were dispatchable, and `git commit --no-verify` was blocked by the guard.

Not yet seen: the agents' guards firing in a trusted folder (the test folders were
untrusted, which is how the trust rule was found).

2026-10-02, Windows 11 (26200), Python 3.13.12, Git for Windows 2.x (Git Bash), Node 24.14,
Claude Code on npm, gh 2.88, Developer Mode off, on fresh clones of a Next.js frontend and a
FastAPI backend next to this repo:

- `--check` then install found both siblings, chose copy mode (no symlinks without Developer Mode),
  picked `python` for the hooks (the `python3` on PATH is the Microsoft Store alias and fails its
  version probe), installed prek with uv, installed the plugins at local scope through
  `claude.CMD`;
- the installed `SessionStart` hook printed the lanes and the gaps, and `guard-git.py` denied
  `git commit --no-verify`, both run through Git Bash with `CLAUDE_PROJECT_DIR` set to a Windows path;
- the frontend tracks `.claude/settings.local.json`, so install there reports a tracked-file
  PROBLEM on every OS. That file is the repo's to untrack, at onboarding;
- `--remove` on both: the skills, hooks and exclude block gone, the frontend's tracked settings
  file restored (`git status` clean), no plugin left in Claude Code's registry, the user
  `settings.json` byte-identical to before. Left behind for you to delete: the plugin download
  cache under `~/.claude/plugins/cache`.

The plugins, 2026-09-17, Claude Code 2.1.251, on three scratch repos with a stub prek: an express
and pg `package.json` (detected as no UI), a react `package.json` plus a `.tsx` (detected by the
dependency), and an `index.html` beside a `.css` (detected by the pair):

- `--check` named the right plugin set per repo and changed nothing: no file added, `git status`
  empty, the tracked `.claude/settings.json` untouched;
- install put that date's core plugins in all three and the three design plugins in the two UI repos,
  declared the marketplace they needed at local scope, and left `git status` empty in all three;
- `superpowers` and `mattpocock-skills`, seeded at local scope in two of the repos, were gone from
  both after the run; seeded in a tracked `.claude/settings.json`, the plugin was reported as an
  Onboard item and the file was not written;
- a second run took 1.1s and installed nothing, because `enabledPlugins` already held the set;
- `--remove` across all three took the plugins and the marketplace back out, deleted the settings
  file it had created and left the two it had not as `{}`, and did not reinstall `superpowers`;
- `EPF3_FRONTEND=0` suppressed the design plugins in the react repo and `=1` added them to
  the backend repo;
- with `claude` off the PATH the run did not fail: it printed the plugin set as `would install`
  and the missing CLI as a `YOURS` line.

Found while testing, and why `settings_prune` exists: Claude Code's plugin registry is one
machine-wide file keyed by project path, so uninstalling an id in the first repo of a run can make
the CLI report it as "not found" in the second and leave the entry stranded in that repo's
settings. The script now reconciles the file after the CLI pass and only reports a problem if the
id is still enabled afterwards.

Not yet seen for the plugins: a repo where the official marketplace is unreachable.

Language servers and trail-code, 2026-10-24, WSL2 Ubuntu, Python 3.12, Node 22.23, Claude Code
2.1.251, no `make` or C compiler on the machine, on a scratch copy of this repo beside a demo repo
of 9 tracked Python files, with `CLAUDE_CONFIG_DIR` and `XDG_CACHE_HOME` pointed into scratch:

- `--check` named `pyright-lsp`, the missing `pyright-langserver` as a `YOURS` line, and trail-code
  as would-build; it wrote nothing, and the cache folder stayed empty;
- install built `TRAIL_COMMIT` in 1m30s with no compiler (Kotlin's grammar fell back to WASM),
  checked the empty telemetry key, added the local-scope MCP entry with its five variables, wrote
  an executable `post-commit`, built the first map in 1s into `.trail/cache/`, and left `git status`
  empty;
- a second run took 3s and touched no trail wiring;
- a function added but not committed was unknown to `trail callers`; four seconds after the
  commit the background rebuild had it, with its caller;
- with a Node preload logging every socket connect, DNS lookup, `fetch` and child process: the
  post-commit build, a CLI query, an MCP session answering `trail_trace_calls`, and `trail note`
  made no network call, only local `git` reads. The same MCP boot without `DO_NOT_TRACK` logged
  the npm registry version check, which is how the probe was shown to catch one. Nothing was
  written to `~/.graft`;
- `--remove`: the MCP entry, the hook and the map gone; `.trail/learnings/` kept and named.

The `pyright-lsp` and `context7` installs failed in that scratch config, whose copy of the official
marketplace was empty; the machine's own copy lists every plugin in the table. Not yet seen: the
LSP tool answering in a live session, the trail tools reaching the three agents that list
`mcp__trail__*`, a worktree session (local scope is keyed by the session's path), and Windows.
