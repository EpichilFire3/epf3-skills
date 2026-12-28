#!/usr/bin/env python3
"""Install the epf3 skills, agents and hooks into epf3 repos on this machine.

    python3 setup.py                 install into the repo you are in, or, run from the
                                     epf3-skills checkout, into every sibling repo
                                     owned by the same GitHub owner
    python3 setup.py <repo> ...      install into these repos
    python3 setup.py --vibe [<repo>] install the vibe setup instead: VIBE_SKILLS, their agents,
                                     the rules as advice, epf3-slot and two hard stops in git
                                     hooks: pre-commit, pre-merge-commit and pre-push, in a folder
                                     under .git named as core.hooksPath, which also runs every
                                     hook the project had (skills/vibe/vibe.py)
    python3 setup.py --check [...]   report what would happen; change nothing
    python3 setup.py --remove [...]  undo the install

Everything else is detected: whether this machine can make symlinks (copies
otherwise), which python the hooks run with, prek, gh and its login, whether
Claude Code trusts the repo folder, the repo's dependency directories, the
languages its code is in (one language server plugin each), Node.js (trail-code
is built from an audited source commit, never from npm's registry), clashes
with the repo's own skills or agents, and repo rules that contradict the
pipeline, and whether the Windows browser is connected (the `browser` tool; an
`ASK` line when nobody has answered yet). Nothing tracked in a repo changes
except Install's own marked region
of .gitignore, which hides the installed files and is left uncommitted; the
hooks go in .claude/settings.local.json. Every run also writes /vibe and /setup-skills into the
user's skills folder, so both can be typed in a project that has neither. It asks nothing; what only you can do
is listed at the end with the reason.

Python 3.9 or later, standard library only.
"""
import argparse
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

SKILLS_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent / "shared"))
from settings_file import load_json, refuse_linked_worktree, strip_hooks  # noqa: E402  the shared folder joins the path on the line above
HOOKS_REL = ".claude/skills/setup-skills/hooks"
GIT_GUARD_REL = ".claude/skills/ship/hooks/guard-git.py"
QUARANTINE_GUARD_REL = ".claude/skills/clean-room/hooks/guard-quarantine.py"
GUARDS_REL = f"{HOOKS_REL}/guards.py"
JOURNAL_REL = ".claude/skills/recover/hooks/journal.py"
# Hooks an older install may have wired whose scripts no longer ship. Still recognised as ours,
# so a re-run or --remove strips them instead of leaving a hook that points at nothing.
RETIRED_HOOK_RELS = (".claude/skills/harness-mode/hooks/guard-harness.py",)
VIBE_REL = "skills/vibe/vibe.py"
VIBE_SKILLS = ("brainstorm", "research", "experiment", "wizard", "wait-what", "browser", "unslop",
               "whats-left")
VIBE_AGENTS = ("Explore", "experimenter")  # what those skills dispatch
DEP_DIRS = ["node_modules", ".venv", "frontend/node_modules", "backend/node_modules", "backend/.venv"]
# The .git/info/exclude block that earlier installs wrote; only --remove still reads it.
EXCLUDE_START = "# >>> epf3 (setup-skills; generated, rewritten on every run)"
EXCLUDE_END = "# <<< epf3"
REGION_START = "# >>> epf3 ignore list (setup-skills; generated, rewritten on every run)"
REGION_END = "# <<< epf3 ignore list"
CONTRADICTIONS = [
    (re.compile(r"commit after every (prompt|change|message)", re.I),
     "commits come from implement, diagnose and ship, one ticket at a time"),
    (re.compile(r"\b\d{2,3}\s*% coverage|coverage minimum|minimum coverage", re.I),
     "implement-tests never targets a coverage percentage"),
    (re.compile(r"run /review\b", re.I), "/ship reviews before merging"),
    (re.compile(r"code-review-graph", re.I), "recon is the codebase map and trail the call graph"),
]
# The browser tool registers the same server at user scope, so the plugin would be a second copy.
DEVTOOLS_PLUGIN = "chrome-devtools-mcp@claude-plugins-official"
FRONTEND_PLUGINS = ["frontend-design@claude-plugins-official",
                    DEVTOOLS_PLUGIN,
                    "playwright@claude-plugins-official"]
UNWANTED_PLUGINS = ["superpowers", "mattpocock-skills"]
# Installed by earlier runs and no longer wanted; dropped only at local scope, where setup put them.
RETIRED_PLUGINS = ["context7", "claude-mem"]
RETIRED_MARKETPLACES = ["thedotmack"]
FRONTEND_DEP = re.compile(
    r'"(react|react-dom|react-native|vue|svelte|@sveltejs/kit|next|nuxt|astro|@angular/core'
    r'|solid-js|preact|@remix-run/react|lit|ember-source|@builder\.io/qwik|alpinejs|htmx\.org'
    r'|tailwindcss|vite)"\s*:')
FRONTEND_EXT = (".tsx", ".jsx", ".vue", ".svelte", ".astro")
STYLE_EXT = (".css", ".scss", ".sass", ".less")
LSP_PLUGINS = [  # extensions, official plugin, the server binary it starts, how to get that binary
    ((".py", ".pyi"), "pyright-lsp", "pyright-langserver", "npm install -g pyright"),
    ((".ts", ".tsx", ".mts", ".cts", ".js", ".jsx", ".mjs", ".cjs"), "typescript-lsp",
     "typescript-language-server", "npm install -g typescript-language-server typescript"),
    ((".go",), "gopls-lsp", "gopls", "go install golang.org/x/tools/gopls@latest"),
    ((".rs",), "rust-analyzer-lsp", "rust-analyzer", "rustup component add rust-analyzer"),
    ((".java",), "jdtls-lsp", "jdtls", "see the plugin's README"),
    ((".kt", ".kts"), "kotlin-lsp", "kotlin-lsp", "see the plugin's README"),
    ((".c", ".cc", ".cpp", ".cxx", ".h", ".hpp"), "clangd-lsp", "clangd", "the OS package manager"),
    ((".cs",), "csharp-lsp", "csharp-ls", "dotnet tool install -g csharp-ls"),
    ((".php",), "php-lsp", "intelephense", "npm install -g intelephense"),
    ((".rb",), "ruby-lsp", "ruby-lsp", "gem install ruby-lsp"),
    ((".swift",), "swift-lsp", "sourcekit-lsp", "the Swift toolchain"),
    ((".lua",), "lua-lsp", "lua-language-server", "the OS package manager"),
]
LSP_MIN_FILES = 3  # a stray config script does not make a repo a JavaScript repo
VENDORED = ("node_modules/", "vendor/", "third_party/")
SLOT_BIN = Path.home() / ".local" / "bin" / "epf3-slot"
TRAIL_REPO = "https://github.com/trailhq/Trail-Code.git"
# The commit whose network paths were read: PostHog telemetry (inert without the key only npm's
# tarball carries), the Trail cloud, LLM providers, GitHub. Bump it only after the same read.
TRAIL_COMMIT = "4e7d0f59a31eaedfb815f3f3cd45a20173911188"
# Every trail-code process setup starts gets these: no usage events, and no write to the
# repo's tracked .gitignore or an untracked .ignore. The .gitignore region hides the map instead.
TRAIL_ENV = {"DO_NOT_TRACK": "1", "GRAFT_POSTHOG_KEY": "", "GRAFT_NO_GITIGNORE": "1",
             "GRAFT_NO_IGNORE": "1"}
TRAIL_HOOK_MARK = "# epf3 (setup-skills): trail-code rebuild"
# A merge runs post-merge, not post-commit, and ticket branches land by merge.
TRAIL_HOOKS = ("post-commit", "post-merge")
TRAIL_MAP_DIRS = ["graft", ".trail/cache"]  # graft/ until the repo has learnings, then .trail/cache/


# ---------------------------------------------------------------- helpers

def run(cmd, cwd=None, timeout=60, env=None):
    if os.name == "nt" and cmd and not os.path.dirname(cmd[0]):
        # CreateProcess finds prek.exe but not a .cmd shim (npm installs claude as one)
        cmd = [shutil.which(cmd[0]) or cmd[0], *cmd[1:]]
    try:
        r = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=timeout,
                           env={**os.environ, **env} if env else None)
        return r.returncode, (r.stdout + r.stderr).strip()
    except (OSError, subprocess.TimeoutExpired) as e:
        return 127, str(e)


def git(repo, *args, timeout=15):
    code, out = run(["git", "-C", str(repo), *args], timeout=timeout)
    return out if code == 0 else ""


def owner(url):
    m = re.search(r"github\.com[:/]([^/]+)/", url or "")
    return m.group(1).lower() if m else ""


