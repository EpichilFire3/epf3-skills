# Architecture

Committed prose. The per-file table of contents is .epf3/recon/index.md (gitignored, derived,
stamped with the commit it was built from). Terms are defined in docs/CONTEXT.md.

## What this repo is

epf3-skills is the source of one developer's Claude Code workflow: skills (slash commands and
model-invoked procedures), subagent definitions, and the hook scripts that make some of their rules
mechanical. Together they cover a pipeline from a loose idea through brainstorm, spec, tickets,
code, blind tests, review and merge, plus side lanes for bugs, deploys, measurement, prior art,
clean-room rebuilds and restart recovery.

Nothing here runs as an application. The content is Markdown that Claude Code reads, plus a few
Python scripts (stdlib only) that Claude Code or git runs as hooks, and one installer. The skills
live in this checkout and only here. The installer links them into product repos; nothing is
copied and nothing tracked in a product repo changes.

## Codemap

Module level. Each module is a folder; see .epf3/recon/index.md for the files.

- skills/<name>/ is one skill. SKILL.md is the entry (frontmatter: name, description, and
  `disable-model-invocation: true` for user-typed commands). Sibling .md files are read by the
  skill on demand: reviewer and worker prompts, procedures, profiles, resume and escalation rules.
  Skills group into:
  - Pipeline: brainstorm -> to-spec -> to-tickets -> implement -> implement-tests -> run-tests
    -> ship. manage-tickets keeps GitHub issues true across them.
  - Side lanes: diagnose (bugs), devops (Docker, Kubernetes, Jenkins, release), experiment
    (measure alternatives), research (prior art, with search.py), clean-room (spec-only
    rebuilds), minidiff (small changes), wizard (steps only the user can do), one-shot
    (unattended run, a number to improve included), skill-feedback.
  - Session and machine care: pause, recover, sync-skills, setup-skills, setup-tools, wait-what, unslop,
    whats-left.
  - UI and wording of requests: ui-change, which names the change behind a vague request and builds
    switchable versions of a screen.
  - The user's own browser: browser, the rules for working in it through the chrome-devtools server.
  - Codebase knowledge: recon (this map) and trail (LSP plus call graph).
- skills/<skill>/profiles/ holds stack and goal profiles for implement and implement-tests
  (core, backend, frontend, frontend-visual and its defaults, python, typescript variants).
- agents/ holds one definition per subagent role. Pipeline roles: implementer, test-author,
  test-triager, ship-reviewer, visual-reviewer, ui-tester, spec-reviewer, experimenter, debugger,
  clean-room-documenter, clean-room-reviewer. Explore overrides the built-in and preloads recon and trail.
  ticket-orchestrator is not a pipeline role: it runs one ticket's chain up to ship's ready stop, or
  to `waiting` while a blocker is open, by dispatching the pipeline roles, for /implement epic and
  one-shot's build stage. It keeps a time box per stage and a run discipline (one confirming run at
  the final head), and the epic orchestrator's 30-minute check-in reports the tickets that stall.
  agents/README.md says when each is needed and how pins work.
- skills/setup-skills/ is the installer and the always-on hooks.
  - setup.py installs, checks and removes. epf3-slot.py is a machine-wide slot wrapper for heavy
    commands; it hands each command the slots it runs with in EPF3_SLOTS, at least 1.
  - hooks/ holds the session-wide hooks: session-brief.py (SessionStart context), guard-dispatch.py
    and guard-limits.py (PreToolUse on dispatches), edit-counter.py, context-nudge.py,
    typed-commands.py (UserPromptSubmit: names the commands typed on a message's later lines),
    suite-advice.py (advisory), sweep.py (the session-start cleanup of worktrees and scratch, and
    the leftover report; its `live <path>` form tells ship whether a session works in a path),
    machine.py (the shared live session and load view), paths.py (the one definition of the
    working root `.epf3/`, the working folders under it, the worktree root and the main-checkout
    lookup, which every hook and script loads by path).
  - cleanup-policy.md is the one cleanup policy: what is removed unasked, what is only reported and
    who does each. ship, sweep.py, experiment and research cite it.
  - shared/ holds install-time code that the skills installer and the epf3 tool installers share:
    the JSON loader and the hook-entry removal helper, each installer passing its own test for
    which entries are its, the settings.json read, backed-up rewrite and linked-worktree refusal
    status-board's installer uses, and vscode_ext.py (the .vsix packer for a tool's helper extension, the four
    editors' WSL server folders, the lookup of a server's CLI and its Claude Code extension, and the
    loops that install into and uninstall from every such editor). It lives inside a skill so copy-mode installs carry it.
