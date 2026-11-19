#!/usr/bin/env python3
"""Show Claude Code's weekly usage-limit warning only from 95% (configurable), not from 70%.

Claude Code shows a usage warning the server sends once the window's utilization reaches a
client-side cutoff of 70%, one gate in its bundled JavaScript:

    if(e.utilization!==void 0&&e.utilization<Ae)return null;     (Ae = 0.7)

This rewrites that gate, in every native Claude Code binary under ~/.local/share/claude/versions/,
so weekly windows (rateLimitType seven_day*) need the configured threshold and the 5-hour window
keeps 70%:

    if(e.utilization<(e.rateLimitType>"r"?.95:Ae))return;        (padded to the same length)

The binary embeds its JavaScript as text, so a same-length edit in place needs no repack. The
patched file is written beside the original and renamed over it, so running sessions keep theirs.

install.py wires this file, run in place from the tools folder of the main checkout, as a Claude
Code SessionStart hook. Claude Code replaces a modified binary when it switches versions, and an
update brings a new unpatched one, so each session start patches whatever lacks it.

  python3 patch.py            patch every version (what the hook runs); prints only on a change
  python3 patch.py --check    report each version's state, change nothing
  python3 patch.py --remove   restore the stock gate in every version
"""
import json
import mmap
import os
import re
import shutil
import sys
import time

HOME = os.path.expanduser("~")
INSTALL_DIR = os.path.join(HOME, ".local", "share", "claude-weekly-warning")
CONFIG_PATH = os.path.join(INSTALL_DIR, "config.json")
SEEN_PATH = os.path.join(INSTALL_DIR, "seen.json")  # path -> [size, mtime_ns, state, threshold(, failed_at)]
RETRY_AFTER = 3600  # seconds before a version whose patch failed (disk full, permissions) is tried again
WARNED_PATH = os.path.join(INSTALL_DIR, "warned.txt")  # versions already reported as unsupported
VERSIONS_DIR = os.path.join(HOME, ".local", "share", "claude", "versions")
ACTIVE_LINK = os.path.join(HOME, ".local", "bin", "claude")
TMP_SUFFIX = ".claude-weekly-warning.tmp"
DEFAULT_THRESHOLD = 95  # percent of the weekly window

# The stock gate and our rewrite of it. Minified names differ per version, so they are captured:
# group 1 the parameter, group 2 the 70% cutoff variable.
STOCK_RE = re.compile(rb"if\(([A-Za-z_$][\w$]*)\.utilization!==void 0&&\1\.utilization<([A-Za-z_$][\w$]*)\)return null;")
PATCHED_RE = re.compile(rb"if\(([A-Za-z_$][\w$]*)\.utilization<\(\1\.rateLimitType>\"r\"\?(\.\d+):([A-Za-z_$][\w$]*)\)\)return; *")


def valid_threshold(value) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and 1 <= value <= 99


def configured_threshold() -> int:
    try:
        with open(CONFIG_PATH, encoding="utf-8") as f:
            value = json.load(f).get("threshold", DEFAULT_THRESHOLD)
    except (OSError, ValueError, AttributeError):
        return DEFAULT_THRESHOLD
    return value if valid_threshold(value) else DEFAULT_THRESHOLD


def fraction(threshold: int) -> bytes:
    """95 -> b'.95', 90 -> b'.9', 5 -> b'.05'."""
    return ("." + ("%02d" % threshold).rstrip("0")).encode()


def stock_gate(param: bytes, cutoff: bytes) -> bytes:
    return b"if(" + param + b".utilization!==void 0&&" + param + b".utilization<" + cutoff + b")return null;"


def patched_gate(param: bytes, cutoff: bytes, threshold: int, length: int):
    """Our gate padded with spaces to `length`, or None when it would not fit."""
    gate = (b"if(" + param + b".utilization<(" + param + b".rateLimitType>\"r\"?" + fraction(threshold)
            + b":" + cutoff + b"))return;")
    return gate + b" " * (length - len(gate)) if len(gate) <= length else None


def binaries():
    """Every installed native Claude Code version, oldest first."""
    try:
        names = os.listdir(VERSIONS_DIR)
    except OSError:
        return []
    found = [os.path.join(VERSIONS_DIR, n) for n in names if re.match(r"^\d+\.\d+\.\d+$", n)]
    return sorted((p for p in found if os.path.isfile(p)),
                  key=lambda p: tuple(int(x) for x in os.path.basename(p).split(".")))


def active_binary():
    try:
        return os.path.realpath(ACTIVE_LINK) if os.path.islink(ACTIVE_LINK) else None
    except OSError:
        return None


def find_gate(path: str):
    """('stock' | 'patched', offset, match) for the one gate in the file, or None when there is not exactly one."""
    with open(path, "rb") as f, mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ) as m:
        hits = [("stock", x) for x in STOCK_RE.finditer(m)] + [("patched", x) for x in PATCHED_RE.finditer(m)]
        if len(hits) != 1:
            return None
        kind, match = hits[0]
        return kind, match.start(), match.group(0), match.groups()


