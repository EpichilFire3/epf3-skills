#!/usr/bin/env python3
"""SessionStart hook (startup, resume, clear, compact): the lanes, what the
install or the repo is missing, and the ledgers in flight, injected as context.

Wired twice, so each text is its own hook output under the harness's limit (LIMIT), past which it
is replaced by a short preview: with no argument it prints the rules text (and sweeps), with --runs
the unfinished runs and dispatches, newest first.

Seven failures it exists to prevent:

1. The wrong lane. Sixteen skills are user-invoked only, so the model cannot
   start them; it can only tell the user which command to type. The lane table
   is how it knows which one.
2. A silent gap. A missing agent, an untrusted folder (Claude Code then skips
   the agents' guard hooks), stale copies, no commit gate: none of them warns
   anybody on its own.
3. A lost place after compaction. The ledgers survive /compact and the
   conversation does not; the brief names the ones in flight so the model
   re-reads them instead of redoing finished work.
4. A message read as one command. Claude Code passes everything after a slash
   command as its arguments; the brief says they end at the newline, so a
   message can carry free text and several commands.
5. Work a VS Code restart killed. Subagents and workflow runs die with the
   session's process; the dispatch journal (recover/hooks/journal.py) keeps
   what was running, and the brief names the sessions with unfinished work so
   the user types /recover instead of forgetting it.
6. The wrong model. A dispatch that names no model falls to the default
   subagent model, or inherits the session's Opus when that is unset, and a
   model asked "is this hard" says yes. The brief carries the
   rubric that picks a model by what the dispatch delivers, and names the
   default-subagent-model setting when it is missing.
7. Leaf work on the session's model. Every main-thread turn re-reads the whole
   context, so implementation and gathering done inline cost the most; the
   MAIN THREAD block sends them to named agents past about five tool calls.

A busy or strained machine adds one busy line (machine.py); a calm one adds nothing.

Each start also sweeps the repo (sweep.py), by the cleanup policy (../cleanup-policy.md): worktree
registrations whose directory is gone, clean merged worktrees and clean unmerged ones idle 30 days
(branch kept) that no live session works in, empty folders under the worktree root, dead or stale
scratch. It speaks only when it freed 100 MB or more, in one line. What it did not remove is listed
once a day: every dirty worktree, marked and apart from the clean ones, whatever the triggers say;
the clean ones when the worktrees total over 2 GB or one is idle over 7 days; the working folders
over 1 GB; and one line for the sibling repos that cross the worktree triggers.

Installed by setup-skills. Prints nothing outside a git checkout with a
GitHub origin, or when EPF3_HOOKS=off. Reads the hook JSON on stdin;
never blocks.
"""
import functools
import importlib.util
import json
import os
import re
import subprocess
import sys
import time

PROTECTED = {"main"}
# How a finished run's status begins, in the words of the skills that write one.
FINISHED = ("done", "fixed", "handed off", "closed", "not a bug", "diagnosis only", "rolled back",
            "refused")
INTEGRATION_REFS = ["refs/heads/main", "refs/heads/development", "refs/remotes/origin/main",
                    "refs/remotes/origin/development"]
LEDGER_SKILLS = ["brainstorm", "implement", "implement-tests", "run-tests", "ship",
                 "diagnose", "experiment", "wizard", "devops", "oneshot"]
CHAIN_SKILLS = {"implement", "implement-tests", "run-tests", "ship"}
AGENTS = ["Explore", "spec-reviewer", "experimenter", "implementer", "test-author",
          "test-triager", "ship-reviewer", "visual-reviewer", "ui-tester", "debugger",
          "clean-room-documenter", "clean-room-reviewer"]
SKILLS = ["brainstorm", "clean-room", "diagnose", "implement", "implement-tests",
          "manage-tickets", "one-shot", "pause", "recover", "run-tests", "ship", "to-spec", "to-tickets"]