- skills/vibe/ is vibe mode: vibe.py (the rules as advice, the two hard stops as git hooks chained to the project's own, and the
  guard a /vibe session turns on) and the templates setup.py writes into the user's skills folder as
  /vibe and /setup-skills. It is linked into no project; `setup.py --vibe` installs the smaller set.
- skills/sync-skills/migrate.py is the migration /sync-skills runs in the repo it runs in: it moves
  the old top-level working folders under the working root, rewrites old paths in the moved files, in
  the repo's CLAUDE.md block and in its pre-commit agent-litter entry, replaces the old exclude and
  .gitignore blocks with Install's region, removes merged clean agent worktrees and their branches,
  and commits its tracked changes in at most three commits under one ticket. Its old-to-new table is
  the one place a tracked file names an old folder; session-brief.py's GAPS line reads that table to
  say a repo is not migrated. It refuses while a live session, a running one-shot or epic run or an
  unfinished dispatch is in the repo, and /recover drop clears what a crash left.
- skills/ship/visual-audit.py is the visual audit: given a Preview command line it starts the preview in
  its own process group, renders the design doc's Screens rows (or the preview URL as one screen) in each
  state at 375, 768 and 1440 px, measures them in the browser with visual-audit.js, and writes report.md,
  tiles and blurred copies to its output folder, stopping the process group it started. It relaunches itself
  through epf3-slot and `uv run` with the Playwright it pins; setup.py reads that pin to install Chromium
  once per machine in repos that ship a UI. Nothing is added to a product repo.
- skills/ship/visual.md is ship's Visual axis, read when a diff is a visual change: the audit after the
  suite, its output folder under the ship working folder, the static fix waves for measured findings, the
  single run of the visual reviewer (agents/visual-reviewer.md, advisory) and the Visual report line.
- skills/ship/merge.py is ship's merge and push of a ticket whose merge gate holds, in one call.
- skills/ship/testers.md and tester.py are ship's testers: tester.py serves the preview (with
  visual-audit.py's start, stop, slot and Playwright pin) and one browser that reaches only local
  addresses, and its client actions are all a ui-tester's shell may run (hooks/guard-tester.py).
  Their findings, checked by a second ui-tester, are reported under the Visual line and gate nothing.
- skills/ship/hooks/ holds guard-git.py (PreToolUse on Bash), guard-tester.py and pre-commit-config.yaml, the
  template of the commit gate that onboarding copies into a repo.
- Other per-skill hook scripts: clean-room/hooks/guard-quarantine.py, diagnose/hooks/
  check-debug-tags.py, implement-tests/hooks/ (three scripts), one-shot/hooks/run_guard.py,
  recover/hooks/journal.py. one-shot/preflight.py checks the environment before a run.
