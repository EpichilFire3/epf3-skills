#!/usr/bin/env python3
"""PreToolUse: every guard of one tool call, in one process.

Wired by setup-skills as the only PreToolUse entry. A process per guard meant a process start and a
time limit per guard, and on a loaded machine the limits ran out and the calls went through
unguarded. GUARDS says which guard watches which tool; AGENT_GUARDS adds the guards of one
subagent, by the hook input's agent_type, which the agents' frontmatter used to wire.

Each guard is its own script, run as it runs alone: its main() with the hook input on stdin and
its stdout captured. A guard that crashes gives no verdict and the others still decide; any deny
wins. Reads the hook JSON on stdin; prints one hook decision or nothing.
"""
import contextlib
import importlib.util
import io
import json
import os
import sys

# Seconds. The agents' frontmatter guards ran on Claude Code's default of 600.
TIMEOUT = 660
SKILLS = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
FILE_TOOLS = {"Read", "Grep", "Glob", "Bash", "Edit", "Write", "NotebookEdit"}
GUARDS = [
    ({"Bash"}, "ship/hooks/guard-git.py"),
    ({"Bash"}, "setup-skills/hooks/suite-advice.py"),
    ({"Agent", "Task"}, "setup-skills/hooks/guard-dispatch.py"),
    ({"Agent", "Task", "Workflow"}, "setup-skills/hooks/guard-limits.py"),
    (FILE_TOOLS | {"WebFetch", "WebSearch"}, "clean-room/hooks/guard-quarantine.py"),
    ({"Agent", "Task", "SubagentHandback"}, "recover/hooks/journal.py"),
]
AGENT_GUARDS = {
    "implementer": [({"Edit", "Write", "NotebookEdit"},
                     "implement-tests/hooks/guard-implementer-tests.py")],
    "test-author": [(FILE_TOOLS, "implement-tests/hooks/guard-test-author.py")],
    "ui-tester": [({"Bash", "Read"}, "ship/hooks/guard-tester.py")],
}


def run_guard(path, raw):
    """What the guard at `path` printed for this hook input, as parsed hookSpecificOutput
    objects; none when it crashes."""
    spec = importlib.util.spec_from_file_location(
        os.path.basename(path)[:-len(".py")].replace("-", "_"), path)
    out, err = io.StringIO(), io.StringIO()
    stdin, argv = sys.stdin, sys.argv
    sys.stdin, sys.argv = io.StringIO(raw), [path]
    try:
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            try:
                module = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(module)
                code = module.main()
            except SystemExit as exc:
                code = exc.code
    except Exception:  # hooks fail open: this guard says nothing, the others still decide
        return []
    finally:
        sys.stdin, sys.argv = stdin, argv
    if code == 2:  # the other refusal form of a hook
        return [{"permissionDecision": "deny", "permissionDecisionReason": err.getvalue().strip()}]
    if code:
        return []
    found = []
    for line in out.getvalue().splitlines():
        try:
            found.append(json.loads(line)["hookSpecificOutput"])
        except (ValueError, KeyError, TypeError):
            continue
    return found


def main():
    raw = sys.stdin.read()
    try:
        event = json.loads(raw)
        tool = event.get("tool_name")
        agent = str(event.get("agent_type") or "").split(":")[-1]
    except (ValueError, AttributeError):
        return
    sys.dont_write_bytecode = True  # the skills are linked: no __pycache__ in this checkout
    verdicts = []
    for tools, rel in GUARDS + AGENT_GUARDS.get(agent, []):
        path = os.path.join(SKILLS, rel)
        if tool in tools and os.path.exists(path):
            verdicts += run_guard(path, raw)
    reasons = [v.get("permissionDecisionReason", "") for v in verdicts
               if v.get("permissionDecision") == "deny"]
    context = [v["additionalContext"] for v in verdicts if v.get("additionalContext")]
    answer = {}
    if reasons:
        answer["permissionDecision"] = "deny"
        answer["permissionDecisionReason"] = "\n\n".join(reasons)
    if context:
        answer["additionalContext"] = "\n\n".join(context)
    if answer:
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", **answer}}))


if __name__ == "__main__":
    main()