def can_symlink():
    if os.environ.get("EPF3_FORCE_COPY"):
        return False
    with tempfile.TemporaryDirectory() as d:
        try:
            os.symlink(d, os.path.join(d, "probe"), target_is_directory=True)
            return True
        except (OSError, NotImplementedError):
            return False


def python_command():
    """The interpreter name the hooks call. A bare name survives a python upgrade;
    an absolute path is the last resort."""
    for name in ("python3", "python"):
        path = shutil.which(name)
        if path:
            code, out = run([path, "-c", "import sys; print(sys.version_info >= (3, 9))"], timeout=10)
            if code == 0 and out.endswith("True"):
                return name
    return Path(sys.executable).as_posix()


# ---------------------------------------------------------------- plugins

def test_dir_names():
    """The folder names that hold tests, by guard-implementer-tests.py's TEST_DIRS, the one copy."""
    path = SKILLS_ROOT / "skills/implement-tests/hooks/guard-implementer-tests.py"
    return load_module(path, "guard_implementer_tests").TEST_DIRS


def frontend_signal(repo):
    """Why this repo ships a browser UI, or None. Tracked paths only, so a vendored bundle
    or a node_modules tree never decides it, and none under a test folder: a fixture page is not
    a UI. EPF3_FRONTEND=1 or 0 overrides."""
    forced = os.environ.get("EPF3_FRONTEND")
    if forced == "1":
        return "EPF3_FRONTEND=1 in the environment"
    if forced == "0":
        return None
    test_dirs = test_dir_names()
    tracked = [p for p in git(repo, "ls-files").splitlines()
               if "node_modules/" not in p and test_dirs.isdisjoint(p.split("/")[:-1])]
    for rel in tracked:
        if rel.rsplit("/", 1)[-1] == "package.json":
            try:
                found = FRONTEND_DEP.search((repo / rel).read_text(encoding="utf-8", errors="replace"))
            except OSError:
                continue
            if found:
                return f"{rel} depends on {found.group(1)}"
    for rel in tracked:
        if rel.endswith(FRONTEND_EXT):
            return f"{rel} is a component file"
    pages = [r for r in tracked if r.endswith(".html")]
    styles = [r for r in tracked if r.endswith(STYLE_EXT)]
    if pages and styles:
        return f"tracked .html ({len(pages)}) and stylesheets ({len(styles)})"
    return None


def lsp_languages(repo):
    """The language server plugins the repo's code calls for: LSP_MIN_FILES tracked files of
    the language outside vendored trees. The plugin gives Claude the LSP tool; the server binary
    it starts is the machine's, and only reported when missing."""
    tracked = [p for p in git(repo, "ls-files").splitlines()
               if not any(seg in p for seg in VENDORED)]
    found = []
    for exts, plugin, binary, hint in LSP_PLUGINS:
        files = sum(1 for p in tracked if p.endswith(exts))
        if files >= LSP_MIN_FILES:
            found.append({"plugin": f"{plugin}@claude-plugins-official", "binary": binary,
                          "hint": hint, "files": files})
    return found


def enabled_plugins(path):
    """The enabledPlugins map of a settings file. None when the file is there but not JSON."""
    try:
        return (load_json(path, strict=True) or {}).get("enabledPlugins", {})
    except ValueError:
        return None


def user_settings():
    """The user's settings.json, in guard-dispatch.py's get_user_dir, the one copy."""
    path = SKILLS_ROOT / "skills/setup-skills/hooks/guard-dispatch.py"
    return Path(load_module(path, "guard_dispatch").get_user_dir()) / "settings.json"


def scope_path(repo, scope):
    if scope == "user":
        return user_settings()
    return repo / ".claude" / ("settings.json" if scope == "project" else "settings.local.json")


def settings_prune(path, pids=(), marketplaces=()):
    """Drop entries the CLI was told to remove but left behind. Claude Code keeps one
    machine-wide plugin registry keyed by project path, so an uninstall in the first repo of a
    run can strand the same id in the next repo's settings. That file is one this script already
    writes and hides, so it repairs it instead of reporting a state nobody can act on."""
    try:
        data = load_json(path, strict=True)
    except ValueError:
        return
    if not data:
        return
    dropped = False
    for key, names in (("enabledPlugins", set(pids)), ("extraKnownMarketplaces", set(marketplaces))):
        section = data.get(key)
        if not isinstance(section, dict):
            continue
        gone = [n for n in section if n in names]
        for name in gone:
            del section[name]
        if gone:
            dropped = True
            if not section:
                del data[key]
    if dropped:  # nothing to drop means nothing to write: this file may be your own
        path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def setup_tools():
    """setup-tools/tools.py, the one owner of a tool's data folder and installed marker."""
    return load_module(SKILLS_ROOT / "skills/setup-tools/tools.py", "setup_tools")


def browser_state():
    """From the tool's data folder and the platform alone: setup makes no Windows call."""
    tools = setup_tools()
    if tools.is_installed("browser"):
        return f"connected ({(load_json(tools.config_path('browser')) or {}).get('browser', 'unknown')})"
    if os.path.isfile(os.path.join(tools.data_dir("browser"), "declined")):
        return "declined"
    if os.name != "nt" and not shutil.which("powershell.exe"):
        return "not available here"
    return "not connected"


def plugin_plan(repo):
    """What the plugin state should become. Pure: reads settings files and runs nothing, so
    --check and the run that follows it agree."""
    signal = frontend_signal(repo)
    lsp = lsp_languages(repo)
    connected = setup_tools().is_installed("browser")
    wanted = (FRONTEND_PLUGINS if signal else []) + [l["plugin"] for l in lsp]
    if connected:
        wanted = [p for p in wanted if p != DEVTOOLS_PLUGIN]
    retired = RETIRED_PLUGINS + ([DEVTOOLS_PLUGIN.split("@")[0]] if connected else [])
    local_path = repo / ".claude" / "settings.local.json"
    local = enabled_plugins(local_path)
    plan = {"signal": signal, "lsp": lsp, "bad_json": local is None, "add": [],
            "retire_marketplaces": [], "drop": {}}
    if local is not None:
        declared = (load_json(local_path, strict=True) or {}).get("extraKnownMarketplaces", {})
        plan["add"] = [p for p in wanted if p not in local]
        plan["retire_marketplaces"] = [n for n in RETIRED_MARKETPLACES if n in declared]
    project = repo / ".claude" / "settings.json"
    scopes = [("local", local_path), ("user", user_settings()),
              ("project-tracked" if git(repo, "ls-files", ".claude/settings.json") else "project",
               project)]
    for scope, path in scopes:
        names = UNWANTED_PLUGINS + (retired if scope == "local" else [])
        found = sorted(pid for pid in (enabled_plugins(path) or {})
                       if pid.split("@")[0] in names)
        if found:
            plan["drop"][scope] = found
    return plan


def plugin_apply(repo, report, carry):
    """Install what the plan wants and uninstall what it does not, through the Claude Code CLI.
    Everything but the machine-wide drops is local scope: repo-specific, and the file it writes
    is .claude/settings.local.json, already hidden by the .gitignore region."""
    claude = report["claude"]
    plan = report["plugin_plan"]
    if not claude or plan["bad_json"]:
        return
    installed = []
    for pid in plan["add"]:
        code, out = run([claude, "plugin", "install", pid, "-s", "local", "-y"],
                        cwd=repo, timeout=180)
        if code == 0:
            installed.append(pid)
        else:
            report["problems"].append(f"plugin {pid}: {out[-200:]}")
    if installed:
        carry["plugins"] = sorted(set(carry.get("plugins", [])) | set(installed))
    retire = plan["retire_marketplaces"]
    if retire:
        local_path = scope_path(repo, "local")
        for name in retire:
            run([claude, "plugin", "marketplace", "remove", name, "--scope", "local"],
                cwd=repo, timeout=60)
        settings_prune(local_path, (), retire)
        left = [n for n in retire
                if n in ((load_json(local_path, strict=True) or {}).get("extraKnownMarketplaces") or {})]
        if left:
            report["problems"].append("marketplace still declared in local scope: " + ", ".join(left))
    for scope in ("local", "user", "project"):
        pids = plan["drop"].get(scope, [])
        if not pids:
            continue
        for pid in pids:
            run([claude, "plugin", "uninstall", pid, "-s", scope, "-y"], cwd=repo, timeout=120)
        path = scope_path(repo, scope)
        settings_prune(path, pids)
        left = [pid for pid in pids if pid in (enabled_plugins(path) or {})]
        if left:
            report["problems"].append(f"still enabled in {scope} scope: " + ", ".join(left))