- tools/ holds the epf3 tools, imported with their history from the former epf3-tools repo. Each
  tool has its own folder with an install.py and an uninstall.py: wsl-notify (Windows toasts for
  Claude Code in WSL, with a helper VS Code extension), input-cap (caps the height of the Claude
  Code chat input by patching the extension's CSS), weekly-warning (shows the weekly usage-limit
  warning only from 95% by patching one gate in the native Claude Code binary), group-right (a helper
  VS Code extension that keeps the Claude Code editor group the rightmost one) and slash-enter (a helper
  extension that patches the chat box so Enter completes a half-typed slash command; its uninstall restores
  the stock webview/index.js) and browser (registers a pinned chrome-devtools-mcp as a user-scope MCP
  server attached to the browser open on Windows; while it is installed setup.py keeps the
  chrome-devtools-mcp plugin out of repos) and status-board (a VS Code panel listing what is blocked
  on the user across every session, fed by records.py, a hook that keeps one private record per session
  under ~/.local/state/claude-status-board/; the whats-left skill reads the same records). Chrome and Edge use the same path as Brave, only Brave has
  been run, and Firefox is not supported. The installers of wsl-notify, input-cap, weekly-warning and status-board wire hooks into the user's
  ~/.claude/settings.json that run the tool's scripts in place, from the tools folder of the main
  checkout, so a merge to main is live at the next hook event; group-right and slash-enter wire no hook. Each tool keeps only its config
  (the installed marker) under ~/.local/share/claude-<tool>/.
  tools/README.md, tools/CLAUDE.md and tools/ARCHITECTURE.md are the tools' own docs; tools/LICENSE
  repeats the root LICENSE (MIT) inside that folder. skills/setup-tools/tools.py is the one program that lists the
  tools, tells which are installed (a config.json in the data folder), installs one from the main
  checkout and writes its tool stamp (the tree hash of tools/<tool> at HEAD) beside the config. Its
  `sync` form is /sync-skills' tool step: it reinstalls installed tools whose stamp is out of date and
  keeps a per-machine record of tools in the epf3 state directory (guard-limits.py's get_state_dir)/known-tools to name new ones once.
- tests/status_board/ runs the status board's recording hook and reader on hook inputs, drives the
  panel's extension and page, and checks the whats-left skill's text.
- tests/setup_skills/ holds pytest tests of setup.py's .gitignore region (install, re-run and
  --remove on temp repos, the tracked-change check, the Onboard items) and of its
  typed-commands.py wiring, a text check of the Onboard section's missing pytest-xdist note, and
  the bundled /ship override: install, re-run and --remove on temp repos, the brief's gap line,
  and the docs that state it. tests/ignore_lines/ checks that no skill's text adds an ignore line
  and that sync runs no ignore drift check.
  tests/tools_import/ checks the epf3-tools import against a captured fixture of the original
  commits and issues. tests/shared_settings_file/ covers the shared loader and hook removal.
  tests/tool_install/ runs the tool installers against a temporary home, with the Windows side
  and the editor faked. tests/setup_tools/ runs tools.py against a temporary repo, home and fake
  tools. tests/epf3_tools_retirement/ checks the main-only list and /pause no longer
  describe epf3-tools or its idle toast.
  tests/ship_patch_id/ runs ship's two patch-id lines, read from the skill text, in a throwaway
  git repository.
  tests/ticket_orchestrator/ checks the ticket-orchestrator definition, its install and the
  behaviours its instructions state.
  tests/dispatch_guard/ runs guard-dispatch.py on hook-input fixtures at each orchestration level
  and checks the brief and this file name the ticket orchestrator.
  tests/recover_journal/ feeds journal.py hook inputs and checks the parent field, recover's tree
  folding, pause's stop list, that an agent waiting on its own background work stays unfinished,
  and the prompt-submit notice for an old process's undelivered report.
  tests/hook_inputs/ checks tests/hook_event_model.py, the one shared model of the event orders the
  harness produces (a main-thread background dispatch, a nested dispatch, a turn ending on a
  background shell), and lints every test file under tests/ for a hook input built outside it.
  tests/epic_orchestration/ checks the implement skill's epic orchestration text: mode selection,
  the wave loop, referrals, the merge of a ready ticket and the 30-minute check-in.
  tests/oneshot_build/ checks one-shot's build stage text: ticket orchestrators, the run ledger as
  the decision ledger, held tickets and the deploy stop.
  tests/author_reuse/ checks the test-author, implement-tests, run-tests and core profile text for
  `existing` matrix rows and the smallest-input rule.
  tests/upstream_ideas/ checks the skill, agent and doc text for the outside ideas taken into the
  review, Demo, escalation, experiment, brainstorm, deploy and research steps.
  tests/user_preferences/ checks that each skill states its general preference rules, one-shot's
  improve-one-number text, the preflight's disk row under WSL and the credits.
  tests/slot_wrapper/ runs epf3-slot against a temporary state and config directory, calm and
  strained, and checks the EPF3_SLOTS each command reads.
  tests/parallel_full_run/ checks the pytest and jest profiles, run-tests and ship text for the
  plugin check, the full run sized by slots, and the serial radius run and its per-test durations.
  tests/suite_history/ runs suite-history.py in temporary git repos and worktrees (including the
  tree, run kind and outcome lines and the result and covers lookups), and checks the run-tests,
  ship and profile text for the timing record, the Suite line and the new-test time.
  tests/sync_skills/ checks the sync-skills text for the missing pytest-xdist note it says on
  every sync.
  tests/serial_rerun/ checks the run-tests and ship text for the serial rerun of a parallel full
  run's failures and the parallel-unsafe tests it names.
  tests/run_tests_escalation/ checks the run-tests escalation and dispatch text for the model row a
  fix round goes out on: escalation for a failure that persisted, never by round number alone.
  tests/ship_resume/ checks ship's resume text for the checks a resumed run reuses and the
  reused and ran ledger lines.
  tests/rerun_radius/ checks the Agent workflow block's optional Wide-run command and Always-run
  tests lines: setup-skills' template, sync-skills' drift check, the profiles' wide-run row and
  jsonrag's block, read from its checkout on this machine. It also drives the radius selector,
  skills/run-tests/radius.py, in throwaway pytest, jest and vitest git repos it builds, and checks
  the jest profile's radius-run row.
  tests/repair_surface/ checks the triager's names-only surface line, the test author's narrow
  repair read list and the surface bundle's refresh after a code change, in the agent and skill text.
  tests/wall_clock_stop_check/ runs check-test-hygiene.py as the test author's Stop hook in a
  throwaway git repo and as a command on sample files, for wall-clock reads refused with no clock
  freeze around them, and checks run-tests' sensor 6 names that script.
  tests/skip_licence/ runs check-test-hygiene.py as the Stop hook and as a command with and without
  --covers on sample files for the skip licence, and checks the test-author, core profile and
  test-unslop text for it.
  tests/implementer_test_change/ checks the implementer and ticket-orchestrator text for the Test
  change field and the route to a test-author repair.
  tests/invariant_divergence/ checks recon's refresh, the implement worker and the implementer
  text for an invariant conflict raised as a divergence, the map left as it is.
  tests/release_full_run/ checks devops release.md for the full run before a merge into main:
  on the merged tree before the promotion PR, a recorded green reused, a red run's stop, the hotfix.
  tests/implementer_verify/ checks the implement worker's Verify step, the implementer's fix rounds
  and the implement stack profiles' Verify tables for the radius run, one wide run and no full run.
  tests/radius_rounds/ checks run-tests' step 4, its ROUND block and report, the ledger grammar,
  the profiles, the surface bundle's Runner row and the glossary-facing text for radius rounds,
  the wide run only when due, and green written with a sha and a tree.
  tests/diagnose_verify/ checks diagnose's verify, fix review, commit, ledger and report text and
  fixing.md for the radius run, one wide run, no full run, and green written with a sha and a tree.
  tests/oneshot_baseline/ checks one-shot's Stage 0 Baseline step for the wide run on the
  integration branch, skipped on a green wide or full run recorded on that tree, never the full run.
  tests/ship_reuse_by_tree/ checks ship's verify, re-check, sync and merge text for a recorded green
  reused by tree, the radius and wide runs, a recorded red wide run run again, and the full run only
  in a main-only repo.
  tests/red_recheck/ checks ship's red-suite stop, run-tests' round that takes ship's red result,
  the ticket orchestrator's and implement's restart of run-tests, and one-shot's stop table.
  tests/blockers_gate_merge/ checks the claim, implement's input gate and wave loop, one-shot's
  build stage, the ticket orchestrator's waiting stop, ship's open-blocker gate and the docs for a
  blocker that gates the merge and never the build.
  tests/visual_axis/ checks ship's Visual axis text (audit after the suite, three reviewers at once, fix
  waves, not-run cases, the Visual line), the visual reviewer's definition and the role lists that name
  it; its dispatch is in tests/dispatch_guard/ and its folder's cleanup in tests/cleanup_policy/.
  tests/visual_design/ checks the implement worker's profile load order and audit step, the visual
  profile and its defaults, brainstorm's Visual design row and canvas offer, the spec's Visual design
  section and the foundation-first slicing; the implementer guard's visual folder is in
  tests/worktree_rules/.
  tests/typed_commands/ runs typed-commands.py on UserPromptSubmit inputs in a temporary project
  with skills installed, and checks session-brief.py's lanes header for the typed-in-message exception.
  tests/build_on_feedback_issue/ runs manage-tickets' scope block against a fake gh on PATH and the
  feedback lookups' jq filters, and checks implement's input gate, manage-tickets' file and
  Discovered work, minidiff's step 5 and to-tickets' slicing for building on an existing issue,
  and to-tickets' merge-by-default slicing, split reasons and Merge row, and manage-tickets' amend.
  tests/worktree_rules/ runs paths.py, the agent-litter hook, guard-dispatch.py, the implementer and
  test-author guards and check-debug-tags.py in temporary git repos with linked worktrees, and checks
  the hooks and scripts for folder lists and the skill text for worktree creation, recorded worktree
  paths, prompt handover paths and ship's cleanup by branch.
  tests/brainstorm_worktree/ checks the brainstorm, to-spec, to-tickets and implement text for the
  brainstorm's docs/<slug> worktree: made on the first glossary or ADR write, recorded as Worktree: in
  the ledger, read for the glossary, and committed into the epic's first ticket by Dispatch step 4.
  tests/brainstorm_auto_mode/ checks brainstorm's Auto mode section (entering and leaving, rounds,
  user messages, the ending, failures), its interactive text and ledger vocabulary, and that one-shot's
  design stage follows it by reference and restates none of its rules.
  tests/cleanup_policy/ runs sweep.py and ship's after-merge cleanup block, read from the skill text,
  in temporary git repos with linked worktrees, a bare origin and a stand-in process table, and checks
  the cleanup policy text, ship's ship-file paths and the diagnose, devops, experiment, research,
  glossary and session-brief text the policy changes.
