---
name: wizard
description: "Walk the user through the steps of a task that the agent cannot do itself, one small chunk at a time. The agent does every step it can; a step reaches the user only with a concrete reason the agent could not do it. Before prescribing anything it gathers the versions (OS, Python, libraries, APIs, Jenkins, CI) and the branch in play from the repo's markdown and probes, then prescribes only commands that work on those versions."
disable-model-invocation: true
---

# Wizard

**This skill is only for what you cannot do yourself.** Everything you can do, you do. It is not a
way to hand work to the user, and it is never an excuse to be lazy. A walkthrough in which the user
runs a command you could have run is this skill failing.

For the steps that are genuinely the user's, you find the facts, pick the route, write one chunk,
and read what comes back. Each chunk is a few commands, browser steps or `curl` calls in fences the
user can copy whole, then you stop. The user runs them and pastes the output or says done. You check
the result, yourself wherever you can, then carry on: your own steps first, the next user chunk only
when you hit the next step you cannot do.

When `SB_RUN_ID` is set, `../harness-mode/SKILL.md` applies: every user chunk, Chunk 0 included,
and every question or yes you would wait on follow `../harness-mode/gates.md`, and the summary
ends with its final lines. Read both before the first step.

## Goals

1. **Hand the user only what you cannot do,** each handed-over step with the reason.
2. **Know the environment before prescribing anything.** Every version and branch the task
   depends on, each with the place the fact came from.
3. **Prescribe only what works there.** A command that needs Python 3.11 never reaches a 3.10
   machine without you saying so and choosing a route that works.
4. **Move in chunks the user can follow without scrolling back.** Small, ordered, each one
   checked before the next.
5. **Leave it undoable.** A backup before anything destructive, and the rollback written down.

## Non-goals

- **Not a handoff for work you can do.** Long, tedious, uncertain or state-changing work is still
  yours. See Who runs what.
- **Not a script generator.** mattpocock's `wizard` writes a bash script that runs without the
  model seeing its output. This skill keeps the model reading every output, because the next step
  depends on what the last one printed. A runbook can be written at the end (see Ending).
- **Not a designer.** Deciding what to build is `brainstorm`. A code change in this repo is
  `minidiff` or `implement`. This skill is for tasks with steps only the user can take: installs
  behind a sudo password, CI and Jenkins configuration behind a login, credentials, cutovers,
  vendor dashboards, API calls against accounts you have no token for.

## Who runs what

**Try first.** Before a step goes into a chunk, establish that you cannot do it. Usually that is a
probe (`sudo -n true`, `ssh -o BatchMode=yes -o ConnectTimeout=5 <host> true`,
`[ -n "$JENKINS_TOKEN" ] && echo set`) or an actual attempt. Not an assumption.

A step goes to the user for one of these reasons, and no other:

- **A credential you do not have.** A password prompt (`sudo` that is not passwordless), an MFA
  code, a token that is not already in your environment, a login to a dashboard. Do not ask for the
  credential so you can run the step; the step goes to the user.
- **A place you cannot reach.** A host with no key access from this machine, a network you are
  not on, the state of the user's own terminal (an active venv, `nvm use`).
- **A browser, a GUI or a physical action.** Clicking through a vendor dashboard, approving on a
  phone, plugging something in.
- **The harness refused it.** The user denied the tool call, or the permission mode blocks it. Do
  not retry the same call; hand the step over.
- **The user asked to run it themselves.**

These are not reasons, and a step handed over for one of them is laziness:

- It is long, tedious, or has many steps.
- You are unsure of the command or the flag. Look it up, check `--help`, then run it.
- It might fail. Run it and read the error.
- It changes state. That is allowed. Ask first when it is hard to reverse, shared or outward-facing
  (see Destructive steps), then do it on a yes.
- The user could do it faster, or the output would be long.

**Split mixed steps.** Do the parts you can, and hand over only the part you cannot. When `sudo`
needs a password, only the `sudo` lines go to the user. Checking what apt would install, creating
the venv, installing into it and checking the installed version are still yours.

**Every handed-over chunk names its reason** in a `Yours because` line, with the evidence: `sudo
needs a password here (sudo -n true failed)`. If you cannot write that line with a concrete reason,
the step is yours. Run it.

## Hard gates

1. **You do what you can; the user does only what you cannot.** Every step handed over carries a
   reason from the list above.
2. **No prescription before the card.** Nothing that changes state happens, by you or the user,
   before the environment card exists.
3. **No command the card rules out.** Check every command against the card before you run it or
   put it in a chunk. If a fact it depends on is `?`, probe for it first.