def plugin_strip(repo, report, manifest):
    """Undo exactly what plugin_apply added. What it uninstalled stays uninstalled: putting
    superpowers back is not an undo anyone asked for."""
    claude = report["claude"]
    if not claude:
        return
    pids = manifest.get("plugins", [])
    markets = manifest.get("marketplaces", [])
    for pid in pids:
        run([claude, "plugin", "uninstall", pid, "-s", "local", "-y"], cwd=repo, timeout=120)
    for name in markets:
        run([claude, "plugin", "marketplace", "remove", name, "--scope", "local"],
            cwd=repo, timeout=60)
    settings_prune(scope_path(repo, "local"), pids, markets)


# ---------------------------------------------------------------- machine checks

def machine_report():
    handoff, notes = [], []
    if not shutil.which("claude"):
        handoff.append("install Claude Code (https://claude.com/claude-code) or put `claude` on the "
                       "PATH: the plugins are installed through its CLI, and this run skipped them")
    gh = shutil.which("gh")
    if not gh:
        handoff.append("install the GitHub CLI (https://cli.github.com): the ticket skills drive GitHub "
                       "through it, and this script does not install system packages")
    else:
        _, out = run([gh, "--version"])
        m = re.search(r"(\d+)\.(\d+)", out)
        if m and (int(m.group(1)), int(m.group(2))) < (2, 94):
            handoff.append(f"upgrade gh to 2.94 or later (found {m.group(0)}): --parent and "
                           "--blocked-by need it")
        code, _ = run([gh, "auth", "status"], timeout=20)
        if code != 0:
            handoff.append("run `gh auth login`: it needs your GitHub credentials")
    return handoff, notes


def ensure_slot_link(check_only, recorded):
    """Link epf3-slot onto the PATH, so it runs from any repo and any worktree. It needs its
    siblings in the checkout, so a copy would not work: with no symlinks it is left to the user.
    `recorded` is the set of link paths the repos' manifests say this script made, so a link
    left dangling by a moved checkout is repaired like any other."""
    source = SKILLS_ROOT / "skills/setup-skills/epf3-slot.py"
    rel = str(SLOT_BIN)
    exists = SLOT_BIN.exists() or SLOT_BIN.is_symlink()
    if exists and not ours(SLOT_BIN, source, recorded, rel):
        return "clash", f"{SLOT_BIN} exists and is not ours: move it, and epf3-slot is linked next run"
    if exists and SLOT_BIN.is_symlink() and SLOT_BIN.resolve() == source.resolve():
        state = "present"
    elif not can_symlink():
        return "not linked", f"link {source} as {SLOT_BIN}: this machine cannot make symlinks"
    elif check_only:
        state = "would repair" if exists else "would link"
    else:
        place(source, SLOT_BIN, "link")
        state = "repaired" if exists else "linked"
    if str(SLOT_BIN.parent) not in os.environ.get("PATH", "").split(os.pathsep):
        return state, f"add {SLOT_BIN.parent} to your PATH: epf3-slot runs from there"
    return state, None


def recorded_slot_links(repos):
    """The slot link paths the given repos' manifests record."""
    found = set()
    for repo in repos:
        common = git(repo, "rev-parse", "--git-common-dir")
        if not common:
            continue
        common = Path(common)
        try:
            manifest = load_json((common if common.is_absolute() else repo / common) / "epf3-install.json", strict=True)
        except ValueError:
            continue
        if isinstance(manifest, dict) and manifest.get("slot_link"):
            found.add(manifest["slot_link"])
    return found


def ensure_prek(check_only):
    if shutil.which("prek"):
        return "present", None
    if check_only:
        return "missing, would install", None
    attempts = []
    if shutil.which("uv"):
        attempts.append(["uv", "tool", "install", "prek"])
    if shutil.which("pipx"):
        attempts.append(["pipx", "install", "prek"])
    attempts.append([sys.executable, "-m", "pip", "install", "--user", "prek"])
    for cmd in attempts:
        code, out = run(cmd, timeout=300)
        if code == 0:
            found = shutil.which("prek")
            if not found:
                code2, base = run([sys.executable, "-m", "site", "--user-base"])
                for sub in ("bin", "Scripts"):
                    cand = Path(base) / sub / ("prek.exe" if os.name == "nt" else "prek")
                    if code2 == 0 and cand.exists():
                        return "installed", f"prek installed at {cand}; add {cand.parent} to PATH"
            return "installed with " + cmd[0], None
    return "missing", ("install prek (https://github.com/j178/prek): uv, pipx and pip all failed "
                       "on this machine")


def ensure_chromium(check_only):
    """Chromium for the visual audit's pinned Playwright, in the machine's shared browser cache
    (Playwright's own, ~/.cache/ms-playwright), so it downloads once for every repo and only when the
    cache lacks that revision. The pin is the audit script's own PLAYWRIGHT constant: one place."""
    uv = shutil.which("uv")
    if not uv:
        return "missing", ("install uv (https://docs.astral.sh/uv): the visual audit runs its pinned "
                           "Playwright through it, and this run skipped its Chromium")
    pin = load_module(SKILLS_ROOT / "skills/ship/visual-audit.py", "visual_audit").PLAYWRIGHT
    playwright = [uv, "run", "--no-project", "--with", pin, "python", "-m", "playwright", "install"]
    code, out = run(playwright + ["--dry-run", "chromium"], timeout=300)
    places = re.findall(r"Install location:\s+(.+)", out) if code == 0 else []
    if not places:
        return "missing", f"could not ask {pin} where it keeps Chromium: {out[-200:]}"
    if all((Path(p.strip()) / "INSTALLATION_COMPLETE").exists() for p in places):
        return "present", None
    if check_only:
        return f"missing, would install for {pin}", None
    code, out = run(playwright + ["chromium"], timeout=900)
    if code != 0:
        return "missing", f"Chromium for {pin} failed to install: {out[-200:]}"
    return f"installed for {pin}", None


