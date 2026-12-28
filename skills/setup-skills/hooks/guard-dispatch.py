#!/usr/bin/env python3
"""PreToolUse guard on Agent: pipeline work goes to its own agent, and a
guarded agent only runs where its guards will fire.

Every dispatching skill says "a missing install stops the skill; never fall
back to general-purpose or the main thread". That is prose. This makes it
mechanical, for six cases:

1. A pipeline payload sent to a general agent. A dispatch prompt that names a
   pipeline ledger (.epf3/implement/, .epf3/ship/, ...) that exists is pipeline work; a
   placeholder in prose (.epf3/ship/N.diff) is only a mention. And a
   general-purpose agent holds Edit: a reviewer that can write fixes instead of
   reporting, and a test author that can read the code is not blind.
   .epf3/brainstorm/ is left out on purpose: brainstorm hands its ledger to
   research, which runs in a general agent by design.
2. A guarded agent (implementer, test-author, debugger, ui-tester, the clean-room
   agents) whose guard script is missing, with no python to run it, or in a repo
   wired before guards.py, which runs the implementer's, test-author's and ui-tester's guards.
   The harness runs such an agent unguarded and says nothing.
3. A guarded agent in a repo whose folder is not trusted. Claude Code skips the
   hooks of an untrusted folder, and says so only in the debug log (checked 2026-09-17: trust is per exact folder, not
   inherited from a parent, and a linked agent is judged by the repo folder).
4. A model the model table does not license. A pipeline role runs on its pin
   (the model: in its frontmatter). A dispatch naming another model needs a
   `Model row: <row>` line naming a row of MODEL_TABLE for that role and that
   model; the implementer never runs below sonnet (implement D13). An ad hoc
   dispatch naming a model above sonnet needs `Work: reasoning` or
   `Work: design`, the two kinds of work the rubric puts on Opus. The guard
   checks that label and model agree, never whether the label is true, and
   ignores a label nothing needs. Every other model is allowed.
5. A build-lane agent dispatched from a clean room's dirty session. A session
   that ran `: cleanroom-open <slug>` has read the original, and the clean-room
   quarantine guard lets it through; the build lane has to run from a new
   session, where that guard applies. Clean-mode quarantines only.
6. A dispatch that asks for `isolation: worktree`, whoever sends it and whatever it dispatches.
   epf3 makes every worktree itself, under the worktree root and named after its branch, so one
   Claude Code makes under .claude/worktrees/ is outside every rule that finds and cleans
   worktrees. This case is checked first, so no other rule can let the call through.

Every case runs at every orchestration level. The caller is the agent_type the
harness puts in the hook input, never text in the prompt. From the main thread (no
agent_type) the rules above stand, and a ticket-orchestrator dispatch is allowed
even when it names its ticket's ledgers, on its Sonnet pin alone. Inside a
ticket-orchestrator only ORCHESTRATOR_ALLOWS may be dispatched; a pipeline role
holds no Agent tool, so any dispatch from one is refused as a backstop.

Installed by setup-skills. Reads the hook JSON on stdin; prints a deny
decision or nothing.
"""
import importlib.util
import json
import os
import re
import shutil
import sys

GENERAL = {"general-purpose", "claude", "fork", "Plan", ""}
OWNER = {
    "implement": "implementer",
    "implement-tests": "test-author",
    "run-tests": "test-triager, implementer or test-author",
    "ship": "ship-reviewer, visual-reviewer, ui-tester, implementer or test-author",
    "diagnose": "debugger or ship-reviewer",
    "experiment": "experimenter",
}
GUARD_SCRIPTS = {
    "implementer": ["implement-tests/hooks/guard-implementer-tests.py"],
    "test-author": ["implement-tests/hooks/guard-test-author.py",
                    "implement-tests/hooks/check-test-hygiene.py"],
    "debugger": ["diagnose/hooks/check-debug-tags.py"],
    "ui-tester": ["ship/hooks/guard-tester.py"],
    "clean-room-documenter": ["clean-room/hooks/guard-quarantine.py"],
    "clean-room-reviewer": ["clean-room/hooks/guard-quarantine.py"],
}
BUILD_LANE = {"implementer", "test-author", "test-triager", "ship-reviewer", "visual-reviewer",
              "debugger", "ui-tester"}