# Claude Code's bundled /ship (ship-local) and /steward, which epf3's /ship replaces. setup.py
# turns both off in skillOverrides and reads these names from here.
REPLACED_SKILLS = ("ship-local", "steward")
RECENT_DAYS = 14
# The harness cuts a hook's context past this to a preview.
LIMIT = 10_000
SETUP = "python3 <epf3-skills>/skills/setup-skills/setup.py"

LANES = """\
EPF3 LANES. Pick the lane before touching code. Commands marked (you type) are
user-invoked only: when the user has not typed one, recommend the exact command and stop; do not
do the skill's work inline. A command the user typed in their own message, on any line, is the
user starting it: it runs (SLASH COMMANDS IN A MESSAGE, below).

  bug, log, stack trace, failure in done work  -> /diagnose <#n|path|text>   (you type)
  small change to a flow that exists           -> minidiff  (bounces to /brainstorm, or hands off to implement)
  anything else to build                       -> /brainstorm (you type) -> to-spec
                                                  -> /to-tickets -> /implement <n>
                                                  -> /implement-tests <n> -> /run-tests <n>
                                                  -> /ship <n>  (a green /run-tests carries on
                                                     into it; you can type it too)
  an idea to hand over and come back to built  -> /one-shot <idea|ledger|spec|epic> (you type)
  two options, decidable by measurement        -> experiment
  unfamiliar ground, "does this exist"         -> research
  port code to another language, or rebuild
  code whose licence we cannot take            -> /clean-room <source> [--clean] (you type)
  Dockerfile, compose, Jenkins, k8s, deploy,
  restart, rollback, health, promote, tag      -> devops
  a step only a person can do                  -> wizard
  about to restart or update VS Code           -> /pause                       (you type)
  agents cut off by a restart, crash or /pause -> /recover [drop|kill]         (you type)
  where does X live                            -> Explore (reads the recon map)
  ticket bookkeeping                           -> manage-tickets
  install or onboard this repo                 -> /setup-skills                (you type)
  pull the skills and apply what changed       -> /sync-skills                 (you type)
  a concern about a skill, agent or hook       -> /skill-feedback <concern>    (you type)

Pipeline roles run only in their own agents (implementer, test-author, test-triager,
ship-reviewer, visual-reviewer, ui-tester, spec-reviewer, experimenter, debugger,
clean-room-documenter, clean-room-reviewer). A missing agent is an install gap to report, never a reason to use
general-purpose or the main thread. Work that predates the pipeline (existing branches and
issues) is not adopted into it. Inside a /one-shot run (.epf3/oneshot/<slug>.md reads running) the
run follows the pipeline skills itself: the user's /one-shot is their say-so for the chain.

SLASH COMMANDS IN A MESSAGE. A command's arguments are the rest of its own line and end at the
newline, whatever the harness passes as its arguments. The lines below it are free text: context
for that command, not arguments. A later line that starts with /<command> is the user typing
that command too: run the commands in the order given, each after the one before it finishes.
When the Skill tool will not start a (you type) skill named on a later line, read its
.claude/skills/<name>/SKILL.md and follow it with that line's arguments. When one stops on a
question, a gate or a failure, stop there and name the commands that did not run.

MODELS. A dispatch's model follows its kind of work: what it delivers, never how hard it looks.
  reasoning              a decision, ruling, review or root cause           -> opus
  implementation design  a plan, interfaces, a test design from a spec      -> opus
  information gathering  facts, search results, a digest to reason over     -> sonnet
  implementation         edits that carry out a settled design or finding   -> sonnet
Difficulty is not a kind of work: a hard implementation stays on sonnet. When it is hard because
the design is unsettled (what would unblock it is a decision the ticket and spec do not make),
that is a design gap: the ticket stops, the user is told, and the design is settled upstream as
implementation design work on opus, never by escalating the implementer.
Pipeline roles run on their pin and name a model only by a row of the model table (MODEL_TABLE in
guard-dispatch.py), which each prompt file that uses a row quotes. An ad hoc dispatch names its
model by the rubric: Plan opus (implementation design), research and Explore sonnet (information
gathering), claude-code-guide haiku, general-purpose by its task. Above sonnet it carries a line
`Work: reasoning` or `Work: design`; sonnet and haiku need none. A fork always runs on the
session's model, so use one only when the job needs this conversation's history; once a leaf job leaves
this thread (see MAIN THREAD), one a self-contained prompt can state goes to a named agent with a named model.

MAIN THREAD (this session only; subagents are the leaf workers, except the ticket orchestrator, the one subagent that dispatches other agents; it writes no code, tests, verdicts or reviews and runs the stage bookkeeping itself). This session reasons, designs, rules and talks to the user. Leaf work
(implementation, gathering, bookkeeping) expected to take more than about five tool calls goes
to a named agent: implementation to an implementer on a ticket, gathering to Explore or
general-purpose on sonnet, returning a digest of 300 words or less unless a document is asked
for. Gathering counts whoever reasons over it, this session included; reading the specific thing
a decision is about stays inline. "Where are we" is gathering: one Explore digest, judgement
here. Inline leaf work that passes five calls stops and hands the rest off, except a minidiff that passed its scope test (see
minidiff); nothing downgrades. A
dispatch this calls for that fails is reported, never run here. Commands whose output a ruling
rests on (a suite run, a check) stay here: they are evidence. The user's word on where work
runs wins.
READING. Read a file whole once, then Grep or Read by offset. A ledger: its last progress line
or the section you need. Long command output goes to a scratchpad file; tail or grep it.
WebFetch always with a narrowing prompt.
BOOKKEEPING. One operation, one Bash call: chain its gh and ledger writes (set -e, quiet
flags) and echo only a summary.
COMPACTING. A compaction summary keeps the run's slug, its ledger paths and the question
pending with the user; the ledgers hold the rest.

PERMISSIONS AND ANSWERS. When the user denies a permission prompt, stop and say what the call
was for; never route around the denial. While background work your answer needs is unfinished, do
not answer yet: send one full answer when it has ended, never a first answer and then updates.

SCRATCH. Remove scratch by its literal path (rm -r -- <scratchpad>/<dir>). Never rm -rf on a
shell variable ($S, $T): Claude Code's safety check refuses it, and only the user can approve."""