def load_module(path, name):
    """A script in this checkout, loaded by path as a module; no __pycache__ is written beside it."""
    sys.dont_write_bytecode = True
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise ImportError(path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def get_config_path():
    """Claude Code's config file, by guard-dispatch.py's get_config_path, the one copy."""
    path = SKILLS_ROOT / "skills/setup-skills/hooks/guard-dispatch.py"
    return Path(load_module(path, "guard_dispatch").get_config_path())


def trusted(repo):
    config = load_json(get_config_path(), strict=True)
    if config is None:
        return None
    projects = config.get("projects", {})
    return any(projects.get(p, {}).get("hasTrustDialogAccepted") for p in {str(repo), os.path.realpath(repo)})


# ---------------------------------------------------------------- trail-code

def trail_home():
    base = os.environ.get("LOCALAPPDATA") if os.name == "nt" else os.environ.get("XDG_CACHE_HOME")
    return Path(base or Path.home() / ".cache") / "epf3" / "trail-code"


def trail_cli():
    return trail_home() / "dist" / "bin" / "trail.js"


def trail_ready():
    """TRAIL_COMMIT, built, with the empty telemetry key the source holds. That key is the one
    thing that lets trail-code send usage events, and only npm's published tarball has one."""
    key = trail_home() / "dist" / "telemetry" / "key.js"
    if not trail_cli().exists() or not key.exists():
        return False
    if git(trail_home(), "rev-parse", "HEAD") != TRAIL_COMMIT:
        return False
    return "const BAKED_KEY = '';" in key.read_text(encoding="utf-8", errors="replace")


def ensure_trail(check_only):
    """Build trail-code from TRAIL_COMMIT, never from npm's registry: the published package
    carries the telemetry key and a postinstall step that sends an install event at once. No
    dependency's install script runs either. A grammar with no prebuilt binary (Kotlin, and on
    some platforms Python) falls back to its WASM parser, which needs no compiler."""
    if trail_ready():
        return "present", None
    node = shutil.which("node")
    major = None
    if node:
        _, out = run([node, "--version"], timeout=10)
        m = re.match(r"v(\d+)", out)
        major = int(m.group(1)) if m else None
    if not shutil.which("npm") or not major or major < 20:
        return "missing", ("install Node.js 20 or later with npm: trail-code is built from source "
                           "with it, and this run skipped it")
    if check_only:
        return f"missing, would build {TRAIL_COMMIT[:12]}", None
    home = trail_home()
    home.mkdir(parents=True, exist_ok=True)
    env = {"CI": "1", **TRAIL_ENV}
    steps = [] if (home / ".git").exists() else [(["git", "init", "-q", str(home)], None)]
    steps += [
        (["git", "-C", str(home), "fetch", "-q", "--depth", "1", TRAIL_REPO, TRAIL_COMMIT], None),
        (["git", "-C", str(home), "checkout", "-q", "--detach", "FETCH_HEAD"], None),
        (["git", "-C", str(home), "clean", "-qfdx"], None),
        (["npm", "ci", "--ignore-scripts", "--no-audit", "--no-fund"], home),
        (["npm", "run", "build"], home),
    ]
    for cmd, cwd in steps:
        code, out = run(cmd, cwd=cwd, timeout=900, env=env)
        if code != 0:
            return "missing", f"trail-code `{' '.join(cmd[:3])}` failed in {home}: {out[-200:]}"
    if not trail_ready():
        return "missing", (f"trail-code built in {home} but its telemetry key is not empty; "
                           "not wired anywhere. Delete the folder and re-run")
    return f"built {TRAIL_COMMIT[:12]}", None


def trail_server():
    """The MCP server entry. Queries never rebuild the map (GRAFT_NO_REFRESH): the post-commit
    and post-merge hooks do, so an answer describes the last commit. No directory argument, so the server
    serves whichever checkout the session started in."""
    return {"type": "stdio", "command": "node", "args": [trail_cli().as_posix(), "mcp"],
            "env": {**TRAIL_ENV, "GRAFT_NO_REFRESH": "1"}}


def trail_hook():
    """The post-commit and post-merge hook. Background, so a commit never waits on the build; structural only,
    so nothing calls a model. The node on the PATH first: a GUI git client may lack the shell's."""
    env = " ".join(f"{k}={v}" for k, v in TRAIL_ENV.items())
    node = Path(shutil.which("node") or "node").as_posix()
    return "\n".join([
        "#!/bin/sh",
        f"{TRAIL_HOOK_MARK}. setup.py writes this file and --remove deletes it.",
        "# Rebuilds the trail map after each commit or merge, in the background. Never --deep.",
        f"cli='{trail_cli().as_posix()}'",
        f"node=$(command -v node || echo '{node}')",
        '[ -f "$cli" ] && [ -x "$node" ] || exit 0',
        "top=$(git rev-parse --show-toplevel) || exit 0",
        f'{env} nohup "$node" "$cli" build "$top" >/dev/null 2>&1 &',
        "exit 0",
        "",
    ])


def get_local_hooks_path(repo):
    """The repo's own core.hooksPath: None when unset, '' when set to nothing."""
    code, out = run(["git", "-C", str(repo), "config", "--local", "--get", "core.hooksPath"], timeout=15)
    return out if code == 0 else None


def get_shared_hooks_path(repo):
    """The core.hooksPath set outside the repo, global or system, or ''."""
    listed = git(repo, "config", "--type=path", "--show-scope", "--get-all", "core.hooksPath")
    # partition: git() strips the output, and with it the tab before a last, empty value
    shared = [value for scope, _, value in (line.partition("\t") for line in listed.splitlines())
              if scope not in ("local", "worktree")]
    return shared[-1] if shared else ""


def is_release_due(repo, record):
    """Whether release_hooks_path puts the earlier value back: core.hooksPath is still the vibe
    setup's, or gone. A value something else has set since stays."""
    local = get_local_hooks_path(repo)
    folder = vibe_module().get_project_hooks_dir(str(repo))
    return not local or local in (str(folder), record["folder"])


def hooks_dir(repo, common, manifest):
    custom = git(repo, "config", "core.hooksPath")
    record = manifest.get("vibe_hooks_path")
    if record and is_release_due(repo, record):  # --check has released nothing
        previous = record["previous"]
        custom = get_shared_hooks_path(repo) if previous is None else previous
    if custom:
        path = Path(custom).expanduser()
        return path if path.is_absolute() else repo / path
    return common / "hooks"


def trail_plan(repo, common, manifest):
    """What the trail wiring should become. Pure, like plugin_plan. Each piece is `ok`, `add`,
    `replace` (ours, out of date) or `clash` (the repo's or the user's own, left alone)."""
    if not trail_ready():
        return {"ready": False}
    config = load_json(get_config_path(), strict=True) or {}
    projects = config.get("projects", {})
    entry = next((projects[p].get("mcpServers", {}).get("trail")
                  for p in (str(repo), os.path.realpath(repo)) if p in projects), None)
    want = trail_server()
    if entry is None:
        mcp = "add"
    elif all(entry.get(k) == want[k] for k in ("command", "args", "env")):
        mcp = "ok"
    else:
        mcp = "replace" if manifest.get("trail_mcp") else "clash"
    hooks = {}
    for name in TRAIL_HOOKS:
        hook = hooks_dir(repo, common, manifest) / name
        text = hook.read_text(encoding="utf-8", errors="replace") if hook.exists() else None
        if text is None:
            state = "add"
        elif text == trail_hook():
            state = "ok"
        else:
            state = "replace" if TRAIL_HOOK_MARK in text else "clash"
        hooks[name] = (hook, state)
    return {"ready": True, "mcp": mcp, "hooks": hooks,
            "map": any((repo / d).is_dir() for d in TRAIL_MAP_DIRS)}


def trail_apply(repo, report, carry):
    """Wire trail-code: the MCP server at local scope, the rebuild hooks, and the first map,
    so a session has one before the first commit. Nothing else trail-code's own init writes:
    no prompt hooks, no statusline, no skill offers, no workspace."""
    plan = report["trail_plan"]
    if not plan["ready"]:
        return
    claude = report["claude"]
    if claude and plan["mcp"] in ("add", "replace"):
        if plan["mcp"] == "replace":
            run([claude, "mcp", "remove", "trail", "-s", "local"], cwd=repo, timeout=60)
        code, out = run([claude, "mcp", "add-json", "trail", json.dumps(trail_server()),
                         "-s", "local"], cwd=repo, timeout=60)
        if code == 0:
            carry["trail_mcp"] = True
        else:
            report["problems"].append(f"trail MCP server: {out[-200:]}")
    written = set(carry.pop("trail_hooks", []))
    if carry.get("trail_hook"):  # a manifest from before post-merge named one hook
        written.add(carry.pop("trail_hook"))
    for hook, state in plan["hooks"].values():
        if state in ("add", "replace"):
            hook.parent.mkdir(parents=True, exist_ok=True)
            with open(hook, "w", encoding="utf-8", newline="\n") as f:
                f.write(trail_hook())
            os.chmod(hook, 0o755)
            written.add(str(hook))
    if written:
        carry["trail_hooks"] = sorted(written)
    if not plan["map"]:
        started = time.time()
        code, out = run([shutil.which("node") or "node", str(trail_cli()), "build", str(repo)],
                        cwd=repo, timeout=600, env=TRAIL_ENV)
        if code == 0:
            report["trail_built"] = f"built in {time.time() - started:.0f}s"
        else:
            report["problems"].append(f"trail map build: {out[-200:]}")


def trail_strip(repo, report, manifest):
    """Undo trail_apply. The map is a cache and goes; learnings are yours and stay."""
    if manifest.get("trail_mcp") and report["claude"]:
        run([report["claude"], "mcp", "remove", "trail", "-s", "local"], cwd=repo, timeout=60)
    for path in manifest.get("trail_hooks", []) + [manifest.get("trail_hook")]:
        hook = Path(path) if path else None
        if hook and hook.exists() and TRAIL_HOOK_MARK in hook.read_text(encoding="utf-8", errors="replace"):
            hook.unlink()
    for d in TRAIL_MAP_DIRS:
        if (repo / d).is_dir() and not git(repo, "ls-files", d):
            shutil.rmtree(repo / d)
    trail = repo / ".trail"
    if (trail / "learnings").is_dir():
        report["kept"] = ".trail/learnings/ kept: your learnings, which git status now shows"
    elif trail.is_dir() and not git(repo, "ls-files", ".trail"):
        shutil.rmtree(trail)


# ---------------------------------------------------------------- repo discovery

def find_repos(paths):
    if paths:
        return [Path(p).expanduser() for p in paths]
    here = git(Path.cwd(), "rev-parse", "--show-toplevel")
    if here and Path(here).resolve() != SKILLS_ROOT:
        return [Path(here)]
    skills_owner = owner(git(SKILLS_ROOT, "remote", "get-url", "origin"))
    if not skills_owner:
        sys.exit("epf3-skills has no GitHub origin to match repos against. "
                 "Pass the repo paths: python3 setup.py <repo> ...")
    found = []
    for d in sorted(SKILLS_ROOT.parent.iterdir()):
        if d.resolve() == SKILLS_ROOT or not (d / ".git").exists():
            continue
        if owner(git(d, "remote", "get-url", "origin")) == skills_owner:
            found.append(d)
    if not found:
        sys.exit(f"No repos owned by {skills_owner} next to {SKILLS_ROOT}. "
                 "Pass the repo paths: python3 setup.py <repo> ...")
    return found


# ---------------------------------------------------------------- install pieces

def sources(vibe=False):
    items = {}
    for d in sorted((SKILLS_ROOT / "skills").iterdir()):
        # skills/vibe is the source of the user-level /vibe (install_user_commands), in no project.
        if (d / "SKILL.md").exists() and d.name != "vibe" and (not vibe or d.name in VIBE_SKILLS):
            items[f".claude/skills/{d.name}"] = d
    for f in sorted((SKILLS_ROOT / "agents").glob("*.md")):
        if f.name != "README.md" and (not vibe or f.stem in VIBE_AGENTS):
            items[f".claude/agents/{f.name}"] = f
    return items


def ours(target, source, manifest_paths, rel):
    """True when the path at target was put there by this script. The manifest decides first,
    so links left dangling by a moved epf3-skills checkout are still recognised."""
    if rel in manifest_paths:
        return True
    if target.is_symlink():
        try:
            return target.resolve() == source.resolve() or SKILLS_ROOT in target.resolve().parents
        except OSError:
            return False
    return rel in manifest_paths


def remove_path(p):
    if p.is_symlink() or p.is_file():
        p.unlink()
    elif p.is_dir():
        shutil.rmtree(p)


def place(source, target, mode):
    target.parent.mkdir(parents=True, exist_ok=True)
    if target.is_symlink() or target.exists():
        remove_path(target)
    if mode == "link":
        os.symlink(source, target, target_is_directory=source.is_dir())
    elif source.is_dir():
        shutil.copytree(source, target, ignore=shutil.ignore_patterns("__pycache__"))
    else:
        shutil.copy2(source, target)


def strip_exclude(common):
    path = common / "info" / "exclude"
    if not path.exists():
        return
    body = path.read_text(encoding="utf-8")
    if EXCLUDE_START in body and EXCLUDE_END in body:
        body = body[:body.index(EXCLUDE_START)] + body[body.index(EXCLUDE_END) + len(EXCLUDE_END):]
        path.write_text(body.strip("\n") + "\n" if body.strip() else "", encoding="utf-8")


def render_region(repo):
    """The marked region for this repo: the fences of SKILL.md (the one copy), the cache blocks
    only where the repo's stack calls for them."""
    text = (SKILLS_ROOT / "skills/setup-skills/SKILL.md").read_text(encoding="utf-8")
    fences = re.findall(r"```gitignore\n(.*?)```", text, re.S)
    tracked = git(repo, "ls-files").splitlines()
    has = lambda files, exts: any((repo / f).exists() for f in files) or any(t.endswith(exts) for t in tracked)
    applies = {"# python caches": has(("pyproject.toml", "requirements.txt"), ".py"),
               "# node caches": has(("package.json", "tsconfig.json"), (".ts", ".tsx"))}
    blocks = [f.strip("\n") for f in fences if applies.get(f.split("\n", 1)[0], True)]
    return "\n".join([REGION_START, "\n\n".join(blocks), REGION_END]) + "\n"


def find_region(lines):
    """The index range of the marked region in .gitignore's lines, None when there is none. A start
    marker with no end after it raises: the region's extent is unknown, and a guess would rewrite
    lines that are the repo's own."""
    marks = [l.rstrip() for l in lines]
    if REGION_START not in marks:
        return None
    start = marks.index(REGION_START)
    if REGION_END not in marks[start:]:
        raise ValueError(f"the region starts with {REGION_START!r} and no end line follows")
    return start, marks.index(REGION_END, start) + 1


def set_region(old, region):
    """`old` with its marked region replaced by `region`, or with `region` added at the end."""
    lines = old.splitlines(keepends=True)
    span = find_region(lines)
    if span is None:
        head = old if old.endswith("\n") or not old else old + "\n"
        return head + ("\n" if head else "") + region
    return "".join(lines[:span[0]]) + region + "".join(lines[span[1]:])


def drop_region(old):
    """`old` without its marked region, and without the blank line before it when the region ended
    the file: that line is the one set_region put there."""
    lines = old.splitlines(keepends=True)
    span = find_region(lines)
    if span is None:
        return old
    start, end = span
    if end == len(lines) and start > 0 and not lines[start - 1].strip():
        start -= 1
    return "".join(lines[:start] + lines[end:])


def apply_region(repo, check_only, report):
    """Rewrite the region of .gitignore, leaving every line outside it as it is. The edit stays
    uncommitted. report["region"] says what was done, or would be."""
    path = repo / ".gitignore"
    try:
        old = path.read_bytes().decode("utf-8") if path.exists() else ""
        new = set_region(old, render_region(repo))
    except ValueError as e:  # a start marker with no end, or text that is not UTF-8
        report["problems"].append(f".gitignore left as it is: {e}")
        return
    update = REGION_START in old.splitlines()
    if new == old:
        report["region"] = "unchanged"
    elif check_only:
        report["region"] = "would update" if update else "would add"
    else:
        path.write_bytes(new.encode("utf-8"))
        report["region"] = "updated" if update else "added"
        report["edited"] = True


def strip_region(repo):
    """Remove the region from .gitignore, and the file with it when Install made it and nothing
    else is in it. Returns whether the file changed."""
    path = repo / ".gitignore"
    if not path.exists():
        return False
    old = path.read_bytes().decode("utf-8")
    new = drop_region(old)
    if new == old:
        return False
    if not new and not git(repo, "ls-files", ".gitignore"):
        path.unlink()
    else:
        path.write_bytes(new.encode("utf-8"))
    return True


def is_our_hook(h):
    cmd = h.get("command", "")
    return any(rel in cmd for rel in (HOOKS_REL, GIT_GUARD_REL, QUARANTINE_GUARD_REL, JOURNAL_REL)
               + (VIBE_REL,) + RETIRED_HOOK_RELS)


def hook_settings(py):
    def cmd(rel):
        return f'"{py}" "$CLAUDE_PROJECT_DIR/{rel}"'
    guards = load_module(SKILLS_ROOT / "skills/setup-skills/hooks/guards.py", "guards")
    agent_guards = [guard for rows in guards.AGENT_GUARDS.values() for guard in rows]
    watched = set().union(*(tools for tools, _ in guards.GUARDS + agent_guards))
    return {
        "SessionStart": [{"matcher": "startup|resume|clear|compact", "hooks": [
            {"type": "command", "timeout": 10, "command": cmd(f"{HOOKS_REL}/session-brief.py")},
            {"type": "command", "timeout": 10,
             "command": cmd(f"{HOOKS_REL}/session-brief.py") + " --runs"},
            {"type": "command", "timeout": 5, "command": cmd(JOURNAL_REL)}]}],
        # The dispatch journal: every subagent and workflow run, for /recover after a restart.
        "SubagentStart": [{"hooks": [{"type": "command", "timeout": 5, "command": cmd(JOURNAL_REL)}]}],
        "SubagentStop": [{"hooks": [{"type": "command", "timeout": 5, "command": cmd(JOURNAL_REL)}]}],
        "PostToolUse": [{"matcher": "Agent|Task|Workflow", "hooks": [
            {"type": "command", "timeout": 5, "command": cmd(JOURNAL_REL)},
            # A dispatch that ran empties the edit window; a denied one never reaches here.
            {"type": "command", "timeout": 5, "command": cmd(f"{HOOKS_REL}/edit-counter.py")}]},
            # The journal records each background shell, so /pause can stop it after a compaction.
            {"matcher": "Bash", "hooks": [{"type": "command", "timeout": 5, "command": cmd(JOURNAL_REL)}]},
            # Advisory only: counts the main thread's inline edits, never denies.
            {"matcher": "Edit|Write|NotebookEdit", "hooks": [
                {"type": "command", "timeout": 5, "command": cmd(f"{HOOKS_REL}/edit-counter.py")}]}],
        "UserPromptSubmit": [{"hooks": [
            {"type": "command", "timeout": 5, "command": cmd(f"{HOOKS_REL}/edit-counter.py")},
            # Points the user at /recover while an old process's report is undelivered.
            {"type": "command", "timeout": 5, "command": cmd(JOURNAL_REL)},
            # Names the commands typed on a message's later lines, which Claude Code does not start.
            {"type": "command", "timeout": 5, "command": cmd(f"{HOOKS_REL}/typed-commands.py")}]}],
        # Advisory only: tells the user, never the model, when the context is worth clearing.
        "Stop": [{"hooks": [
            {"type": "command", "timeout": 5, "command": cmd(f"{HOOKS_REL}/context-nudge.py")}]}],
        # One process per tool call: guards.py holds which guard watches which tool.
        "PreToolUse": [
            {"matcher": "|".join(sorted(watched)), "hooks": [
                {"type": "command", "timeout": guards.TIMEOUT, "command": cmd(GUARDS_REL)}]},
        ],
    }


def vibe_hook_settings(py):
    """The advice, one hook per rules file so neither passes the harness's limit on a hook's text."""
    command = f'"{py}" "{(SKILLS_ROOT / VIBE_REL).as_posix()}" advice'
    return {"SessionStart": [{"matcher": "startup|resume|clear|compact", "hooks": [
        {"type": "command", "timeout": 10, "command": f"{command} {part}"} for part in ("code", "ui")]}]}


def write_settings(repo, common, py, manifest, vibe=False):
    """Wire the hooks. Records in the manifest what it created, so --remove undoes exactly that."""
    path = repo / ".claude" / "settings.local.json"
    try:
        settings = load_json(path, strict=True)
    except ValueError:
        return ".claude/settings.local.json is not valid JSON; left untouched, hooks not wired"
    if settings is None:
        settings = {}
        manifest.setdefault("created_settings", True)
    before = json.dumps(settings, sort_keys=True)
    strip_hooks(settings, is_our_hook)
    hooks = settings.setdefault("hooks", {})
    for event, groups in (vibe_hook_settings(py) if vibe else hook_settings(py)).items():
        hooks.setdefault(event, []).extend(groups)
    deps = [d for d in DEP_DIRS if (repo / d).is_dir()]
    if deps and "symlinkDirectories" not in settings.get("worktree", {}):
        settings.setdefault("worktree", {})["symlinkDirectories"] = deps
        manifest["added_worktree"] = True
    if not vibe:  # the vibe setup installs no /ship, so the bundled one stays
        overrides = settings.setdefault("skillOverrides", {})
        for name, state in skill_overrides().items():
            overrides.setdefault(name, state)  # a value already there is the user's decision
        # skillOverrides turns the bundled /ship off but leaves it holding the name; only this frees it.
        if "disableBundledSkills" not in settings:
            settings["disableBundledSkills"] = True
            manifest["added_bundled_off"] = True
    if json.dumps(settings, sort_keys=True) != before:
        if path.exists():
            shutil.copy2(path, common / "epf3-settings.local.json.bak")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(settings, indent=2) + "\n", encoding="utf-8")
    return None