CLEANROOM = os.environ.get("EPF3_CLEANROOM_HOME") or os.path.join(os.path.expanduser("~"), ".cleanroom")
# The pipeline roles: the one copy, which recover's journal loads too.
PIPELINE = {"implementer", "test-author", "test-triager", "ship-reviewer", "visual-reviewer",
            "spec-reviewer", "debugger", "experimenter", "clean-room-documenter",
            "clean-room-reviewer", "ui-tester"}
ORCHESTRATOR = "ticket-orchestrator"
ORCHESTRATOR_ALLOWS = {"implementer", "test-author", "test-triager", "ship-reviewer",
                       "visual-reviewer", "ui-tester", "Explore"}
# The model table: the only dispatch kinds that name a model. Row -> (roles, named model).
MODEL_TABLE = {
    "implementer escalation": ({"implementer"}, "opus"),
    "run-tests escalation": ({"implementer", "test-author"}, "opus"),
    "review step-down": ({"ship-reviewer"}, "sonnet"),
    "repair step-down": ({"test-author"}, "sonnet"),
}
FLOOR = {"implementer": "sonnet"}
RANK = {"haiku": 0, "sonnet": 1, "opus": 2, "fable": 3}
ROW_LINE = re.compile(r"^[ \t>*-]*Model row:[ \t]*(.+?)[ \t]*$", re.M | re.I)
WORK_LINE = re.compile(r"^[ \t>*-]*Work:[ \t]*(reasoning|design)[ \t]*$", re.M | re.I)
FIX = "Run setup-skills for this repo (python3 <epf3-skills>/skills/setup-skills/setup.py)."
HERE = os.path.dirname(os.path.abspath(__file__))


def deny(reason):
    print(json.dumps({"hookSpecificOutput": {
        "hookEventName": "PreToolUse",
        "permissionDecision": "deny",
        "permissionDecisionReason": reason,
    }}))
    sys.exit(0)


def get_config_path():
    """Claude Code's user config file: CLAUDE_CONFIG_DIR, else the home directory, plus
    .claude.json. The one place this path is built; the other hooks and setup load it."""
    return os.path.join(os.environ.get("CLAUDE_CONFIG_DIR") or os.path.expanduser("~"), ".claude.json")


def get_user_dir():
    """Claude Code's user directory, holding the user's settings.json, agents and skills:
    CLAUDE_CONFIG_DIR, which stands in for ~/.claude itself, else ~/.claude. The one place
    this path is built; the other hooks and setup load it."""
    return os.environ.get("CLAUDE_CONFIG_DIR") or os.path.join(os.path.expanduser("~"), ".claude")


def trusted(root):
    try:
        with open(get_config_path(), encoding="utf-8") as f:
            projects = json.load(f).get("projects", {})
    except (OSError, ValueError):
        return True  # cannot tell; the brief reports it, and a dispatch is not blocked on a guess
    return any(projects.get(p, {}).get("hasTrustDialogAccepted") for p in {root, os.path.realpath(root)})


def runs_agent_guards(root):
    """False for a repo wired before guards.py: it still calls this guard, and the agents' own
    frontmatter no longer wires theirs."""
    try:
        with open(os.path.join(root, ".claude", "settings.local.json"), encoding="utf-8") as f:
            wired = f.read()
    except OSError:
        return True
    return "guard-dispatch.py" not in wired or "guards.py" in wired


