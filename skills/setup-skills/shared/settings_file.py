"""Install-time helpers the skills installer and the epf3 tool installers share. Session hooks
never import this: they run on every session and stay self-contained."""
import json


def load_json(path, default=None, strict=False):
    """The parsed file, or `default` when it is missing or not valid JSON (an editor's
    settings.json allows comments). `strict` raises ValueError for invalid JSON instead, so a
    caller never overwrites settings it could not read."""
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return default
    except ValueError:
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