def git(cwd, *args):
    try:
        r = subprocess.run(["git", "-C", cwd, *args], capture_output=True, text=True, timeout=3)
        return r.stdout.strip() if r.returncode == 0 else ""
    except (OSError, subprocess.TimeoutExpired):
        return ""


def read_json(path):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def load_module(path, name):
    """A sibling hook script as a module; the skills are linked, so no __pycache__ is written."""
    sys.dont_write_bytecode = True
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise ImportError(path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@functools.lru_cache(maxsize=None)
def main_only(root):
    """Whether the repo takes work straight on main, by guard-git.py's list. False when the
    guard cannot be loaded: the brief then nags rather than hides a gap."""
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "ship", "hooks",
                        "guard-git.py")
    try:
        return load_module(path, "guard_git").main_only(root)
    except Exception:
        return False


def get_config_path():
    """Claude Code's config file, by guard-dispatch.py's get_config_path, the one copy. None
    when it cannot be loaded."""
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "guard-dispatch.py")
    try:
        return load_module(path, "guard_dispatch").get_config_path()
    except Exception:
        return None


def get_user_dir():
    """Claude Code's user directory, by guard-dispatch.py's get_user_dir, the one copy. None
    when it cannot be loaded."""
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "guard-dispatch.py")
    try:
        return load_module(path, "guard_dispatch").get_user_dir()
    except Exception:
        return None


def old_folders(root):
    """The old top-level working folders still in the main checkout, from the migration's table
    (sync-skills/migrate.py, the one place that names them); none when it cannot be loaded."""
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "sync-skills", "migrate.py")
    try:
        migrate = load_module(path, "migrate")
        return migrate.find_old_folders(migrate.PATHS.find_main_checkout(root))
    except Exception:
        return []