def dirty_in(session):
    """The clean-mode quarantine this session is registered with, or None."""
    try:
        slugs = sorted(os.listdir(CLEANROOM))
    except OSError:
        return None
    for slug in slugs:
        q = os.path.join(CLEANROOM, slug)
        try:
            with open(os.path.join(q, "sessions"), encoding="utf-8") as f:
                if session not in {line.strip() for line in f}:
                    continue
        except OSError:
            continue
        try:
            with open(os.path.join(q, "manifest.json"), encoding="utf-8") as f:
                mode = json.load(f).get("mode", "clean")
        except (OSError, ValueError):
            mode = "clean"
        if mode == "clean":
            return slug
    return None


def family(model):
    """The model family a name or ID belongs to (haiku, sonnet, opus, fable), or None."""
    model = (model or "").lower()
    return next((f for f in RANK if f in model), None)


def pin(kind, root):
    """The family in the role's frontmatter model:, from the repo's agents, then the user's.
    None when no definition is found or it names no family (inherit, or nothing)."""
    for d in (os.path.join(root, ".claude", "agents"), os.path.join(get_user_dir(), "agents")):
        try:
            with open(os.path.join(d, kind + ".md"), encoding="utf-8") as f:
                text = f.read(8000)
        except OSError:
            continue
        front = text.split("\n---", 1)[0] if text.startswith("---") else ""
        m = re.search(r"^model:[ \t]*(\S+)", front, re.M)
        return family(m.group(1)) if m else None
    return None


def model_check(kind, named, prompt, root):
    """The deny reason for a model the table does not license, or None."""
    if kind in PIPELINE:
        floor = FLOOR.get(kind)
        if floor and RANK[named] < RANK[floor]:
            return f"{kind} never runs below {floor} (implement D13). Dispatch with {floor} or higher."
        own = pin(kind, root)
        if own is None or named == own:
            return None  # an unknown pin is not refused on a guess; naming the pin is not leaving it
        cited = ROW_LINE.search(prompt)
        row = cited.group(1).strip() if cited else None
        roles, licensed = MODEL_TABLE.get((row or "").lower(), (set(), None))
        if kind in roles and licensed == named:
            return None
        valid = ", ".join(f"'{r}' ({model})" for r, (rs, model) in MODEL_TABLE.items()
                          if kind in rs) or "none"
        cited = f"cites 'Model row: {row}', which does not license it" if cited else \
            "has no 'Model row:' line"
        return (f"{kind} is pinned to {own}; this dispatch names {named} and {cited}. Rows for "
                f"{kind}: {valid}. Dispatch on the pin, or add the 'Model row: <row>' line the "
                "skill's prompt file quotes when that row's condition holds.")
    if RANK[named] > RANK["sonnet"] and not WORK_LINE.search(prompt):
        return (f"This ad hoc dispatch names {named} without a 'Work: reasoning' or 'Work: design' "
                "line. Only those two kinds of work run above sonnet (the rubric in the session "
                "brief); add the line that is true, or dispatch on sonnet, which needs none.")
    return None


def named_ledger(prompt, roots):
    """(pipeline, its folder) of the first ledger the prompt names that exists on disk, read as
    the whole path token around the match, relative paths against each root."""
    sys.dont_write_bytecode = True  # the skills are linked: no __pycache__ in this checkout
    spec = importlib.util.spec_from_file_location("paths", os.path.join(HERE, "paths.py"))
    paths = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(paths)
    pipelines = {paths.FOLDERS[name]: name for name in OWNER}
    ledger = re.compile(r"(^|[\s`'\"/(])(" + "|".join(map(re.escape, pipelines))
                        + r")/[\w.-]+\.(md|diff)")
    for m in ledger.finditer(prompt):
        start = m.start(2)
        while start > 0 and prompt[start - 1] not in " \t\n`'\"(":
            start -= 1
        path = os.path.expanduser(prompt[start:m.end()])
        candidates = [path] if os.path.isabs(path) else [os.path.join(r, path) for r in roots if r]
        if any(os.path.isfile(c) for c in candidates):
            return pipelines[m.group(2)], m.group(2)
    return None, None