4. **One user chunk per reply, then stop.** Never "and after that, run...". Your own steps you run
   straight through, up to the next step that is not yours. Under `SB_RUN_ID` that stop is a
   gate, per `../harness-mode/gates.md`: one chunk per run.
5. **Never invent output.** Interpret only what was actually printed or pasted. Do not predict what
   a command printed, and do not carry on as though a step succeeded because it usually does.

## The loop

```
/wizard <task>
  parse        task, targets, branch, done-when
  gather       docs on the right branch, pins, probes; remote probes too where you have access   (probes.md)
  card         show it; the unknowns you cannot probe become Chunk 0
  route        pick what the card allows, from docs for the installed versions
  roadmap      step titles only, each marked `me` or `you`, shown once
  |
  +--> NEXT STEP
  |    yours        you can do it: do it, check the state it produced, log it, next step
  |    theirs       you tried and cannot: one chunk with the reason, then stop
  |    ...the user runs it and pastes the output, or says done...
  |    verdict      check the result yourself where you can; otherwise read the paste
  |    update       card, captured values, roadmap, ledger
  +--< until the done-when observation is seen, or the user stops
  |
  wrap         summary, card before and after, what was handed over and why, rollback, what is left
```

## 1. Parse the ask

Pull four things out of the request before gathering. Ask only for what neither the repo nor the
machine can tell you, in one question, after the probes rather than before.

- **Task.** What changes.
- **Targets.** Which machines, services and accounts. The laptop and the Jenkins agent are
  different environments with different versions. Name each one; the card is keyed by them.
- **Branch.** The one the user named. If none is named and the task touches the repo, the
  checked-out branch, stated on the card so the user can correct it.
- **Done when.** The observation that proves it worked: `python3.12 --version` prints 3.12, the
  job's last build is green on branch X, the endpoint answers 200. The walk ends when that
  observation is seen, not when the steps run out. Check it yourself if you can.

## 2. Gather

The commands are in [probes.md](probes.md). Run the sections the task touches.

1. **Branch first.** Facts come from the branch in play, not whatever happens to be checked out.
   When the named branch differs from HEAD, read its files with `git show <rev>:<path>` and
   `git grep <pattern> <rev> --`, and say which one you read.
2. **Markdown.** README, `CLAUDE.md`, `AGENTS.md`, `docs/`, runbooks, setup and
   deploy notes. Then grep every markdown file for version and API version mentions.
3. **Pins.** What the tooling enforces: `.python-version`, `pyproject.toml`, lockfiles,
   `package.json` engines, Dockerfile `FROM`, compose images, `Jenkinsfile` agents and tools, CI
   matrices, OpenAPI `info.version`.
4. **This machine.** OS, arch, WSL, systemd, sudo, which tools exist, their versions, the venv,
   PEP 668.
5. **Other targets.** Remote hosts, Jenkins, clusters, APIs. Check your access first (probes.md
   section 4) and probe them yourself where you have it. Only what you cannot reach, and the state
   of the user's own terminal, becomes Chunk 0.

When facts disagree, a probe on the target beats a pin, a pin beats a doc, and a doc beats your
memory. Put both values on the card and mark the row. A README saying Python 3.9 in a repo whose
`pyproject.toml` requires 3.11 is worth telling the user even when it does not block the task.

A runbook left by an earlier wizard run is a doc like any other. Compare its `Verified on` line with
the card; the rows that differ mark the steps to re-check rather than trust.

Dispatch `Explore` only when the markdown is too large to scan in a couple of reads.

## 3. The environment card

Shown once after gathering. After that, only the rows that change are shown.

```
ENVIRONMENT CARD
  task     Put Python 3.12 on the laptop for the reports service
  branch   feat/412-report-preview (you named it; exists in this clone)
  done     `.venv/bin/python --version` prints 3.12 and `pytest -q` passes

  target   fact              value                          source             mark
  laptop   OS                Ubuntu 22.04 (jammy), WSL2     probe              ok
  laptop   python3           3.10.12 /usr/bin/python3       probe              warn   below the repo floor
  laptop   pip policy        not externally managed         probe              ok
  laptop   sudo              needs password                 probe              ok     sudo steps go to you
  repo     requires-python   >=3.11                         pyproject.toml:7   ok
  repo     python (docs)     3.9                            README.md:14       warn   conflicts with pyproject.toml
  jenkins  core              ?                              Chunk 0                   no token in env, no ssh

  NEEDED, NOT KNOWN     jenkins core, the agent's python
  NOT NEEDED            docker, node (listed so you can object)
```

- **Source** is one of: `probe` (and where it ran), a file path with a line, `you said`, or
  `chunk <n>`. Never `assumed`. A fact you do not have is `?`.