def contradictions(repo):
    found = []
    tracked = git(repo, "ls-files", ".claude", "CLAUDE.md", "AGENTS.md").splitlines()
    for rel in tracked:
        p = repo / rel
        if not p.is_file():
            continue
        text = p.read_text(encoding="utf-8", errors="replace")
        for pattern, why in CONTRADICTIONS:
            m = pattern.search(text)
            if m:
                found.append(f"{rel} says '{m.group(0)}', but {why}")
    return found


def main_only(repo):
    """Whether the repo takes work straight on main, by guard-git.py's list, the one copy."""
    path = SKILLS_ROOT / "skills/ship/hooks/guard-git.py"
    return load_module(path, "guard_git").main_only(str(repo))


def skill_overrides():
    """The skillOverrides entries setup writes: Claude Code's bundled skills that epf3's replace,
    off. Their names are session-brief.py's REPLACED_SKILLS, the one copy, so the gap check and
    the write cannot drift."""
    path = SKILLS_ROOT / "skills/setup-skills/hooks/session-brief.py"
    return {name: "off" for name in load_module(path, "session_brief").REPLACED_SKILLS}


def bundled_plan(repo):
    """The disableBundledSkills value already in settings.local.json, or None when it is absent
    or the file is not valid JSON, so the report says whether setup adds it or keeps it."""
    try:
        settings = load_json(repo / ".claude" / "settings.local.json", strict=True) or {}
    except ValueError:
        return None
    return settings.get("disableBundledSkills")