def main():
    try:
        event = json.load(sys.stdin)
    except ValueError:
        return
    if event.get("tool_name") not in ("Agent", "Task"):
        return
    ti = event.get("tool_input") or {}
    kind = (ti.get("subagent_type") or "").split(":")[-1]
    prompt = ti.get("prompt") or ""

    if ti.get("isolation") == "worktree":
        deny("isolation: worktree is refused in every dispatch. epf3 makes the worktree itself, "
             "with `git worktree add` under the worktree root and named after its branch with "
             "each / replaced by -, and the prompt hands the agent its absolute path. Make the "
             "worktree, then dispatch again without isolation.")

    root = os.environ.get("CLAUDE_PROJECT_DIR") or event.get("cwd") or os.getcwd()
    named = family(ti.get("model"))
    caller = (event.get("agent_type") or "").split(":")[-1]

    if caller in PIPELINE:
        deny(f"{caller} is a pipeline role and dispatches nothing; it hands back one report. "
             f"This dispatch of '{kind or 'the default agent'}' is refused.")
    if caller == ORCHESTRATOR and kind not in ORCHESTRATOR_ALLOWS:
        deny(f"A {ORCHESTRATOR} dispatches only {', '.join(sorted(ORCHESTRATOR_ALLOWS))}; "
             f"'{kind or 'the default agent'}' is refused whatever the prompt says. End the run "
             "with a referral that quotes this denial.")
    if kind == ORCHESTRATOR:
        if caller:
            deny(f"{ORCHESTRATOR} is dispatched from the main thread only; '{caller}' is a "
                 "subagent and cannot dispatch one (two levels exactly). End the run with a "
                 "referral that asks the main thread to dispatch it.")
        own = pin(ORCHESTRATOR, root)
        if named and own and named != own:
            deny(f"{ORCHESTRATOR} is pinned to {own} and no model-table row applies to it; this "
                 f"dispatch names {named}. Dispatch it on its pin.")
        return

    if kind in GENERAL:
        pipeline, folder = named_ledger(prompt, (event.get("cwd"), os.environ.get("CLAUDE_PROJECT_DIR")))
        if pipeline:
            deny(f"This dispatch names a {folder}/ ledger, which is pipeline work, and sends it to "
                 f"'{kind or 'the default agent'}'. Dispatch the pipeline agent the skill names "
                 f"({OWNER[pipeline]}). If it is not installed, stop and report it. {FIX}")
        if named:
            reason = model_check(kind, named, prompt, root)
            if reason:
                deny(reason)
        return

    scripts = GUARD_SCRIPTS.get(kind)
    if scripts:
        skills = os.path.join(root, ".claude", "skills")
        absent = [s for s in scripts if not os.path.exists(os.path.join(skills, s))]
        if absent:
            deny(f"{kind} would run without its guards: {', '.join(absent)} missing under "
                 f"{skills}. {FIX}")
        if not (shutil.which("python3") or shutil.which("python")):
            deny(f"{kind} would run without its guards: neither python3 nor python is on the PATH "
                 "its hooks use.")
        if not runs_agent_guards(root):
            deny(f"{kind} would run without its guards: .claude/settings.local.json wires an older "
                 f"install, with no guards.py. {FIX}")
        if not trusted(root):
            deny(f"{kind} would run without its guards: Claude Code skips the repo's hooks when the "
                 "folder is not trusted. Start `claude` in the repo once and accept the trust "
                 "prompt, then dispatch again.")

    session = event.get("session_id")
    if kind in BUILD_LANE and session:
        slug = dirty_in(session)
        if slug:
            deny(f"This session ran the clean room '{slug}' and has read the original, so it cannot "
                 f"dispatch {kind}. Start a new session in this repo and run the build lane there; "
                 "the quarantine guard keeps that one clean.")

    if named:
        reason = model_check(kind, named, prompt, root)
        if reason:
            deny(reason)


if __name__ == "__main__":
    main()