- skills/run-tests/suite-history.py appends a full run's line to the suite history (in the repo's
  git directory, never committed), finds the baseline and prints the growth line, and sums a radius
  run's durations over the ticket's own test files (newtime); run-tests, ship, the implementer,
  diagnose and one-shot's baseline call it. A line may also carry tree, run kind (radius, wide, full), selection and outcome;
  `result` and `covers` answer reuse by tree from those lines, and `same-tree` says whether a
  recorded tree is HEAD's by the same rule (ship's reuse of a recorded green).
- skills/run-tests/radius.py is the radius selector: given a base and a head it prints the radius
  block (each changed file with its rule, the selection with each test's rule, always-run additions,
  the runner command), or `all` with the reason. For a pytest repo it reads the head tree and its
  syntax trees; for a repo whose root names jest or vitest it hands the changed files to the runner's
  own `jest --findRelatedTests` or `vitest related ... --run`, and runner or TypeScript
  configuration, the package manifest, a lockfile or a setup file means all. Standard library and git
  only; no test collection runs.
- docs/ holds CONTEXT.md, the glossary, and MISTAKES.md, the recurring bug classes diagnose
  records. This file lives here too.
- Root: README.md (install, workflow diagrams), LICENSE (MIT, the whole repo), CLAUDE.md (agent rules for this repo), SOURCES.md
  (the upstream repos research cites, at the commits read; the repos themselves are not committed; and the
  projects and posts the skills draw from), .pre-commit-config.yaml (this repo's own
  commit gate).

