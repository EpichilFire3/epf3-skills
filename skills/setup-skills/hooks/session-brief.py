#!/usr/bin/env python3
"""SessionStart hook (startup, resume, clear, compact): the lanes, what the
install or the repo is missing, and the ledgers in flight, injected as context.

Three failures it exists to prevent:

1. The wrong lane. Thirteen skills are user-invoked only, so the model cannot
   start them; it can only tell the user which command to type. The lane table
   is how it knows which one.
2. A silent gap. A missing agent, an untrusted folder (Claude Code then skips
   the agents' guard hooks), stale copies, no commit gate: none of them warns
   anybody on its own.
3. A lost place after compaction. The ledgers survive /compact and the
   conversation does not; the brief names the ones in flight so the model
   re-reads them instead of redoing finished work.

In a switchboard run (SB_RUN_ID set) it prints a terse brief instead: no
lane table, which the run's prompt makes moot, only the gaps that would break
an unattended run, and only the ledgers of the run's ticket (SB_TICKET), or
without one the ledgers in flight. No ages and no clock: the brief sits early
in the prompt, and the same repo state has to give the same bytes, or every
run misses the prompt cache.

Installed by setup-skills. Prints nothing outside a git checkout with a
GitHub origin, or when EPF3_HOOKS=off. Reads the hook JSON on stdin;
never blocks.
"""
import json
import os
import re
import shutil
import subprocess
import sys
import time

PROTECTED = {"main"}
# Repos that take commits straight on main.
MAIN_ONLY_REPOS = {"epf3-skills"}
LEDGER_DIRS = [".brainstorm", ".implement", ".implement-tests", ".run-tests", ".ship",
               ".diagnose", ".experiment", ".wizard", ".devops"]
AGENTS = ["Explore", "spec-reviewer", "experimenter", "implementer", "test-author",
          "test-triager", "ship-reviewer", "debugger", "clean-room-documenter",
          "clean-room-reviewer"]
SKILLS = ["brainstorm", "clean-room", "diagnose", "implement", "implement-tests",
          "manage-tickets", "run-tests", "ship", "to-spec", "to-tickets"]
RECENT_DAYS = 14
SETUP = "python3 <epf3-skills>/skills/setup-skills/setup.py"

LANES = """\
EPF3 LANES. Pick the lane before touching code. Commands marked (you type) are
user-invoked only: recommend the exact command and stop; do not do the skill's work inline.

  bug, log, stack trace, failure in done work  -> /diagnose <#n|path|text>   (you type)
  small change to a flow that exists           -> minidiff  (bounces to /brainstorm)
  anything else to build                       -> /brainstorm (you type) -> to-spec
                                                  -> /to-tickets -> /implement <n>
                                                  -> /implement-tests <n> -> /run-tests <n>
                                                  -> /ship <n>                (all you type)
  two options, decidable by measurement        -> experiment
  unfamiliar ground, "does this exist"         -> research
  port code to another language, or rebuild
  code whose licence we cannot take            -> /clean-room <source> [--clean] (you type)
  Dockerfile, compose, Jenkins, k8s, deploy,
  restart, rollback, health, promote, tag      -> devops
  a step only a person can do                  -> /wizard <task>               (you type)
  where does X live                            -> Explore (reads the recon map)
  ticket bookkeeping                           -> manage-tickets
  install or onboard this repo                 -> /setup-skills                (you type)
  pull the skills and apply what changed       -> /sync-skills                 (you type)
  a concern about a skill, agent or hook       -> /feedback <concern>          (you type)

Pipeline roles run only in their own agents (implementer, test-author, test-triager,
ship-reviewer, spec-reviewer, experimenter, debugger, clean-room-documenter,
clean-room-reviewer). A missing agent is an install gap to report, never a reason to use
general-purpose or the main thread. Work that predates the pipeline (existing branches and
issues) is not adopted into it."""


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


