"""Install-time helpers the skills installer and the epf3 tool installers share. Session hooks
never import this: they run on every session and stay self-contained."""
import datetime
import json
import os
import shutil
import subprocess
import sys


def load_json(path, default=None, strict=False):
    """The parsed file, or `default` when it is missing. Unless `strict`, any other read error
    (OSError) and invalid JSON (an editor's settings.json allows comments) give `default` too;
    `strict` raises them instead, so a caller never overwrites settings it could not read."""
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return default
    except (OSError, ValueError):
        if strict:
            raise
        return default


def strip_hooks(settings, is_ours):
    """Remove every hook entry `is_ours(entry)` accepts from a settings dict, in place, and
    drop the groups, events and `hooks` key that empties. Entries of anyone else stay."""
    hooks = settings.get("hooks", {})
    for event in list(hooks):
        groups = []
        for g in hooks[event]:
            kept = [h for h in g.get("hooks", []) if not is_ours(h)]
            if kept:
                groups.append({**g, "hooks": kept})
        if groups:
            hooks[event] = groups
        else:
            del hooks[event]
    if "hooks" in settings and not settings["hooks"]:
        del settings["hooks"]
    return settings


def load_settings(path):
    """A settings file an installer is about to rewrite; exits rather than overwrite one it cannot read."""
    try:
        return load_json(path, {}, strict=True)
    except (OSError, ValueError) as error:
        sys.exit(f"Cannot read {path} ({error}); fix it and rerun.")


def write_settings(path, settings, dry):
    """Back up, then replace atomically. A dry run does nothing."""
    if dry:
        return
    if os.path.exists(path):
        backup = f"{path}.bak-{datetime.datetime.now():%Y%m%d-%H%M%S}"
        shutil.copy2(path, backup)
        print(f"  backup: {backup}")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(settings, f, indent=2)
        f.write("\n")
    os.replace(tmp, path)


def refuse_linked_worktree(folder):
    """Hooks wired to a linked worktree would dangle once its branch is merged and cleaned up."""
    dirs = subprocess.run(["git", "-C", folder, "rev-parse", "--git-dir", "--git-common-dir"],
                          capture_output=True, text=True).stdout.splitlines()
    if len(dirs) == 2 and len({os.path.realpath(os.path.join(folder, d)) for d in dirs}) == 2:
        sys.exit("Refusing to install from a linked worktree: the hooks would point at a folder that "
                 "later disappears. Run the installer from the main checkout (or use its dry run).")