def override_plan(repo):
    """The two entries already in settings.local.json, name to value, so the report says which
    setup adds and which it keeps. None when the file is not valid JSON: write_settings leaves it
    alone."""
    try:
        settings = load_json(repo / ".claude" / "settings.local.json", strict=True) or {}
    except ValueError:
        return None
    return {n: v for n, v in settings.get("skillOverrides", {}).items() if n in skill_overrides()}


def onboard_items(repo):
    items = []
    if not main_only(repo) and not git(repo, "branch", "-r", "--list", "origin/development"):
        items.append("no development branch on origin (every integration branch is development)")
    claude_md = repo / "CLAUDE.md"
    if not (claude_md.exists() and "## Agent workflow" in claude_md.read_text(encoding="utf-8", errors="replace")):
        items.append("no Agent workflow block in CLAUDE.md")
    if not (repo / ".pre-commit-config.yaml").exists():
        items.append("no .pre-commit-config.yaml (the commit gate)")
    if not (repo / "docs" / "ARCHITECTURE.md").exists():
        items.append("no docs/ARCHITECTURE.md (the first recon map)")
    return items + contradictions(repo)


# ---------------------------------------------------------------- per repo

def status_lines(repo):
    """git status lines except .gitignore's: its marked region is Install's own edit, reported
    by name (apply_region), and every line outside the region is kept as it was."""
    out = git(repo, "status", "--porcelain", "--untracked-files=all")
    return {l for l in out.splitlines() if not l.endswith(" .gitignore")}


def vibe_module():
    return load_module(SKILLS_ROOT / VIBE_REL, "vibe")


def place_items(repo, items, mode, manifest_paths, check_only):
    """Put `items` in the repo and drop what an earlier run installed and they no longer hold."""
    installed, clashes, stale = [], [], []
    for rel, source in items.items():
        target = repo / rel
        if (target.exists() or target.is_symlink()) and not ours(target, source, manifest_paths, rel):
            clashes.append(rel)
            continue
        installed.append(rel)
        if not check_only:
            place(source, target, mode)
    for rel in manifest_paths - set(items):
        target = repo / rel
        if target.exists() or target.is_symlink():
            stale.append(rel)
            if not check_only:
                remove_path(target)
    return installed, clashes, stale


def take_hooks_path(repo, common, py, record, check_only, report):
    """Point the repo's core.hooksPath at the vibe hooks folder, which chains to the hooks git ran
    until now. `record` is what an earlier run noted; returns what --remove and the move up put
    back: the folder, and the repo's own value from before."""
    vibe = vibe_module()
    folder = vibe.get_project_hooks_dir(str(repo))
    local = get_local_hooks_path(repo)
    if local and local not in (str(folder), record.get("folder")):  # not ours, now or before a move
        previous = local
    elif record:  # ours, or unset since: what an earlier run noted still stands
        previous = record["previous"]
    else:
        previous = "" if local == "" else None
    chain = os.path.expanduser(previous) if previous else get_shared_hooks_path(repo)
    if not chain or os.path.realpath(os.path.join(repo, chain)) == os.path.realpath(folder):
        chain = str(common.resolve() / "hooks")
    was_off = bool(record) and not vibe.stops_are_on(str(repo))
    kept = {"folder": str(folder), "previous": previous}
    if check_only:
        if was_off:
            report["stops"] = (f"off: core.hooksPath is {local or 'unset'}, not {folder}; "
                               "/setup-skills vibe turns them on")
        return kept
    vibe.clear_hooks(folder)
    vibe.write_hooks(folder, py, chain)
    run(["git", "-C", str(repo), "config", "--local", "--replace-all", "core.hooksPath", str(folder)])
    if not vibe.stops_are_on(str(repo)):
        report["problems"].append("the two hard stops are NOT installed: git does not take "
                                  f"core.hooksPath {folder}")
    elif was_off:
        report["stops"] = (f"were off: core.hooksPath was {local or 'unset'}, not {folder}. On "
                           "again. A tool that resets it (husky does on install) turns them off; "
                           "/setup-skills vibe turns them back on")
    else:
        report["stops"] = f"on: git hooks in {folder}, which also run the hooks in {chain}"
    return kept


def release_hooks_path(repo, manifest):
    """Undo take_hooks_path: the repo's own core.hooksPath comes back and the hooks go. A value
    something else has set since stays."""
    record = manifest.get("vibe_hooks_path")
    if not record:
        return
    vibe = vibe_module()
    if is_release_due(repo, record):
        put = (["--unset-all", "core.hooksPath"] if record["previous"] is None
               else ["--replace-all", "core.hooksPath", record["previous"]])
        run(["git", "-C", str(repo), "config", "--local", *put])
    vibe.clear_hooks(vibe.get_project_hooks_dir(str(repo)))


def is_real_account():
    """Whether this run writes into the account's own home, not a scratch HOME that stands in for
    one, as the suite's runs from a ticket worktree do."""
    try:
        import pwd
    except ImportError:  # Windows
        return True
    return os.path.realpath(Path.home()) == os.path.realpath(pwd.getpwuid(os.getuid()).pw_dir)


def install_user_commands(py, check_only):
    """/vibe, with the session's git hooks beside it, and /setup-skills in the user's skills
    folder: both are typed in projects that have no epf3 files. Written from templates, so a
    machine that cannot symlink gets the same. Returns the lines to report."""
    vibe = vibe_module()
    skills = vibe.user_skills_dir()
    lines = []
    for name, template in (("vibe", "SKILL.md"), ("setup-skills", "setup-skills.md")):
        target = skills / name / "SKILL.md"
        if target.exists() and "epf3 (setup-skills)" not in target.read_text(encoding="utf-8",
                                                                              errors="replace"):
            lines.append(f"  CLASH              {target} is not ours; left in place")
            continue
        if check_only:
            continue
        text = (SKILLS_ROOT / "skills/vibe" / template).read_text(encoding="utf-8")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text.replace("{checkout}", SKILLS_ROOT.as_posix()).replace("{python}", py),
                          encoding="utf-8")
        if name == "vibe":
            vibe.write_hooks(skills / name / "hooks", py)
    return lines


