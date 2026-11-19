#!/usr/bin/env python3
"""Cap the height of the Claude Code VS Code chat input, so a long draft scrolls inside the box
instead of covering the conversation.

install.py copies this file to ~/.local/share/claude-input-cap/ and runs it as a Claude Code
SessionStart hook. Each run re-applies the cap to every Claude Code extension build it finds, so an
extension update (a new, unpatched folder) is patched on the next session start. Standalone on
purpose: the installed copy runs without the repo.

  python3 patch.py            apply the cap (what the hook runs); prints a notice only on a change
  python3 patch.py --check    report each build's state, change nothing
  python3 patch.py --remove   strip the cap from every build
"""
import glob
import json
import os
import re
import shutil
import sys

HOME = os.path.expanduser("~")
INSTALL_DIR = os.path.join(HOME, ".local", "share", "claude-input-cap")
CONFIG_PATH = os.path.join(INSTALL_DIR, "config.json")
WARNED_PATH = os.path.join(INSTALL_DIR, "warned.txt")  # builds already reported as unsupported
DEFAULT_MAX_HEIGHT = "min(120px, 25vh)"  # about five lines; never taller than the stock 200px

BEGIN = "/* claude-input-cap:begin */"
END = "/* claude-input-cap:end */"
BLOCK_RE = re.compile(r"\n?" + re.escape(BEGIN) + r".*?" + re.escape(END) + r"\n?", re.S)

# Editor folders (WSL servers first, then native Linux installs) that may hold the Claude extension.
EDITOR_DIRS = (".vscode-server", ".vscode-server-insiders", ".cursor-server", ".windsurf-server",
               ".vscode", ".vscode-insiders", ".cursor", ".windsurf")

# The input is two stacked layers that share one max-height: the contenteditable you type into and
# the mirror that draws the coloured text over it. Both are capped, or the text drifts from the caret.
# Class names carry a per-build hash suffix (messageInput_cKsPxg), so they are read from each build.
TARGETS = ("messageInput", "mentionMirror")

# A CSS length expression and nothing else, so the value cannot close the rule or inject another.
SAFE_VALUE = re.compile(r"^[0-9A-Za-z.%()+\-*/, ]+$")


def valid_max_height(value: str) -> bool:
    return bool(value.strip()) and bool(SAFE_VALUE.match(value))


def configured_max_height() -> str:
    try:
        with open(CONFIG_PATH, encoding="utf-8") as f:
            value = str(json.load(f).get("max_height", DEFAULT_MAX_HEIGHT))
    except (OSError, ValueError, AttributeError):
        return DEFAULT_MAX_HEIGHT
    return value if valid_max_height(value) else DEFAULT_MAX_HEIGHT


def css_files():
    """Every installed Claude Code build's webview stylesheet, old versions included."""
    found = []
    for d in EDITOR_DIRS:
        found += glob.glob(os.path.join(HOME, d, "extensions", "anthropic.claude-code-*", "webview", "index.css"))
    return sorted(found)


def build_label(path: str) -> str:
    """`.vscode-server/anthropic.claude-code-2.1.319-linux-x64` for messages."""
    ext_dir = os.path.dirname(os.path.dirname(path))
    return os.path.join(os.path.basename(os.path.dirname(os.path.dirname(ext_dir))), os.path.basename(ext_dir))


def strip_block(css: str) -> str:
    return BLOCK_RE.sub("", css)


def make_block(css: str, max_height: str):
    """The rule for this build, or None when its input classes are not there (the layout changed)."""
    selectors = []
    for name in TARGETS:
        classes = sorted(set(re.findall(r"\.(" + name + r"_[\w-]+)", css)))
        if not classes:
            return None
        selectors += ["." + c for c in classes]
    return "\n".join([BEGIN, ",".join(selectors) + "{max-height:" + max_height + "!important}", END]) + "\n"


def state(path: str, max_height: str) -> str:
    """'capped', 'stale' (old value or not patched yet) or 'unsupported'."""
    with open(path, encoding="utf-8", newline="") as f:
        css = f.read()
    block = make_block(strip_block(css), max_height)
    if block is None:
        return "unsupported"
    return "capped" if css == strip_block(css) + "\n" + block else "stale"


def write_atomic(path: str, text: str) -> None:
    tmp = path + ".claude-input-cap.tmp"
    with open(tmp, "w", encoding="utf-8", newline="") as f:
        f.write(text)
    shutil.copymode(path, tmp)
    os.replace(tmp, path)


def apply(path: str, max_height: str) -> str:
    """Returns 'patched', 'unchanged' or 'unsupported'."""
    with open(path, encoding="utf-8", newline="") as f:
        css = f.read()
    base = strip_block(css)
    block = make_block(base, max_height)
    if block is None:
        return "unsupported"
    new = base + "\n" + block
    if new == css:
        return "unchanged"
    write_atomic(path, new)
    return "patched"


def remove(path: str) -> bool:
    with open(path, encoding="utf-8", newline="") as f:
        css = f.read()
    base = strip_block(css)
    if base == css:
        return False
    write_atomic(path, base)
    return True


def new_warnings(labels):
    """The labels not reported before, recorded so each unsupported build is reported once."""
    try:
        with open(WARNED_PATH, encoding="utf-8") as f:
            seen = set(f.read().split())
    except OSError:
        seen = set()
    fresh = [label for label in labels if label not in seen]
    if fresh:
        try:
            with open(WARNED_PATH, "a", encoding="utf-8") as f:
                f.write("".join(label + "\n" for label in fresh))
        except OSError:
            pass
    return fresh


def main() -> None:
    args = sys.argv[1:]
    if "--check" in args:
        value = configured_max_height()
        print(f"max-height: {value}")
        for path in css_files():
            print(f"  {state(path, value):<11} {build_label(path)}")
        if not css_files():
            print("  no Claude Code extension found")
        return
    if "--remove" in args:
        for path in css_files():
            if remove(path):
                print(f"removed the cap from {build_label(path)}")
        return

    # Hook mode: never fail the session, speak only when something changed.
    try:
        value = configured_max_height()
        patched, unsupported = [], []
        for path in css_files():
            try:
                result = apply(path, value)
            except OSError:
                continue
            if result == "patched":
                patched.append(build_label(path))
            elif result == "unsupported":
                unsupported.append(build_label(path))
        notes = []
        if patched:
            notes.append("claude-input-cap: capped the chat input in " + ", ".join(patched)
                         + ". Reload the window (Developer: Reload Window) to see it.")
        unsupported = new_warnings(unsupported)
        if unsupported:
            notes.append("claude-input-cap: the chat input classes were not found in " + ", ".join(unsupported)
                         + "; Claude Code's layout changed and the cap was not applied.")
        if notes:
            print(json.dumps({"systemMessage": " ".join(notes)}))
    except Exception:  # noqa: BLE001 - a hook must not break session start
        pass


if __name__ == "__main__":
    main()