def gaps(root):
    out = []
    dirs = [d for d in (os.path.join(root, ".claude"), get_user_dir()) if d]
    missing = [a for a in AGENTS if not any(os.path.exists(os.path.join(d, "agents", a + ".md"))
                                            for d in dirs)]
    if missing:
        out.append("agents not installed: " + ", ".join(missing) + f" ({SETUP})")
    missing = [k for k in SKILLS
               if not any(os.path.exists(os.path.join(d, "skills", k, "SKILL.md"))
                          for d in dirs)]
    if missing:
        out.append("skills not installed: " + ", ".join(missing) + f" ({SETUP})")

    local = read_json(os.path.join(root, ".claude", "settings.local.json")) or {}
    missing = [k for k in REPLACED_SKILLS if k not in (local.get("skillOverrides") or {})]
    if missing:
        out.append("skillOverrides in .claude/settings.local.json lacks " + ", ".join(missing)
                   + ", so Claude Code's bundled /ship may answer instead of epf3's /ship "
                   f"({SETUP})")
    if "disableBundledSkills" not in local:
        out.append("disableBundledSkills is missing from .claude/settings.local.json, so the bundled "
                   f"/ship keeps the name even while switched off and epf3's /ship never loads ({SETUP})")

    if not os.environ.get("CLAUDE_CODE_SUBAGENT_MODEL"):
        out.append("no default subagent model: set CLAUDE_CODE_SUBAGENT_MODEL=sonnet in the env block "
                   "of your user-level Claude Code settings, so a dispatch that names no model runs "
                   "on sonnet instead of the session's model. Never set "
                   "CLAUDE_CODE_SUBAGENT_MODEL_FORCE: it overrides every pin and the model table")

    path = get_config_path()
    config = read_json(path) if path else None
    if config is not None and not any(config.get("projects", {}).get(p, {}).get("hasTrustDialogAccepted")
                                      for p in {root, os.path.realpath(root)}):
        out.append("this folder is not trusted, so Claude Code skips the agents' guard hooks here. "
                   "Start `claude` in it interactively once and accept the trust prompt")

    common = git(root, "rev-parse", "--git-common-dir")
    common = common if os.path.isabs(common) else os.path.join(root, common)
    manifest = read_json(os.path.join(common, "epf3-install.json")) or {}
    if manifest.get("mode") == "copy":
        head = git(manifest.get("skills_root", ""), "rev-parse", "HEAD")
        if head and head != manifest.get("commit"):
            out.append("the installed skills are copies older than the epf3-skills checkout; "
                       f"re-run {SETUP}")

    if os.path.exists(os.path.join(root, ".pre-commit-config.yaml")):
        hook = os.path.join(common, "hooks", "pre-commit")
        body = open(hook, encoding="utf-8", errors="replace").read() if os.path.exists(hook) else ""
        if "prek" not in body and "pre-commit" not in body:
            out.append(f"commit gate config present but not installed in .git/hooks ({SETUP})")
    else:
        out.append("not onboarded: no .pre-commit-config.yaml (/setup-skills onboard)")
    if not main_only(root) and not git(root, "branch", "-r", "--list", "origin/development"):
        out.append("not onboarded: no origin/development, the integration branch "
                   "(/setup-skills onboard)")
    claude_md = os.path.join(root, "CLAUDE.md")
    if not (os.path.exists(claude_md) and "## Agent workflow" in open(claude_md, encoding="utf-8",
                                                                        errors="replace").read()):
        out.append("not onboarded: no Agent workflow block in CLAUDE.md (/setup-skills onboard)")
    old = old_folders(root)
    if old:
        out.append(f"old working folders present ({', '.join(old)}): run /sync-skills, which moves them "
                   "under the working root; until then no skill or hook reads them")
    return out