def gaps(root, harness=False):
    out = []
    claude = os.path.join(root, ".claude")
    home = os.path.join(os.path.expanduser("~"), ".claude")
    missing = [a for a in AGENTS if not any(os.path.exists(os.path.join(d, "agents", a + ".md"))
                                            for d in (claude, home))]
    if missing:
        out.append("agents not installed: " + ", ".join(missing) + f" ({SETUP})")
    missing = [k for k in SKILLS + (["harness-mode"] if harness else [])
               if not any(os.path.exists(os.path.join(d, "skills", k, "SKILL.md"))
                          for d in (claude, home))]
    if missing:
        out.append("skills not installed: " + ", ".join(missing) + f" ({SETUP})")

    config = read_json(os.path.join(os.environ.get("CLAUDE_CONFIG_DIR") or os.path.expanduser("~"),
                                    ".claude.json"))
    if config is not None and not any(config.get("projects", {}).get(p, {}).get("hasTrustDialogAccepted")
                                      for p in {root, os.path.realpath(root)}):
        out.append("this folder is not trusted, so Claude Code skips the agents' guard hooks here. "
                   "Start `claude` in it interactively once and accept the trust prompt")
    if harness:
        if not git(root, "branch", "-r", "--list", "origin/development"):
            out.append("no origin/development: ticket branches start from it (/setup-skills onboard)")
        if not shutil.which("sb"):
            out.append("sb is not on the PATH: a gate in this run ends with `Blocked: sb missing` "
                       "(harness-mode/gates.md)")
        return out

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
    if not git(root, "branch", "-r", "--list", "origin/development"):
        out.append("not onboarded: no origin/development, the integration branch "
                   "(/setup-skills onboard)")
    claude_md = os.path.join(root, "CLAUDE.md")
    if not (os.path.exists(claude_md) and "## Agent workflow" in open(claude_md, encoding="utf-8",
                                                                        errors="replace").read()):
        out.append("not onboarded: no Agent workflow block in CLAUDE.md (/setup-skills onboard)")
    return out


def ledgers(root, harness=False, ticket=""):
    """Recent ledgers with their age; in harness mode no age, and with a ticket
    only that ticket's ledgers, whatever their age."""
    now = time.time()
    rows = []
    for d in LEDGER_DIRS:
        path = os.path.join(root, d)
        if not os.path.isdir(path):
            continue
        for name in sorted(os.listdir(path)):
            full = os.path.join(path, name)
            if not name.endswith(".md") or name == "index.md" or not os.path.isfile(full):
                continue
            age = (now - os.path.getmtime(full)) / 86400
            if age > RECENT_DAYS and not ticket:
                continue
            status = ""
            with open(full, encoding="utf-8", errors="replace") as f:
                head = f.read(4000)
            if ticket and not (re.match(rf"{ticket}(\D|$)", name[:-3])
                               or re.search(rf"#{ticket}(?!\d)", head)):
                continue
            for line in head.splitlines():
                if line.lower().startswith(("status:", "**status**")):
                    status = " - " + line.split(":", 1)[-1].strip()[:60]
                    break
            rows.append(f"  {d}/{name}{'' if harness else f' ({age:.0f}d)'}{status}")
    return sorted(rows) if harness else rows


def harness_brief(root, source):
    """The brief for a switchboard run. Deterministic for a given repo state."""
    ticket = os.environ.get("SB_TICKET", "").lstrip("#")
    ticket = ticket if ticket.isdigit() else ""
    parts = ["HARNESS RUN (SB_RUN_ID is set): follow the harness-mode skill."]
    found = gaps(root, harness=True)
    if found:
        parts.append("GAPS that break this run (report them; do not work around them):\n"
                     + "\n".join("  - " + g for g in found))
    rows = ledgers(root, harness=True, ticket=ticket)
    if rows:
        lead = (f"LEDGERS FOR #{ticket}:" if ticket else f"LEDGERS IN FLIGHT (last {RECENT_DAYS} days):")
        if source == "compact":
            lead += " Context was compacted: re-read the one this run is in before the next action."
        parts.append(lead + "\n" + "\n".join(rows))
    return "\n\n".join(parts)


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

    if os.environ.get("SB_RUN_ID"):
        print(json.dumps({"hookSpecificOutput": {
            "hookEventName": "SessionStart",
            "additionalContext": harness_brief(root, event.get("source")),
        }}))
        return

    parts = [LANES]
    branch = git(root, "branch", "--show-current")
    origin = git(root, "remote", "get-url", "origin").removesuffix(".git")
    if branch in PROTECTED and re.split(r"[/:]", origin)[-1] not in MAIN_ONLY_REPOS:
        parts.append(f"BRANCH: this checkout is on {branch}, the protected branch. Nothing is "
                     "committed here; work lands on development or a ticket branch.")
    found = gaps(root)
    if found:
        parts.append("GAPS (say so before running a skill that needs what is missing):\n"
                     + "\n".join("  - " + g for g in found))
    rows = ledgers(root)
    if rows:
        lead = ("LEDGERS IN FLIGHT. Context was compacted: re-read the ledger of the run you were in "
                "before your next action; do not redo what it records as done."
                if event.get("source") == "compact" else f"LEDGERS IN FLIGHT (last {RECENT_DAYS} days):")
        parts.append(lead + "\n" + "\n".join(rows))

    print(json.dumps({"hookSpecificOutput": {
        "hookEventName": "SessionStart",
        "additionalContext": "\n\n".join(parts),
    }}))


if __name__ == "__main__":
    main()