def state(path: str, threshold: int) -> str:
    """'patched', 'stale' (stock, or patched with another threshold) or 'unsupported'."""
    gate = find_gate(path)
    if gate is None:
        return "unsupported"
    kind, _, _, groups = gate
    if kind == "stock":
        return "stale" if patched_gate(groups[0], groups[1], threshold, len(gate[2])) else "unsupported"
    return "patched" if groups[1] == fraction(threshold) else "stale"


def write_at(path: str, offset: int, data: bytes) -> None:
    """Copy the file, overwrite `data` at `offset` in the copy, and rename it over the original."""
    tmp = path + TMP_SUFFIX
    try:
        shutil.copyfile(path, tmp)
        with open(tmp, "r+b") as f:
            f.seek(offset)
            f.write(data)
        shutil.copymode(path, tmp)
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)


def apply(path: str, threshold: int) -> str:
    """Returns 'patched', 'unchanged' or 'unsupported'."""
    gate = find_gate(path)
    if gate is None:
        return "unsupported"
    kind, offset, text, groups = gate
    if kind == "patched":
        param, frac, cutoff = groups
        if frac == fraction(threshold):
            return "unchanged"
    else:
        param, cutoff = groups
    new = patched_gate(param, cutoff, threshold, len(text))
    if new is None:
        return "unsupported"
    write_at(path, offset, new)
    return "patched"


def remove(path: str) -> bool:
    """Restore the stock gate byte for byte. True when the file changed."""
    gate = find_gate(path)
    if gate is None or gate[0] != "patched":
        return False
    _, offset, text, (param, _, cutoff) = gate
    original = stock_gate(param, cutoff)
    if len(original) != len(text):
        return False
    write_at(path, offset, original)
    return True


def stat_key(path: str):
    st = os.stat(path)
    return [st.st_size, st.st_mtime_ns]


def load_seen() -> dict:
    try:
        with open(SEEN_PATH, encoding="utf-8") as f:
            seen = json.load(f)
        return seen if isinstance(seen, dict) else {}
    except (OSError, ValueError):
        return {}


def save_seen(seen: dict) -> None:
    try:
        os.makedirs(INSTALL_DIR, exist_ok=True)
        with open(SEEN_PATH, "w", encoding="utf-8") as f:
            json.dump(seen, f, indent=2)
    except OSError:
        pass


def new_warnings(labels):
    """The labels not reported before, recorded so each unsupported version is reported once."""
    try:
        with open(WARNED_PATH, encoding="utf-8") as f:
            seen = set(f.read().split())
    except OSError:
        seen = set()
    fresh = [label for label in labels if label not in seen]
    if fresh:
        try:
            os.makedirs(INSTALL_DIR, exist_ok=True)
            with open(WARNED_PATH, "a", encoding="utf-8") as f:
                f.write("".join(label + "\n" for label in fresh))
        except OSError:
            pass
    return fresh


def main() -> None:
    args = sys.argv[1:]
    if "--check" in args:
        threshold = configured_threshold()
        print(f"weekly warning from: {threshold}%")
        active = active_binary()
        for path in binaries():
            mark = "  (active)" if path == active else ""
            print(f"  {state(path, threshold):<11} {os.path.basename(path)}{mark}")
        if not binaries():
            print(f"  no native Claude Code found in {VERSIONS_DIR}")
        return
    if "--remove" in args:
        for path in binaries():
            if remove(path):
                print(f"restored the stock warning gate in {os.path.basename(path)}")
        try:
            os.remove(SEEN_PATH)
        except OSError:
            pass
        return

    # Hook mode: never fail the session, speak only when something changed.
    try:
        threshold = configured_threshold()
        seen = load_seen()
        patched, unsupported = [], []
        now = int(time.time())
        for path in binaries():
            try:
                key = stat_key(path)
                prior = seen.get(path)
                if prior and prior[:2] == key and prior[3:4] == [threshold] and (
                        prior[2] in ("patched", "unsupported")
                        or (prior[2] == "failed" and now - prior[4] < RETRY_AFTER)):
                    continue
                try:
                    result = apply(path, threshold)
                except OSError:
                    seen[path] = key + ["failed", threshold, now]  # e.g. disk full: retry in an hour
                    continue
                if result == "patched":
                    patched.append(os.path.basename(path))
                elif result == "unsupported":
                    unsupported.append(os.path.basename(path))
                seen[path] = stat_key(path) + ["unsupported" if result == "unsupported" else "patched", threshold]
            except OSError:
                continue
        seen = {p: v for p, v in seen.items() if os.path.exists(p)}
        save_seen(seen)
        notes = []
        if patched:
            notes.append(f"claude-weekly-warning: Claude Code {', '.join(patched)} now shows the weekly-limit "
                         f"warning only from {threshold}%. New sessions pick it up.")
        unsupported = new_warnings(unsupported)
        if unsupported:
            notes.append("claude-weekly-warning: the usage-warning gate was not found in Claude Code "
                         + ", ".join(unsupported) + "; that version keeps the stock 70% warning.")
        if notes:
            print(json.dumps({"systemMessage": " ".join(notes)}))
    except Exception:  # noqa: BLE001 - a hook must not break session start
        pass


if __name__ == "__main__":
    main()