def status_of(full):
    """The last Status: line in a ledger, or ''. A ledger from before the header grammar keeps its
    status in the report at the end, below any quoted ticket text; a current one has only the
    header line, so the last is also the first."""
    last = ""
    with open(full, encoding="utf-8", errors="replace") as f:
        for line in f:
            if line.lower().startswith(("status:", "**status**")):
                last = line.split(":", 1)[-1].strip()
    return last


def merged_tickets(path):
    """Ticket numbers whose ship ledger in the folder `path` reads done after merge: their chain is
    finished."""
    if not os.path.isdir(path):
        return set()
    return {name[:-3] for name in os.listdir(path)
            if name.endswith(".md") and name[:-3].isdigit()
            and status_of(os.path.join(path, name)).lower().startswith("done after merge")}


def find_shipped_tickets(root, path):
    """Ticket numbers whose chain is over: their ship ledger in the folder `path` reads done after
    merge, or an integration branch carries a `Closes:` trailer for them, whatever a stale ledger
    still reads. A ticket with a local branch is not shipped by the trailer alone: ship deletes the
    branch after the merge, once the done comment is written, so the branch is an after-merge run to
    finish or the new branch of a reopened ticket."""
    refs = git(root, "for-each-ref", "--format=%(refname)", *INTEGRATION_REFS).split()
    closed = git(root, "log", *refs, "--grep=^Closes: #",
                 "--format=%(trailers:key=Closes,valueonly)", "--") if refs else ""
    branches = git(root, "for-each-ref", "--format=%(refname)", "refs/heads/")
    return merged_tickets(path) | (set(re.findall(r"#(\d+)", closed))
                                   - set(re.findall(r"/(\d+)-", branches)))


def ledgers(root):
    """Ledgers changed in the last RECENT_DAYS days, newest first, with their age. A shipped
    ticket's chain ledgers are left out, and its diagnose ledger when that reads green, the status
    diagnose hands to ship; any other status there is a new diagnosis of a reopened bug. A
    ledger whose status is finished (FINISHED) is left out, an epic ledger (`epic-<e>.md`)
    included, but not a stage before ship: a done one is where the next stage resumes. Ship's
    merge-message file is never listed."""
    now = time.time()
    rows = []
    here = os.path.dirname(os.path.abspath(__file__))
    paths = load_module(os.path.join(here, "paths.py"), "paths")
    main = paths.find_main_checkout(root)
    shipped = find_shipped_tickets(root, os.path.join(main, paths.FOLDERS["ship"]))
    for skill in LEDGER_SKILLS:
        d = paths.FOLDERS[skill]
        path = os.path.join(main, d)
        if not os.path.isdir(path):
            continue
        for name in sorted(os.listdir(path)):
            full = os.path.join(path, name)
            if (not name.endswith(".md") or name == "index.md" or name.endswith(".merge.md")
                    or not os.path.isfile(full)):
                continue
            age = (now - os.path.getmtime(full)) / 86400
            if age > RECENT_DAYS:
                continue
            ticket = name.split(".", 1)[0]
            if skill in CHAIN_SKILLS and ticket in shipped:
                continue
            status = status_of(full)
            state = status.strip(" *").lower()
            resumes = skill in CHAIN_SKILLS - {"ship"} and not name.startswith("epic-")
            if not resumes and state.startswith(FINISHED):
                continue
            if skill == "diagnose" and ticket in shipped and state.startswith("green at"):
                continue
            rows.append((age, f"  {d}/{name} ({age:.0f}d)" + (f" - {status[:60]}" if status else "")))
    return [row for _, row in sorted(rows, key=lambda r: r[0])]


def unfinished_dispatches(root):
    """Sessions with work a restart cut off, from the dispatch journal. Never raises."""
    here = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "recover", "hooks")
    try:
        sys.dont_write_bytecode = True  # the skills are linked: no __pycache__ in this checkout
        sys.path.insert(0, here)
        import journal
        return journal.brief_lines(root)
    except Exception:
        return []
    finally:
        if sys.path and sys.path[0] == here:
            sys.path.pop(0)