## Boundaries and entry points

What triggers execution, and what crosses each boundary.

- Slash commands and model-invoked skills. A skill with `disable-model-invocation: true` can
  only be started by the user typing its command; Claude names the command and stops, unless the
  user typed it on a line of their own message, where typed-commands.py has it run. Without it
  the skill is model-invoked from what the user says. User-typed: brainstorm, clean-room,
  diagnose, implement, implement-tests, one-shot, pause, recover, run-tests, setup-skills,
  ship, skill-feedback, setup-tools, sync-skills, to-tickets. Model-invoked: browser, devops,
  experiment, manage-tickets, minidiff, recon, research, to-spec, trail, ui-change, unslop, wait-what,
  whats-left, wizard.
- Claude Code hooks wired into a repo. setup.py (hook_settings) writes them to the product repo's
  .claude/settings.local.json, pointing at `$CLAUDE_PROJECT_DIR/.claude/skills/...` scripts:
  - SessionStart: session-brief.py twice, the rules text and (--runs) the runs text, each its own
    hook output of at most 10,000 characters, and recover/hooks/journal.py.
  - SubagentStart, SubagentStop, PostToolUse (Agent, Task, Workflow, Bash): journal.py.
  - PostToolUse (Agent, Task, Workflow and Edit, Write, NotebookEdit) and UserPromptSubmit:
    edit-counter.py.
  - UserPromptSubmit also runs journal.py, which tells the user of a report an old process's agent
    finished and /recover has not delivered. Advisory: it never denies and never carries the report.
  - UserPromptSubmit also runs typed-commands.py. Claude Code starts a command only at the start of
    a message, so it adds context naming each installed skill's /<name> typed at the start of a
    later line (outside a code fence), in order, as the user's own commands to run one after the other.
  - Stop: context-nudge.py.
  - PreToolUse: one hook, setup-skills/hooks/guards.py, which runs the tool call's guards in one
    process, each as its own script's main(); a guard that crashes decides nothing and any deny
    wins. On Bash: ship/hooks/guard-git.py and suite-advice.py. On Agent and Task:
    guard-dispatch.py, which refuses `isolation: worktree` before any other rule. On Agent, Task, Workflow: guard-limits.py. On file, web and Bash tools:
    clean-room guard-quarantine.py. On Agent, Task, SubagentHandback: journal.py. By agent_type,
    implementer: implement-tests/hooks/guard-implementer-tests.py; test-author: guard-test-author.py.
  Hook scripts read the event JSON on stdin and print a deny decision, context, or nothing.