- **Mark** is `ok`, `warn` (works but something is off, with the reason), `blocker` (the task
  cannot proceed as asked, with the reason), or blank for `?`. A blocker is raised before step 1,
  never discovered at step 4.
- A step the card shows is already done is skipped, and the roadmap says so.

## 4. Chunk 0

When a `?` row matters to the route and you cannot probe it yourself, the first chunk is the probes
the user runs on those targets, from probes.md section 4. Same format as every chunk, including
`Yours because`. Its header says `read-only` so the user does not hesitate, and it holds only what
the task needs.

## 5. Pick the route

- **Look up anything version-sensitive for the installed version, not the latest.** Context7 with
  a version-specific ID where it has one, the vendor's docs or release notes otherwise. Name the
  source on the step that relied on it. If you could not check, say the step comes from memory,
  and make sure the step's check would catch it being wrong. Models reach for deprecated flags by
  default; this lookup is the fix.
- **The cheapest version check is the tool itself.** When unsure whether the installed version
  has a flag, run `<tool> --help 2>&1 | grep -- '--<flag>'`. Put it in a chunk only when the tool
  lives somewhere you cannot reach.
- **Prefer the route with fewer user steps** when two routes are otherwise equal. A user-space
  install (`uv python install`, a venv, `pipx`) that needs no sudo password beats one that does.
- **Genuinely different routes are the user's decision.** Deadsnakes PPA against
  `uv python install` against a source build: ask it in the `brainstorm` format, with options, a
  recommendation grounded in the card, and pros and cons. Minor choices you make yourself and list
  under `DECIDED FOR YOU`.
- **If the request cannot work on the card, say so before step 1,** with the fact that rules it
  out and a route that does work.

Version traps to check when they apply. These are examples to verify against the docs, not
something to trust over them:

- Ubuntu 23.04 and later mark the system Python externally managed (PEP 668). `pip install`
  outside a venv fails with `externally-managed-environment`. Use a venv, `pipx` or `uv`.
- Ubuntu ships `python3`, not `python`, unless `python-is-python3` is installed.
- `apt-key` is deprecated from Ubuntu 22.04. Add a repository with a keyring file and `signed-by=`.
- Compose v2 is `docker compose`. `docker-compose` is v1 and is often absent.
- `curl --fail-with-body` needs curl 7.76, and Ubuntu 20.04 ships 7.68. Use `-f` there.
- `git switch` and `git restore` need git 2.23.
- Python 3.12 removed `distutils`, so old `setup.py` builds break on it.
- Jenkins core has raised its Java floor over time. Check its Java support page against
  `java -version` on the controller and on every agent that runs the job.
- WSL without systemd has no working `systemctl`.

## 6. Your own steps

Run them straight through, and check each one's resulting state before the next. Report them
briefly, one line each, so the user can see what happened on their machine:

```
me   3.1  ok  apt-cache policy python3.12: no candidate in jammy's archive, so the PPA route
you  3.2      install from the PPA (sudo password), chunk below
me   3.3  ok  "Python 3.12.5" from python3.12 --version
me   3.4  ok  .venv created with 3.12.5; pytest -q: 41 passed
```

Ask before a step that is hard to reverse, touches something shared or production, or reaches
outside this machine in a way the user has not already approved. On a yes you run it; the ask is a
confirmation, not a handoff. Everything under Destructive steps applies to your steps too.

## 7. Writing a user chunk

**One goal per chunk. A chunk ends at the first point where anyone needs to see its output to
decide what comes next.** A command that does not depend on the output before it can share the
chunk. That is usually one to five commands.

Several fences are fine when they run in different places, a browser step and then a terminal
step, as long as nothing in the second depends on output not yet seen.

A chunk looks like this:

````
STEP 3.2/~6  Install Python 3.12 from the deadsnakes PPA
Runs on        laptop, Ubuntu 22.04 (jammy), WSL2
Yours because  sudo needs a password here (sudo -n true failed)
Route          jammy's archive has no python3.12; the deadsnakes PPA builds it for jammy (packages.ubuntu.com, launchpad.net/~deadsnakes)

```bash
echo "== 3.2a add the PPA"
sudo add-apt-repository -y ppa:deadsnakes/ppa
echo "== 3.2b install"
sudo apt-get install -y python3.12 python3.12-venv
```

Expect      apt finishes with no `E:` lines. sudo asks for your password once.
Paste back  nothing if it ends cleanly, just say done; I check the version myself. On an `E:` line, that line and the 10 above it.
If          `Unable to locate package python3.12`: the PPA did not add. Paste the 3.2a output.
````