def sweep_repo(root, session):
    """Cleanup of what is provably safe to remove, then the leftover listing; the sweep's line and
    the listing, "" for each when there is nothing to say. Both share one deadline of BUDGET from
    now and the repo's main_only. sweep.py never raises, and a copy that cannot load is skipped like
    a step that errors."""
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "sweep.py")
    try:
        sweep = load_module(path, "sweep")
        deadline = time.time() + sweep.BUDGET
        line = sweep.sweep(root, session, main_only=main_only(root), deadline=deadline)
        return line, sweep.list_leftovers(root, main_only(root), deadline)
    except Exception:
        return "", ""


def get_busy_line():
    """The busy line when the machine is busy or strained, else None: a calm machine, or any
    failure to read it, says nothing."""
    here = os.path.dirname(os.path.abspath(__file__))
    try:
        return load_module(os.path.join(here, "machine.py"), "machine").read_busy_line()
    except Exception:
        return None


def fit_lines(lines, note, counted=lambda line: True):
    """The lines joined, within LIMIT: what does not fit is dropped from the end and `note`, told
    how many of the dropped lines `counted` picks, closes the text."""
    text = "\n".join(lines)
    kept = len(lines)
    while len(text) > LIMIT:
        kept -= 1
        text = "\n".join(lines[:kept] + [note.format(sum(map(counted, lines[kept:])))])
    return text


def runs_text(root, source):
    """The unfinished dispatches and the ledgers in flight, or "" when there are none."""
    lines = []
    cut = unfinished_dispatches(root)
    if cut:
        lines.append("UNFINISHED DISPATCHES. Subagents or workflow runs that a VS Code restart, "
                     "crash or /pause cut off. Tell the user to type /recover; never recover on "
                     "your own.")
        lines += cut
    rows = ledgers(root)
    if rows:
        lines.append("LEDGERS IN FLIGHT. Context was compacted: re-read the ledger of the run you "
                     "were in before your next action; do not redo what it records as done."
                     if source == "compact" else f"LEDGERS IN FLIGHT (last {RECENT_DAYS} days):")
        lines += rows
    # Every run line is indented; the two headings are not, so they are not counted.
    return fit_lines(lines, "  ({} more not listed)", lambda line: line.startswith("  "))


def rules_text(root, session):
    """The lanes, then what this repo and machine are short of; the leftovers go last, so they are
    what a text over LIMIT loses."""
    parts = [LANES]
    swept, leftovers = sweep_repo(root, session)
    if swept:
        parts.append(swept)
    branch = git(root, "branch", "--show-current")
    if branch in PROTECTED and not main_only(root):
        parts.append(f"BRANCH: this checkout is on {branch}, the protected branch. Nothing is "
                     "committed here; work lands on development or a ticket branch.")
    found = gaps(root)
    if found:
        parts.append("GAPS (say so before running a skill that needs what is missing):\n"
                     + "\n".join("  - " + g for g in found))
    busy = get_busy_line()
    if busy:
        parts.append(busy)
    if leftovers:
        parts.append(leftovers)
    return fit_lines("\n\n".join(parts).split("\n"), "  ({} more lines left out)")


def main():
    if os.environ.get("EPF3_HOOKS") == "off":
        return
    try:
        event = json.load(sys.stdin)
    except ValueError:
        event = {}
    cwd = os.environ.get("CLAUDE_PROJECT_DIR") or event.get("cwd") or os.getcwd()
    root = git(cwd, "rev-parse", "--show-toplevel")
    if not root or "github.com" not in git(root, "remote", "get-url", "origin"):
        return

    if sys.argv[1:] == ["--runs"]:
        text = runs_text(root, event.get("source"))
    else:
        text = rules_text(root, event.get("session_id"))
    if text:
        print(json.dumps({"hookSpecificOutput": {
            "hookEventName": "SessionStart",
            "additionalContext": text,
        }}))


if __name__ == "__main__":
    main()