def install_vibe(repo, mode, py, check_only, report):
    manifest_path = report["common"] / "epf3-install.json"
    manifest = load_json(manifest_path, strict=True) or {}
    installed, clashes, stale = place_items(repo, sources(vibe=True), mode,
                                            set(manifest.get("installed", [])), check_only)
    report.update(linked=len(installed), clashes=clashes, stale_removed=stale)
    apply_region(repo, check_only, report)
    hooks_path = take_hooks_path(repo, report["common"], py, manifest.get("vibe_hooks_path", {}),
                                 check_only, report)
    if check_only:
        return
    carry = {k: manifest[k] for k in ("created_settings", "added_worktree", "slot_link")
             if k in manifest}
    if report.get("slot_linked"):
        carry["slot_link"] = str(SLOT_BIN)
    problem = write_settings(repo, report["common"], py, carry, vibe=True)
    if problem:
        report["problems"].append(problem)
    manifest_path.write_text(json.dumps({
        "vibe": True, "skills_root": str(SKILLS_ROOT), "mode": mode, "installed": installed,
        "vibe_hooks_path": hooks_path, "commit": git(SKILLS_ROOT, "rev-parse", "HEAD"), "python": py,
        "date": time.strftime("%Y-%m-%d"), **carry,
    }, indent=2) + "\n", encoding="utf-8")


def report_vibe(repo, mode, py, check_only, report):
    """Install the vibe setup into one repo and print what happened. A repo with the full setup
    is left as it is."""
    if vibe_module().state(str(repo)) == "full":
        print("  unchanged          this project keeps its full setup: no vibe mode here. "
              "For a small change use minidiff")
        return
    install_vibe(repo, mode, py, check_only, report)
    verb = "would install" if check_only else "installed"
    print(f"  {verb:18} {report['linked']} skills and agents ({mode}), the vibe setup")
    if report["region"]:
        print(f"  {'.gitignore':18} epf3 region {report['region']}")
    for rel in report["clashes"]:
        print(f"  CLASH              {rel} is the repo's own; left in place, ours not installed")
    if report.get("stops"):
        print(f"  hard stops         {report['stops']}")
    code, out = (0, "") if check_only else vibe_module().run_prek(repo, "install-hooks")
    if code == 0:
        print(f"  secret scanner     {'not checked' if check_only else 'ready'}")
    else:
        print(f"  YOURS              the secret scanner is missing, so commits go through unscanned: "
              f"{out[-200:]}")


def install(repo, mode, py, check_only, report):
    manifest_path = report["common"] / "epf3-install.json"
    manifest = load_json(manifest_path, strict=True) or {}
    manifest_paths = set(manifest.get("installed", []))
    report["from_vibe"] = bool(manifest.get("vibe"))
    before_status = status_lines(repo)
    before_tracked = git(repo, "diff", "HEAD", "--stat", "--", ".", ":(exclude).gitignore")

    installed, clashes, stale = place_items(repo, sources(), mode, manifest_paths, check_only)
    report["linked"] = len(installed)
    report["clashes"] = clashes
    report["stale_removed"] = stale
    report["plugin_plan"] = plan = plugin_plan(repo)
    if plan["bad_json"]:
        report["problems"].append(".claude/settings.local.json is not valid JSON; "
                                  "plugins left untouched")
    report["override_plan"] = override_plan(repo)
    report["bundled_plan"] = bundled_plan(repo)
    if not check_only:
        release_hooks_path(repo, manifest)  # first: trail and prek put hooks where git looks
    report["trail_plan"] = trail_plan(repo, report["common"], manifest)
    apply_region(repo, check_only, report)
    if check_only:
        return
    carry = {k: manifest[k] for k in
             ("created_settings", "added_worktree", "added_bundled_off", "plugins", "marketplaces",
              "trail_mcp", "trail_hook", "trail_hooks", "slot_link") if k in manifest}
    if report.get("slot_linked"):
        carry["slot_link"] = str(SLOT_BIN)
    problem = write_settings(repo, report["common"], py, carry)
    if problem:
        report["problems"].append(problem)
    plugin_apply(repo, report, carry)
    trail_apply(repo, report, carry)
    if report["trail_plan"]["ready"]:
        carry["trail_cli"] = str(trail_cli())  # the trail skill reads it for `trail note`
    manifest_path.write_text(json.dumps({
        "skills_root": str(SKILLS_ROOT), "mode": mode, "installed": installed,
        "commit": git(SKILLS_ROOT, "rev-parse", "HEAD"), "python": py,
        "date": time.strftime("%Y-%m-%d"), **carry,
    }, indent=2) + "\n", encoding="utf-8")

    if (repo / ".pre-commit-config.yaml").exists() and shutil.which("prek"):
        code, out = run(["prek", "install", "--hook-type", "pre-commit", "--hook-type", "commit-msg",
                         "--hook-type", "pre-push"], cwd=repo, timeout=120)
        report["prek"] = "hooks installed" if code == 0 else f"prek install failed: {out[-200:]}"

    new_lines = status_lines(repo) - before_status
    if new_lines:
        report["problems"].append("install added lines to git status: " + ", ".join(sorted(new_lines)[:5]))
    if git(repo, "diff", "HEAD", "--stat", "--", ".", ":(exclude).gitignore") != before_tracked:
        report["problems"].append("tracked files changed during install")
    for script in ("session-brief.py", "guard-dispatch.py", "guard-limits.py", "edit-counter.py",
                   "context-nudge.py", "machine.py", "suite-advice.py", "typed-commands.py", "guards.py"):
        if not (repo / HOOKS_REL / script).exists():
            report["problems"].append(f"{HOOKS_REL}/{script} missing after install")
    if not (repo / QUARANTINE_GUARD_REL).exists():
        report["problems"].append(f"{QUARANTINE_GUARD_REL} missing after install")