- Skill overrides. setup.py also writes skillOverrides into the same settings.local.json,
  ship-local and steward off, so epf3's /ship takes the name over Claude Code's bundled /ship and
  /steward. The names are session-brief.py's REPLACED_SKILLS, which its gap check reads too.
- Agent guards. implementer's guard (blocks test writes and writes outside its worktree, its
  ledger, worker sidecar and visual folder (the ledger's stem and `.visual`) excepted; it takes the
  ledger the dispatch handed the agent from the dispatch journal, else from the agent's own
  transcript, and denies every write of an agent with no such ledger), test-author's guard and
  ui-tester's guard-tester.py run from guards.py. Frontmatter hooks remain on two agents: test-author
  (Stop check-test-hygiene.py) and debugger (Stop check-debug-tags.py). All fire only if the skill is linked and the repo folder
  trusted; guard-dispatch.py refuses to dispatch these agents otherwise, and in a repo wired before
  guards.py. The one-shot skill carries its own frontmatter hooks (run_guard.py on PreToolUse and
  Stop).
- Git hooks. prek runs hooks from .pre-commit-config.yaml (pre-commit, commit-msg, pre-push).
  The template for product repos is skills/ship/hooks/pre-commit-config.yaml. setup.py also
  installs post-commit and post-merge hooks that rebuild the trail call graph in the background.