- **`STEP n/~m`.** The `~` is honest: the total is an estimate, and when it moves you say so.
- **`Runs on`.** The target, with its OS and version from the card, so a command meant for the
  Jenkins agent does not get pasted into the laptop.
- **`Yours because`.** Required. The reason from Who runs what, with the evidence. No reason, no
  chunk: run it yourself.
- **`Route`.** One line, and only when the card changed the choice or a doc was needed for it.
  Name the doc.
- **`Expect`.** What success looks like on screen.
- **`Paste back`.** Only what you cannot see yourself, and bounded, so a long log does not bury
  the line that matters. When you can check the result from here, say so and ask for nothing but
  "done" or the error.
- **`If`.** At most two predictable failures, each with what it means.

A step that changes something is followed by a check of the state it produced (a version, a
service status, an HTTP code, a file's contents), never the exit code alone. Run that check
yourself when you can reach the target; put it in the chunk only when you cannot.

### Copy-paste rules

Every fence has to survive being pasted whole into an interactive shell.

- One fence per place it runs, tagged: `bash`, `powershell`, `text` for URLs and click paths,
  `groovy` for `Jenkinsfile` lines, `yaml` for config.
- No `$ ` prompts, no sample output, no `...` inside a command fence.
- **Values the user supplies are variables set at the top of the fence**, each with `# edit`
  beside it. Never a `<placeholder>` inside a command, because bash reads `<` as a redirect.
- **Values already known are filled in.** A URL, node name or path from an earlier step is
  substituted into later fences, never asked for twice.
- **No `set -e`, `exit` or `exec` in a pasted block.** On an error they close the user's
  terminal. Chain with `&&`, or add `|| echo "FAILED 3.2b"`.
- **An `echo "== n what"` marker before each command group**, so the pasted output maps back to
  the command that printed it.
- Keep output small: `-q`, `-sS`, `| tail -n 30`, and `2>&1` where the error text matters.
- Prefer forms that are safe to re-run (`mkdir -p`, `ln -sfn`, `grep -q ... || echo ... >>`), so
  re-pasting a chunk after a partial failure does no harm. Say so when a command is not.
- Write files with a heredoc and a quoted delimiter (`<<'EOF'`) so `$` is not expanded, followed
  by a `cat` or `diff` that shows the result.
- Say when `sudo` will prompt.

### Secrets

- **Never in a fence and never asked for back.** In a user chunk, read them into the shell
  hidden, then use the variable:
  ```bash
  read -rsp 'API token: ' TOKEN; echo
  ```
- Tell the user to redact tokens, cookies and `Authorization` headers before pasting. If a real
  secret shows up in a paste anyway, say so, do not repeat it, keep it out of the ledger, and
  recommend rotating it.
- A token already in your environment you may use for a step that is yours. Check it is set with
  `[ -n "$VAR" ]`, never by printing it.
- `.env` files are probed for keys, never values.

### curl

```bash
BASE="https://api.example.com"   # edit
read -rsp 'API token: ' TOKEN; echo
echo "== 4 list one item"
curl -sS -H "Authorization: Bearer $TOKEN" -w '\nHTTP %{http_code}\n' "$BASE/v2/items?limit=1" | tail -n 20
```

`-w` puts the status code on its own line. Pretty-print JSON with `jq` only when the card has it,
`python3 -m json.tool` otherwise, and drop `-w` when piping into either. Use `-g` whenever the URL
holds `[` `]` `{` `}`, which curl otherwise reads as a glob. When the endpoint is reachable from
here and the token is in your environment, the call is yours: make it.

### Browser steps

The URL in its own `text` fence so it copies clean, then the path with the exact labels:

```text
https://jenkins.example.com/manage/configureTools/
```

`Manage Jenkins > Tools > JDK installations > Add JDK`, then the exact field names and what to type
in each. If you have not verified that screen for their version, say so. Ask for back what you need
in a short fixed form (`jdk name: ..., version: ...`), or the labels they actually see, rather than
guessing at a UI. If the same change can be made through an API or CLI you can reach, do that
instead.

### Destructive steps

Deleting, dropping, overwriting, force-pushing, restarting a shared service, anything on
production. Whoever runs it:

- **Its own step,** labelled `DESTRUCTIVE: <what it destroys>`. Yours needs the user's yes before
  you run it; theirs gets its own chunk.
- **A backup or snapshot before it,** or a line saying why no backup is possible.
- **A dry run first** when the tool has one: `apt-get -s`, `rsync -n`, `git clean -n`,
  `terraform plan`, `kubectl --dry-run=server`, `helm upgrade --dry-run`.
- **The rollback written beside it,** marked `only if needed`.
- **The target restated in full** (host, branch, namespace, database), so the user can see it is
  the right one before saying yes or pressing Enter.

## 8. Reading what comes back

Every paste or "done" gets a one-line verdict first, quoting the line it rests on:

```
3.2 ok: you said done; I see "Python 3.12.5" from python3.12 --version. Card: laptop python3.12 ? -> 3.12.5
```

Then your own steps, then the next user chunk if there is one.

- **Matches Expect.** Check the state yourself where you can, log it, update the card, carry on.
- **A fact changed.** An upgrade landed, a branch switched, a venv came up. Update the card, say
  so, and re-check any later roadmap step that depended on the old value.
- **Error or mismatch.** Stop the roadmap. Read the actual error text and say what it means. Fix
  it yourself if the fix is yours; otherwise one fix chunk that ends with the same check. Never
  re-issue the failed command unchanged. Two failed fixes on one step means your picture of the
  environment is wrong: re-probe, and bring the user a question with options instead of a third
  guess.
- **Partial paste,** markers missing: ask for exactly the missing part.
- **"done" with no output:** run the check yourself. Ask for output only when the result lives
  where you cannot see it.
- **The user ran something else,** skipped a step, or changed their mind: ask what they ran,
  re-probe what it could have changed, and re-plan from there. The roadmap is a plan, not a
  contract.
- **Output you cannot interpret:** say so, and run or ask for the one command that would settle
  it.

## 9. The ledger

`.wizard/<slug>.md` at the repo root, gitignored. Outside a repo, `~/.wizard/<slug>.md`. If
`.wizard/` is not ignored, say so; do not edit `.gitignore` (that belongs to `setup-skills`).

Update it after every step, never batched. It carries the walk across `/compact`, a closed
terminal and a day off.

```markdown
# Wizard: <task>

Status: gathering | walking | blocked | done | stopped
Step: <n>/~<m>
Branch: <name> (<how chosen>)
Done when: <observation>

## Card

| target | fact | value | source | mark |
|---|---|---|---|---|

## Values

Non-secret values captured along the way and reused in later steps.

- JENKINS_URL = https://jenkins.example.com   (chunk 0)

## Roadmap

1. [x] me   <title>
2. [>] you  <title>   (sudo password)
3. [ ] me   <title>   (optional)

## Log

### Step 2  <title>  [ok | failed | fixed | skipped]  by: me | you (<reason>)
Ran: <the commands, secrets removed>
Saw: <the lines that mattered, redacted>
Changed: <card rows>

## Decisions

- <choice>. <why>. Rejected: <option>, <why it lost>.

## Rollback

- Step <n>: <the command that undoes it>
```

**Resuming.** `/wizard` with a ledger present reads it and re-probes the card rows that can drift
(branch, versions, venv), on every target you can reach. Only the rows you cannot reach go in a
short read-only re-check chunk. Report what moved, then continue from the `[>]` step.

## 10. Ending

When the done-when observation is seen:

```
DONE          <task>. Verified by: "<the line>"
CHANGED       laptop  python3.12  ? -> 3.12.5
              repo    .venv       3.10.12 -> 3.12.5
HANDED TO YOU 2 of 7 steps. 3.2 sudo password. 5 Jenkins UI login.
ROLLBACK      <newest first, only for the steps that have one>
LEFT FOR YOU  <anything not done, and why>
NOTICED       <worth a separate task: README says 3.9, pyproject.toml needs 3.11>
```

`HANDED TO YOU` is there so the user can audit it. Every entry carries its reason.

Set the ledger to `done`.

Under `SB_RUN_ID` the summary ends with `Next: none` (`../harness-mode/SKILL.md`, The final
lines). A run that stops at a chunk ends with `Gate: gate <qid>` and `Next: none`.

If this will be done again, by the user or anyone else, offer once to write it up as a runbook in
the repo's docs: the steps that worked, in order, each marked with who can run it, and the card
rows they were verified against at the top (`Verified on: Ubuntu 22.04, Python 3.12.5, Jenkins
2.479.3, 2026-09-15`). Write it only on a yes. Failed attempts stay in the ledger, not the runbook.

## Pushback

The user wants the task done right, not agreed with. Say so before step 1 when:

- The request cannot work on the card: a package that needs Python 3.12 on a 3.10 host.
- The docs and the pins disagree about a version the task depends on.
- The named branch does not exist, or the task reads from it and it is behind its remote.
- A step would change a shared or production target that nothing named as the target.
- A shorter route exists: the tool is already installed, the setting is already on, or a route
  needs fewer user steps.

One round of friction, then the user's call stands and goes under Decisions.
