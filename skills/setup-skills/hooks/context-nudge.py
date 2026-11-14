#!/usr/bin/env python3
"""Advisory context nudge: when a main-thread turn ends with the context at 400k or more, tells the
user (never the model) that /clear before new work would pay. Stop hook; it never blocks the stop.

The size is the transcript's last usage record: input + cache-read + cache-creation tokens. After a
nudge at size S the next needs S + 100k, unless the size fell under 400k since (a /clear or a
compaction), which re-arms it. Silent while background work this session started is running, and in
a /one-shot run. State is one file per session under the epf3 state directory, pruned after 30
days. Every failure exits 0 with no output. Installed by setup-skills.
"""
import glob
import importlib.util
import json
import os
import re
import sys
import time

THRESHOLD = 400_000
STEP = 100_000
RETENTION_DAYS = 30
TAIL_BYTES = 4_000_000
HERE = os.path.dirname(os.path.abspath(__file__))
RUN_GUARD = os.path.join(HERE, "..", "..", "one-shot", "hooks", "run_guard.py")


def load_module(path, name):
    """A sibling hook script as a module; the skills are linked, so no __pycache__ is written."""
    sys.dont_write_bytecode = True
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def read_context_size(transcript):
    """Tokens in the last main-thread usage record, or None when the tail holds none."""
    with open(transcript, "rb") as f:
        f.seek(0, os.SEEK_END)
        f.seek(max(0, f.tell() - TAIL_BYTES))
        lines = f.read().splitlines()
    for line in reversed(lines):
        try:
            entry = json.loads(line)
            usage = entry["message"]["usage"]
            size = sum(int(usage.get(k) or 0) for k in (
                "input_tokens", "cache_read_input_tokens", "cache_creation_input_tokens"))
        except (ValueError, KeyError, TypeError, AttributeError):
            continue
        if size > 0 and not entry.get("isSidechain"):  # synthetic records carry zeros
            return size
    return None


def is_one_shot_run(data):
    try:
        return load_module(RUN_GUARD, "run_guard").find_active_run(data)[0] is not None
    except OSError:  # one-shot not installed: no run to be in
        return False


def prune(directory):
    cutoff = time.time() - RETENTION_DAYS * 86400
    for name in glob.glob(os.path.join(directory, "context-nudge-*.json")):
        try:
            if os.path.getmtime(name) < cutoff:
                os.remove(name)
        except OSError:
            pass


def read_last_nudge(path):
    """The size of this session's last nudge, or None when it never fired or was re-armed."""
    try:
        with open(path, encoding="utf-8") as f:
            return int(json.load(f)["size"])
    except (OSError, ValueError, KeyError, TypeError):
        return None


def hook(data):
    session = re.sub(r"[^A-Za-z0-9_-]", "", data.get("session_id") or "")
    if not session or data.get("agent_type") or not data.get("transcript_path"):
        return
    size = read_context_size(data["transcript_path"])
    if size is None:
        return
    guard = load_module(os.path.join(HERE, "guard-limits.py"), "guard_limits")
    state_dir = guard.get_state_dir()
    path = os.path.join(state_dir, f"context-nudge-{session}.json")
    last = read_last_nudge(path)
    if size < THRESHOLD:
        if last is not None:
            os.remove(path)
        return
    # Background results start the next turn, so a nudge now would be stale by then.
    if any(t.get("status") in (None, "running", "pending")
           for t in data.get("background_tasks") or []):
        return
    if (last is not None and size < last + STEP) or is_one_shot_run(data):
        return
    os.makedirs(state_dir, exist_ok=True)
    prune(state_dir)
    with open(path, "w", encoding="utf-8") as f:
        json.dump({"size": size}, f)
    print(json.dumps({"systemMessage": (
        f"Context {round(size / 1000)}k. If the next thing is new work, /clear first. "
        "The ledgers carry the state.")}))


def main():
    if os.environ.get("EPF3_HOOKS") == "off":
        return 0
    try:
        hook(json.load(sys.stdin))
    except Exception:  # an advisory that breaks stays silent
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