- GitHub. Tickets, epics, sub-issue links and trailers (Refs, Closes) are written with `gh`
  commands from skills/manage-tickets/github.md. ship merges ticket branches; only long-lived
  branches reach origin.
- The install record. setup.py writes .git/epf3-install.json (in the repo's git common dir):
  which paths it linked, and what it created, so --remove undoes exactly that. It also keeps a
  backup of settings.local.json beside it.
- Symlinks into product repos. setup.py links each skills/<name>/ to <repo>/.claude/skills/<name>
  and each agents/<role>.md to <repo>/.claude/agents/, hides them through its marked .gitignore
  region, and links epf3-slot onto the user's PATH. Hence edits here reach every installed repo at once.
- Trail and plugins. setup.py also builds trail-code once per machine and registers it as an MCP
  server at local scope, and sets LSP and UI plugins per repo at local scope.

## Invariants

What must stay true. Absences have their own lines.

- Install changes no tracked file in a product repo except its own marked region in .gitignore,
  which it leaves uncommitted and names as the file to commit. setup.py compares `git diff HEAD
  --stat` and git status before and after, .gitignore aside, and reports a problem if either moved.
- epf3 writes ignore lines only inside Install's .gitignore region. Nothing adds to
  .git/info/exclude, Onboard writes no .gitignore line, and no skill appends its own.
- Install writes only under .claude/ (links and settings.local.json), .git/ (install record,
  hooks, and for the vibe setup the repo's core.hooksPath), its .gitignore region, and the user-level slot link, /vibe and /setup-skills skills, trail
  home and, in a repo that ships a UI, Playwright's shared browser cache.
- Nothing from this repo is copied into a product repo. Links only.
- Pipeline roles run only in their own agents, never in general-purpose or the main thread.
  guard-dispatch.py enforces it for pipeline ledgers and for model pins.
- A pipeline agent never asks the user, never dispatches another agent, and hands back one report.
  The ticket orchestrator is the one subagent that dispatches other agents, and not a leaf worker:
  it writes no code, tests, verdicts or reviews, and runs the stage bookkeeping itself.
  It has no SendMessage tool and never continues an agent by messaging it: each resume round is
  a fresh background dispatch of the same agent type, with the first payload plus the resume.
  guard-dispatch.py tells the levels apart by the hook input's agent_type, never by prompt text:
  inside it only implementer, test-author, test-triager, ship-reviewer, visual-reviewer, ui-tester and
  Explore are allowed.
- A blocker gates a ticket's merge, never its build. A ticket is claimed, built and tested while a
  blocker is open and not `done`; the ticket orchestrator stops it `waiting` before any review, and
  ship merges it only once every blocker is `done`, after syncing with the target so the reviewers
  read the diff on top of the merged blocker.
- The implementer never writes, skips or deletes a test. The test-author never reads outside the
  test paths, never reads the code under test, and never edits a test written for another ticket.
- Git hooks are never skipped, nothing is force-pushed, and nothing is squash- or rebase-merged
  (guard-git.py). Only main and development live on origin; ticket branches stay local.
- This is a main-only repo. There is no development branch. Ticket branches merge into main with
  --no-ff, and pushes to main are allowed (never forced).
- Hook scripts are stdlib-only Python and fail open: a hook that errors must not block the user.
  Advisory hooks (edit-counter, context-nudge, suite-advice, typed-commands) never deny.
- No hook command points into a linked worktree: a tool installer run from one refuses a real
  install (its --dry-run still works).
- No script that runs as a hook during a session imports skills/setup-skills/shared/. Shared code
  is install-time only.
- The clean-room clean side never reads the quarantine; guard-quarantine.py denies it.
- Skill text carries no `$0`, `$1`, ... positionals in SKILL.md (Claude Code substitutes them);
  .pre-commit-config.yaml enforces this.
- No automatic cleanup forces a removal: a worktree goes with `git worktree remove` and no
  `--force` (forced only after the user confirms twice), a branch with `git branch -d` and never
  `-D`, and a worktree with a live session in it never goes (cleanup-policy.md).
- Agent working files never ship. The working root `.epf3/` is gitignored, and root notes other than
  the allowlisted documents are refused by the commit gate, which also refuses anything staged
  under the working root or the worktree root.
- Every hook and script takes the working root, the working folders, the worktree root and the main
  checkout from hooks/paths.py; none keeps a folder list or a main-checkout lookup of its own. Ledgers
  and every other file an agent writes into a working folder live in the main checkout, never in a
  worktree, and are handed to agents by absolute path.
- One path per working file, no fallback: skills and hooks read only the working root and never an
  old top-level folder. The migration's table names the old folders, and the migration and
  /recover drop are the only readers of them, until a repo has been migrated.
- epf3 makes every worktree itself, with `git worktree add` under `.worktrees/`, named after its
  branch with each `/` replaced by `-`. `isolation: worktree` is refused on every Agent call.
  A worktree is found by the branch it holds, or by the path its creator's ledger records when it
  holds none; never by its folder name.
- A brainstorm writes docs/CONTEXT.md and ADRs only in its own worktree, `.worktrees/docs-<slug>` on
  `docs/<slug>`, never in the main checkout. The epic's first ticket commits those changes as its
  first commit (implement, Dispatch step 4), and the worktree and branch go with it.
- The implementer writes only inside its worktree, plus its ledger, its worker sidecar and its visual folder, with the
  file-writing tools (a shell command is outside that guard).
- docs/ARCHITECTURE.md changes in the same merge as the code that invalidates it. .epf3/recon/ is never
  committed.

## Vocabulary

docs/CONTEXT.md is the glossary: dispatch, pipeline dispatch, pin, merge gate, slot, epf3 tool,
and the rest. Terms specific to this codebase and not defined there:

- Lane. A route through the skills by what the user starts with. Printed by session-brief.py.
- Pipeline role. One of the ten agents above. Also called a guarded agent when it carries hooks.
- Ledger. Per-ticket or per-run state kept in a gitignored folder of the main checkout such as
  .epf3/implement/, .epf3/ship/, .epf3/brainstorm/. Grammar in skills/implement/ledger.md.
- Profile. A Markdown file of stack or goal rules read by implement and implement-tests.
- Onboard. The once-per-repo step of /setup-skills that commits the CLAUDE.md block, the
  .gitignore region Install wrote and the commit gate config through a ticket.
- Commit gate. The git hooks plus guard-git.py; the mechanical half of review.
- Quarantine. The directory holding the original source in a clean room.
- Map. This file plus .epf3/recon/index.md.

## Setup and CI

Install into the repo you are in, into every sibling repo with the same GitHub owner, or into
named paths:

    python3 skills/setup-skills/setup.py            (also: --check, --remove, or repo paths)

Python 3.9 or later, git and Claude Code are needed; setup installs prek and, for trail-code,
needs Node.js 20. In Claude Code the same is /setup-skills; /sync-skills pulls and re-runs it.

Tests. There is no pytest config file (no pytest.ini, pyproject.toml or tox.ini) and no root
conftest.py; most feature folders under tests/ carry their own conftest.py for their harness, and each
builds its hook inputs through tests/hook_event_model.py. The
tests under tests/setup_skills/ load setup.py by path with importlib and use git in temp repos. pytest
is not a dependency of anything here, so it runs through uv, from the repo root. The full command,
which run-tests and ship read, is in tests/README.md.

Commit gate. .pre-commit-config.yaml (prek, hooks installed for pre-commit, commit-msg and
pre-push) runs: check-added-large-files (500 kB), check-merge-conflict, check-yaml, check-json,
gitleaks, a whitespace check on added lines, agent-litter (refuses ledger folders and stray root
.md files), skill-positional-args, then at commit-msg: a Conventional Commits subject check, a
Refs or Closes trailer check, and a Fixes trailer check; at pre-push: only main, development,
hotfix branches and tags may be pushed, and every pushed commit must carry a ticket trailer.

CI. There is no CI workflow: no .github directory exists. The commit gate and ship's checks are
the only gates.