def remove(repo, report):
    manifest_path = report["common"] / "epf3-install.json"
    manifest = load_json(manifest_path, strict=True) or {}
    plugin_strip(repo, report, manifest)
    trail_strip(repo, report, manifest)
    release_hooks_path(repo, manifest)
    items = sources()
    removed = 0
    for rel in set(manifest.get("installed", [])) | set(items):
        target = repo / rel
        if (target.exists() or target.is_symlink()) and ours(target, items.get(rel, SKILLS_ROOT),
                                                              set(manifest.get("installed", [])), rel):
            remove_path(target)
            removed += 1
    strip_exclude(report["common"])
    try:
        report["edited"] = strip_region(repo)
    except ValueError as e:  # a start marker with no end, or text that is not UTF-8
        report["problems"].append(f".gitignore left as it is: {e}")
    path = repo / ".claude" / "settings.local.json"
    try:
        settings = load_json(path, strict=True)
    except ValueError:
        settings = None
    if settings is not None:
        strip_hooks(settings, is_our_hook)
        if manifest.get("added_worktree"):
            settings.get("worktree", {}).pop("symlinkDirectories", None)
            if settings.get("worktree") == {}:
                del settings["worktree"]
        overrides = settings.get("skillOverrides", {})
        for name, state in skill_overrides().items():
            if overrides.get(name) == state:
                del overrides[name]
        if manifest.get("added_bundled_off") and settings.get("disableBundledSkills") is True:
            del settings["disableBundledSkills"]
        for key in ("enabledPlugins", "extraKnownMarketplaces", "skillOverrides"):
            if settings.get(key) == {}:
                del settings[key]
        if manifest.get("created_settings") and not settings:
            path.unlink()
        else:
            path.write_text(json.dumps(settings, indent=2) + "\n", encoding="utf-8")
    for kind in ("skills", "agents"):
        d = repo / ".claude" / kind
        if d.is_dir() and not any(d.iterdir()) and not git(repo, "ls-files", f".claude/{kind}"):
            d.rmdir()
    claude = repo / ".claude"
    if claude.is_dir() and not any(claude.iterdir()):
        claude.rmdir()
    if manifest_path.exists():
        manifest_path.unlink()
    report["removed"] = removed


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("repos", nargs="*")
    ap.add_argument("--check", action="store_true", help="report only; change nothing")
    ap.add_argument("--remove", action="store_true", help="undo the install")
    ap.add_argument("--vibe", action="store_true", help="install the vibe setup, not the full one")
    args = ap.parse_args()

    here = git(Path.cwd(), "rev-parse", "--show-toplevel")
    # From the checkout with no paths the run sweeps the sibling repos.
    swept = not args.repos and not (here and Path(here).resolve() != SKILLS_ROOT)
    if args.vibe and swept:
        sys.exit("The vibe setup is chosen per project: run this in it, or pass its path.")
    if not (args.remove or args.check) and is_real_account():
        refuse_linked_worktree(str(SKILLS_ROOT))  # the user-level and vibe hooks name this checkout
    repos = find_repos(args.repos)
    mode = "link" if can_symlink() else "copy"
    py = python_command()
    # The vibe setup needs prek, for the secret scanner, and nothing else of the machine.
    minimal = args.remove or args.vibe
    handoff, notes = ([], []) if minimal else machine_report()
    prek_state, prek_note = ("n/a", None) if args.remove else ensure_prek(args.check)
    if prek_note:
        handoff.append(prek_note)
    trail_state, trail_note = ("n/a", None) if minimal else ensure_trail(args.check)
    if trail_note:
        handoff.append(trail_note)
    # the vibe setup's experimenter runs through it too
    slot_state, slot_note = ("n/a", None) if args.remove else ensure_slot_link(args.check, recorded_slot_links(repos))
    if slot_note:
        handoff.append(slot_note)
    slot_linked = slot_state in ("present", "linked", "repaired") and not args.check
    ships_ui = not minimal and any(frontend_signal(r.resolve()) for r in repos)
    chromium_state, chromium_note = ensure_chromium(args.check) if ships_ui else ("n/a", None)
    if chromium_note:
        handoff.append(chromium_note)

    failed = False
    print(f"epf3-skills  {SKILLS_ROOT}")
    if not args.remove:
        for line in install_user_commands(py, args.check):
            print(line)
    if not minimal:
        print(f"mode               {mode}" + ("  (this machine cannot symlink: re-run after every pull)"
                                               if mode == "copy" else ""))
        print(f"hooks run with     {py}")
        print(f"prek               {prek_state}")
        print(f"trail-code         {trail_state}  ({trail_home()})")
        print(f"epf3-slot          {slot_state}  ({SLOT_BIN})")
        print(f"audit chromium     {chromium_state}" + ("" if ships_ui else "  (no repo ships a UI)"))
        browser = browser_state()
        print(f"browser            {browser}")
        if browser == "not connected":
            print("ASK                connect your Windows browser? Every session on this machine could then "
                  "act in the browser you are signed in to")
    for repo in repos:
        repo = repo.resolve()
        print(f"\n{repo}")
        top = git(repo, "rev-parse", "--show-toplevel")
        if not top or Path(top).resolve() != repo:
            print("  skipped: not the top of a git repo")
            failed = True
            continue
        common = Path(git(repo, "rev-parse", "--git-common-dir"))
        common = common if common.is_absolute() else repo / common
        # Only a run inside a vibe repo moves it up: a sweep, or /sync-skills naming every
        # installed repo, refreshes it as it is.
        inside = bool(here) and Path(here).resolve() == repo
        was_vibe = bool((load_json(common / "epf3-install.json") or {}).get("vibe"))
        vibe = args.vibe or (was_vibe and not inside)
        # A vibe install needs no GitHub origin, so neither does taking it out.
        if not vibe and not (args.remove and was_vibe) and "github.com" not in git(repo, "remote", "get-url", "origin"):
            print("  skipped: the full setup needs a GitHub origin, and that is what this project "
                  "is missing. It stays on the vibe setup" if was_vibe else
                  "  skipped: origin is not a GitHub repo")
            failed = True
            continue
        report = {"common": common, "problems": [], "prek": None, "region": None, "edited": False,
                  "claude": shutil.which("claude"), "slot_linked": slot_linked}

        if args.remove:
            remove(repo, report)
            print(f"  removed            {report['removed']} installed skills and agents, the "
                  ".gitignore region, the exclude block an earlier install wrote, the hook entries "
                  "and the trail wiring")
            if report.get("kept"):
                print(f"  kept               {report['kept']}")
            if report["edited"]:
                handoff.append(f"commit .gitignore in {repo}: Install removed its epf3 region, "
                               "and Install never commits")
            for p in report["problems"]:
                print(f"  PROBLEM            {p}")
                failed = True
            continue

        if vibe:
            report_vibe(repo, mode, py, args.check, report)
            for p in report["problems"]:
                print(f"  PROBLEM            {p}")
                failed = True
            if report["edited"]:
                handoff.append(f"commit .gitignore in {repo}: Install changed its epf3 region, "
                               "and Install never commits")
            continue

        install(repo, mode, py, args.check, report)
        verb = "would install" if args.check else "installed"
        print(f"  {verb:18} {report['linked']} skills and agents ({mode})")
        if report["from_vibe"]:
            print("  moved up           from the vibe setup to the full one: /setup-skills onboard "
                  "now adds the commit gate and writes the map; earlier commits stay as they are")
        if report["region"]:
            print(f"  {'.gitignore':18} epf3 region {report['region']}")
        if report["edited"]:
            handoff.append(f"commit .gitignore in {repo}: Install changed its epf3 region, "
                           "and Install never commits")
        for rel in report["clashes"]:
            print(f"  CLASH              {rel} is the repo's own; left in place, ours not installed")
        for rel in report["stale_removed"]:
            print(f"  removed stale      {rel}")
        if report["prek"]:
            print(f"  commit gate        {report['prek']}")
        present = report["override_plan"]
        if present is not None:
            add = "would add" if args.check else "added"
            says = ", ".join(f"{name} {present[name]} (already there)" if name in present
                             else f"{name} {state} ({add})" for name, state in skill_overrides().items())
            print(f"  {'skillOverrides':18} {says} in .claude/settings.local.json")
            bundled = report.get("bundled_plan")
            state = (f"{json.dumps(bundled)} (already there)" if bundled is not None
                     else f"true ({add})")
            print(f"  {'disableBundledSkills':18} {state} in .claude/settings.local.json")
        plan = report["plugin_plan"]
        # without the CLI nothing was done, so the line says would, not did
        done = report["claude"] and not args.check
        print(f"  frontend repo      {plan['signal'] or 'no: the design plugins are not installed'}")
        for pid in plan["add"]:
            print(f"  {'installed' if done else 'would install':18} plugin {pid}")
        for name in plan["retire_marketplaces"]:
            print(f"  {'removed' if done else 'would remove':18} marketplace {name}")
        for scope in ("local", "user", "project"):
            for pid in plan["drop"].get(scope, []):
                word = "uninstalled" if done else "would uninstall"
                why = "" if scope == "local" else f"  ({scope} scope: it loads outside this repo too)"
                print(f"  {word:18} plugin {pid}{why}")
        for pid in plan["drop"].get("project-tracked", []):
            print(f"  onboard            {pid} is enabled in .claude/settings.json, which is "
                  "tracked: drop it in the onboard commit")
        langs = ", ".join("{} ({} files)".format(l["plugin"].split("-lsp@")[0], l["files"])
                          for l in plan["lsp"])
        print(f"  language servers   {langs or f'none: no language has {LSP_MIN_FILES} tracked files'}")
        for l in plan["lsp"]:
            if not shutil.which(l["binary"]):
                item = (f"install {l['binary']} ({l['hint']}): the {l['plugin'].split('@')[0]} plugin "
                        "starts it, and without it Claude Code has no language server to start")
                if item not in handoff:
                    handoff.append(item)
        tp = report["trail_plan"]
        if not tp["ready"]:
            print("  trail              not wired: trail-code is not built on this machine"
                  + (" yet" if args.check else ""))
        else:
            states = [("trail MCP server", tp["mcp"], True)]
            states += [(f"{name} hook", state, False) for name, (_, state) in tp["hooks"].items()]
            for what, state, needs_cli in states:
                if state == "clash":
                    print(f"  CLASH              {what}: one that is not ours is in place; left alone")
                elif state != "ok":
                    did = not args.check and (report["claude"] or not needs_cli)
                    print(f"  {'installed' if did else 'would install':18} {what}")
            built = report.get("trail_built") or ("present" if tp["map"] else
                                                  "would build" if args.check else "not built")
            print(f"  trail map          {built}")
        t = trusted(repo)
        if t is False:
            print("  YOURS              start `claude` in this repo once and accept the trust prompt: "
                  "until then Claude Code skips the agents' guard hooks, and only you can accept it")
        for item in onboard_items(repo):
            print(f"  onboard            {item}")
        for p in report["problems"]:
            print(f"  PROBLEM            {p}")
            failed = True

    if handoff:
        print("\nYOURS (this script cannot do these):")
        for h in handoff:
            print(f"  - {h}")
    if not minimal and not args.check:
        print("\nOnboard items are once per repo: /setup-skills onboard, "
              "from a Claude session in that repo.")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
