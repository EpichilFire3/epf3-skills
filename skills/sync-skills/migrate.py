#!/usr/bin/env python3
"""Move a repo's old top-level epf3 working folders under the working root, .epf3/.

  python3 migrate.py [repo]            migrate the repo (default: the one you are in)
  python3 migrate.py [repo] --check    say what it would do; change nothing
  python3 migrate.py [repo] --confirm  the user said yes to the ticket edits an earlier run listed

/sync-skills runs it in the repo it runs in, and only there. In order: it refuses while a live
session, a running one-shot or epic run, or an unfinished dispatch is in the repo (there is no
override; /recover drop clears what a crash left); lists the open tickets whose spec path names an
old folder and waits for one yes (--confirm); edits those tickets; moves each old folder's files
into its working folder, a folder with a name clash left whole; rewrites old working paths in the
moved files, in the agent workflow block of CLAUDE.md and in the pre-commit agent-litter entry,
and brings old ship ledger headers to the current format; strips the old exclude block and the
old unmarked .gitignore blocks and writes Install's marked region; removes the merged clean
agent worktrees and their branches; and commits what it changed in tracked files, in at most
three commits under one ticket it files, or in none when nothing tracked changed.

Exit status: 0 migrated, already migrated, or --check; 1 refused or failed; 4 waiting for the
user's yes (nothing changed). Python 3.9 or later, stdlib only.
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

HERE = os.path.dirname(os.path.realpath(__file__))
MAX_TEXT_BYTES = 5_000_000


def load_hook(*parts):
    """A sibling skill's script as a module, loaded at run time from the checkout."""
    sys.dont_write_bytecode = True
    spec = importlib.util.spec_from_file_location("epf3_" + parts[-1][:-3].replace("-", "_"),
                                                  os.path.join(HERE, "..", *parts))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


PATHS = load_hook("setup-skills", "hooks", "paths.py")

# The one place a tracked file names an old working folder: old path -> new path.
OLD_TO_NEW = {old: PATHS.FOLDERS[old[1:]] for old in (
    ".brainstorm", ".research", ".experiment", ".recon", ".spec", ".implement", ".implement-tests",
    ".run-tests", ".wizard", ".devops", ".ship", ".diagnose", ".dispatch", ".oneshot")}
OLD_NAMES = {old[1:] for old in OLD_TO_NEW}
NAME_ALTERNATION = "|".join(sorted(OLD_NAMES, key=len, reverse=True))
# Every header text Onboard wrote above a .gitignore block. Repos decorated them differently.
OLD_BLOCKS = ("epf3 working files", "temp files", "python caches", "node caches")
ABSOLUTE_FORM = r"/\.(" + NAME_ALTERNATION + r")(?![\w-])"
# At a token's start or after `./`; not after a word, "*", "~", "." or "/": `src/.spec/x`,
# `*.spec.ts` and `~/.wizard` are not working paths.
RELATIVE_FORM = re.compile(r"(?:(?<![\w*~./\\-])|(?<=(?<![\w.])\./))\.(" + NAME_ALTERNATION
                           + r")(?![\w-])(?!\.\w)")
TRACKED = ("CLAUDE.md", ".pre-commit-config.yaml", ".gitignore")
SPEC_LINE = re.compile(r"[\s>*_-]*(Spec|Supersedes):")


def git(root, *args):
    """(exit code, stdout, stderr); 127 when git could not run."""
    try:
        r = subprocess.run(["git", "-C", root, *args], capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.SubprocessError) as exc:
        return 127, "", str(exc)
    return r.returncode, r.stdout.strip(), r.stderr.strip()


def rewrite_paths(text, root):
    """`text` with every old working path rewritten to the new one, in the form `.ship/...` and in
    the absolute form `<root>/.ship/...`; the same table for both, the rewrite idempotent."""
    text = re.sub(re.escape(root) + ABSOLUTE_FORM,
                  lambda m: root + "/" + OLD_TO_NEW["." + m.group(1)], text)
    return RELATIVE_FORM.sub(lambda m: OLD_TO_NEW["." + m.group(1)], text)


def find_old_folder(name):
    return next(old for old, new in OLD_TO_NEW.items() if new == PATHS.FOLDERS[name])


def find_old_folders(root):
    """The old top-level working folders still in the main checkout `root`."""
    return [old for old in OLD_TO_NEW if os.path.isdir(os.path.join(root, old))
            and not os.path.islink(os.path.join(root, old))]


def read_text(path):
    """The file's text as bytes decoded, or None for a link, a binary file or one too big to be a
    ledger: rewriting those could only corrupt them."""
    if os.path.islink(path) or os.path.getsize(path) > MAX_TEXT_BYTES:
        return None
    with open(path, "rb") as f:
        data = f.read()
    try:
        return None if b"\0" in data else data.decode("utf-8")
    except UnicodeDecodeError:
        return None


def write_text(path, text):
    with open(path, "wb") as f:  # bytes: a CRLF file stays CRLF
        f.write(text.encode("utf-8"))


def list_entries(folder):
    """(path relative to folder, is_dir) of everything under it, a folder before what it holds. A
    link is an entry of its own and is never followed."""
    entries = []
    for here, dirs, files in os.walk(folder):
        links = [d for d in dirs if os.path.islink(os.path.join(here, d))]
        dirs[:] = [d for d in dirs if d not in links]
        rel = os.path.relpath(here, folder)
        prefix = "" if rel == "." else rel + os.sep
        entries += [(prefix + d, True) for d in dirs] + [(prefix + f, False) for f in files + links]
    return entries


def find_clashes(new, entries):
    """The entries whose name is taken in the new folder: a file by anything, a folder by a non-folder."""
    return [rel for rel, is_dir in entries
            if os.path.lexists(os.path.join(new, rel)) and not (is_dir and os.path.isdir(os.path.join(new, rel)))]


def move_entries(old, new, entries):
    """Move each file of `old` to the same relative path under `new`, then drop the folders left
    empty. Returns the new paths of the moved files."""
    os.makedirs(new, exist_ok=True)
    moved = []
    for rel, is_dir in entries:
        target = os.path.join(new, rel)
        if is_dir:
            os.makedirs(target, exist_ok=True)
        else:
            shutil.move(os.path.join(old, rel), target)
            moved.append(target)
    for rel in [rel for rel, is_dir in reversed(entries) if is_dir] + [""]:
        try:
            os.rmdir(os.path.join(old, rel))
        except OSError:  # something wrote into it meanwhile: it stays, and the next run sees it
            pass
    return moved


def convert_ship_header(number, text):
    """`text` of ship ledger <number>.md in the current header (title `# ship #<n>`, a blank line,
    then `Status:` carrying the last Status: line of the file) when it has the old one: another
    title and no Status: line before the first `##` heading. Anything else comes back unchanged."""
    lines = text.splitlines(keepends=True)
    if not lines or not lines[0].startswith("# ") or lines[0].rstrip() == f"# ship #{number}":
        return text
    head = []
    for line in lines[1:]:
        if line.startswith("## "):
            break
        head.append(line)
    last = [line for line in lines if line.startswith("Status:")]
    if any(line.startswith("Status:") for line in head) or not last:
        return text
    rest = lines[1:]
    if rest and not rest[0].strip():
        rest = rest[1:]
    return f"# ship #{number}\n\nStatus: {last[-1][len('Status:'):].strip()}\n" + "".join(rest)


def rewrite_moved(root, moved):
    """Rewrite old working paths inside every moved text file (a nested .git left alone), and bring
    old ship ledger headers to the current format. Returns how many files changed."""
    ship = os.path.join(root, PATHS.FOLDERS["ship"])
    changed = 0
    for path in moved:
        if ".git" in Path(path).parts:
            continue
        text = read_text(path)
        if text is None:
            continue
        new = rewrite_paths(text, root)
        name = os.path.basename(path)
        if os.path.dirname(path) == ship and re.fullmatch(r"\d+\.md", name):
            new = convert_ship_header(name[:-len(".md")], new)
        if new != text:
            write_text(path, new)
            changed += 1
    return changed


def rewrite_litter(text):
    """`text` with the folder group of the agent-litter hook's `files:` pattern replaced by the
    working root and the worktree root. A group that holds anything else is the repo's own."""
    hook = re.search(r"^ *- id: agent-litter\b.*?(?=^ *- id: |\Z)", text, re.S | re.M)
    root_name, worktrees = PATHS.WORKING_ROOT.lstrip("."), PATHS.WORKTREE_ROOT.lstrip(".")

    def swap(m):
        alts = set(m.group(1).split("|"))
        ours = alts & OLD_NAMES and alts <= OLD_NAMES | {worktrees}
        return rf"\.({root_name}|{worktrees})/" if ours else m.group(0)

    if not hook:
        return text
    return text[:hook.start()] + re.sub(r"\\\.\(([a-z|-]+)\)/", swap, hook.group(0)) + text[hook.end():]


def is_old_header(line):
    """Whether a .gitignore line is one of Onboard's block headers, whatever its decoration."""
    if not line.lstrip().startswith("#"):
        return False
    core = re.sub(r"\([^)]*\)", "", line.strip().strip("#\u2500\u2501\u2014\u2013=- \t"))
    return core.strip() in OLD_BLOCKS


def drop_old_blocks(text, span):
    """`text` without the unmarked epf3 blocks Onboard wrote: each from a known header to the next
    blank or comment line. A line outside every such run stays, whatever it says, because it may be
    the user's; `span` is Install's marked region, which is kept as it is."""
    lines = text.splitlines(keepends=True)
    kept, i = [], 0
    while i < len(lines):
        if span and i == span[0]:
            kept += lines[span[0]:span[1]]
            i = span[1]
        elif is_old_header(lines[i]):
            i += 1
            while i < len(lines) and lines[i].strip() and not lines[i].lstrip().startswith("#"):
                i += 1
            while i < len(lines) and not lines[i].strip() and (not kept or not kept[-1].strip()):
                i += 1  # the blank line that set the block apart is gone with it
        else:
            kept.append(lines[i])
            i += 1
    while kept != lines and kept and not kept[-1].strip():
        kept.pop()
    return "".join(kept)


def plan_edits(root, setup):
    """{file: new text} for each of the repo's tracked epf3-written files that needs a change, and
    the problems found. Reads only."""
    edits, problems = {}, []
    for name in TRACKED:
        text = read_text(os.path.join(root, name)) if os.path.exists(os.path.join(root, name)) else None
        if text is None:
            continue
        if name == "CLAUDE.md":  # the agent workflow block only: the rest of the file is the repo's own
            block = re.search(r"^## Agent workflow\b.*?(?=^## |\Z)", text, re.S | re.M)
            new = text if not block else text[:block.start()] + rewrite_paths(block.group(0), root) + text[block.end():]
        elif name == ".pre-commit-config.yaml":
            new = rewrite_litter(text)
        else:
            try:
                new = drop_old_blocks(text, setup.find_region(text.splitlines(keepends=True)))
            except ValueError as exc:  # an unterminated region: its extent is unknown
                problems.append(f".gitignore left as it is: {exc}")
                continue
        if new != text:
            edits[name] = new
    return edits, problems


def find_integration(root):
    """The branch the repo ships to: main in a main-only repo, else development when it exists,
    else the default branch that exists."""
    guard = load_hook("ship", "hooks", "guard-git.py")
    exists = lambda name: any(git(root, "rev-parse", "--verify", "--quiet", ref)[0] == 0
                              for ref in (f"refs/heads/{name}", f"refs/remotes/origin/{name}"))
    if guard.main_only(root):
        return "main"
    return next((n for n in ["development", *sorted(guard.default_branch(root))] if exists(n)), "main")


def find_blockers(root, proc_root="/proc"):
    """What is in flight in the repo: other live sessions, running one-shot and epic runs (in the
    old folders and the new, since a stopped migration leaves both), and unfinished dispatches. The
    session running the migration is not one."""
    journal = load_hook("recover", "hooks", "journal.py")
    me = journal.claude_process()
    blockers = []
    try:
        for s in journal.list_live_sessions(root, me, proc_root):
            blockers.append(f"live session {s.pid} works in {s.cwd}")
    except OSError as exc:
        blockers.append(f"the process table cannot be read, so live sessions are unknown ({exc})")
    old_runs = {name: find_old_folder(name) for name in ("oneshot", "implement")}
    for folders in (PATHS.FOLDERS, old_runs):
        for kind, name, path in journal.list_running_runs(root, folders):
            blockers.append(f"{kind} run {name} reads Status: running ({os.path.relpath(path, root)})")
    for folder in (PATHS.FOLDERS["dispatch"], find_old_folder("dispatch")):
        directory = os.path.join(root, folder)
        for name in sorted(os.listdir(directory)) if os.path.isdir(directory) else []:
            if not name.endswith(".jsonl"):
                continue
            s = journal.summary(os.path.join(directory, name), me)
            open_ = [journal.describe(a) for a in s["unfinished"] if a["status"] != "running"]
            open_ += [f"workflow run {r['run']}" for r in s["workflows"]]
            if open_:
                blockers.append(f"unfinished dispatch in session {s['session']}: " + "; ".join(open_))
    return blockers


def run_gh(root, *args):
    """(exit code, stdout, stderr) of gh run in the repo; 127 when gh is missing."""
    try:
        r = subprocess.run(["gh", *args], cwd=root, capture_output=True, text=True, timeout=120)
    except (OSError, subprocess.SubprocessError) as exc:
        return 127, "", str(exc)
    return r.returncode, r.stdout.strip(), r.stderr.strip()


def rewrite_body(body, root):
    """An open ticket's body with old paths rewritten on its `Spec:` and `Supersedes:` lines and in
    its `## Covers` section: the places implement reads a spec path from."""
    out, in_covers = [], False
    for line in body.splitlines(keepends=True):
        if line.startswith("## "):
            in_covers = line.strip().lower() == "## covers"
        out.append(rewrite_paths(line, root) if in_covers or SPEC_LINE.match(line) else line)
    return "".join(out)


def find_tickets(root):
    """[(number, title, new body)] of the open tickets whose spec path names an old folder, or
    (None, why) when the tracker cannot be read."""
    code, out, err = run_gh(root, "issue", "list", "--state", "open", "--limit", "1000",
                            "--json", "number,title,body")
    if code != 0:
        return None, f"gh issue list failed: {err or 'no output'}"
    found = []
    for issue in json.loads(out or "[]"):
        body = issue.get("body") or ""
        new = rewrite_body(body, root)
        if new != body:
            found.append((issue["number"], issue["title"], new))
    return found, ""


def edit_tickets(root, tickets):
    """Rewrite each ticket's body; the failures, as lines."""
    failed = []
    for number, _, body in tickets:
        with tempfile.NamedTemporaryFile("w", suffix=".md", encoding="utf-8", delete=False) as f:
            f.write(body)
        code, _, err = run_gh(root, "issue", "edit", str(number), "--body-file", f.name)
        os.unlink(f.name)
        if code != 0:
            failed.append(f"#{number}: {err}")
    return failed


def clean_agent_branches(root, integration, proc_root="/proc"):
    """Remove the merged `worktree-agent-*` branches and their clean worktrees, with `git worktree
    remove` and `git branch -d` and never force. Returns report lines; an unmerged branch, or a
    worktree that is dirty, locked or in use, stays and is listed."""
    sweep = load_hook("setup-skills", "hooks", "sweep.py")
    git(root, "worktree", "prune")  # a registration whose folder is gone would keep its branch checked out
    try:
        live = sweep.find_live_dirs(proc_root)
    except OSError:
        live = None
    held = {wt.branch.removeprefix("refs/heads/"): wt for wt in
            PATHS.parse_worktrees(git(root, "worktree", "list", "--porcelain")[1])}
    lines = []
    for branch in git(root, "for-each-ref", "--format=%(refname:short)", "refs/heads/worktree-agent-*")[1].split():
        if git(root, "merge-base", "--is-ancestor", branch, integration)[0] != 0:
            lines.append(f"agent branch left: {branch} (not merged into {integration})")
            continue
        wt, why = held.get(branch), None
        if wt and wt.locked:
            why = "its worktree is locked"
        elif wt and live is None:
            why = "live sessions could not be read"
        elif wt and sweep.is_live_cwd(wt.path, live):
            why = "a live session works in its worktree"
        elif wt and not sweep.is_clean(wt.path, time.time() + 60):
            why = "its worktree has uncommitted changes"
        elif wt:
            code, _, err = git(root, "worktree", "remove", wt.path)
            why = None if code == 0 else f"git worktree remove refused: {err}"
        if why is None:
            code, _, err = git(root, "branch", "-d", branch)
            why = None if code == 0 else f"git branch -d refused: {err}"
        lines.append(f"agent branch removed: {branch}" if why is None else f"agent branch left: {branch} ({why})")
    return lines


def file_ticket(root, branch):
    """(number, "") of the one ticket the migration's commits go under, or (None, why)."""
    body = (
        "<!-- epf3:ticket origin=discovered -->\n"
        f"> *AI agent: sync-skills migration | standalone | {branch}*\n\n"
        "## What to build\n\n"
        "Move this repo's epf3 working folders under the working root `.epf3/`, and rewrite the "
        "tracked files that named them (`.gitignore`, `CLAUDE.md`, `.pre-commit-config.yaml`). "
        "`/sync-skills` did the move and made the commits.\n\n"
        "## Acceptance criteria\n\n"
        "- [ ] Given the commits that refer to this ticket are on the integration branch, then the "
        "tracked files they change name working paths only under `.epf3/`.\n\n"
        "## Demo\n\n`git log --grep 'Refs: #<this ticket>'` lists the commits.\n")
    with tempfile.NamedTemporaryFile("w", suffix=".md", encoding="utf-8", delete=False) as f:
        f.write(body)
    code, out, err = run_gh(root, "issue", "create", "--title",
                            "Move epf3 working folders under .epf3/", "--body-file", f.name)
    os.unlink(f.name)
    number = out.splitlines()[-1].rsplit("/", 1)[-1] if out else ""
    return (number, "") if code == 0 and number.isdigit() else (None, err or f"unexpected output {out!r}")


def commit_tracked(root, changed, number):
    """One commit per file among `changed`, at most three, each by path and each carrying the ticket;
    the last one closes it. Returns report lines."""
    # The config first: prek refuses every commit made while its config has an unstaged change.
    steps = [(".pre-commit-config.yaml", "chore: refuse files staged under the working root",
              "The agent-litter entry listed the old top-level working folders."),
             ("CLAUDE.md", "chore: name the working root in the agent workflow block",
              "The block named the old top-level working folders."),
             (".gitignore", "chore: ignore the working root through Install's .gitignore region",
              "Install's marked region replaces the unmarked epf3 blocks; `.epf3/` hides every working folder.")]
    steps = [s for s in steps if s[0] in changed]
    lines = []
    for i, (name, subject, why) in enumerate(steps):
        trailer = f"Refs: #{number}" + (f"\nCloses: #{number}" if i == len(steps) - 1 else "")
        code, _, err = git(root, "add", "--", name)
        if code == 0:
            code, _, err = git(root, "commit", "-q", "-m", f"{subject}\n\n{why}\n\n{trailer}", "--", name)
        if code != 0:
            lines.append(f"commit failed for {name}, left uncommitted: {err}")
            break
        lines.append(f"commit {git(root, 'rev-parse', '--short', 'HEAD')[1]} {subject}")
    return lines


def migrate(root, check, confirm, proc_root="/proc"):
    setup = load_hook("setup-skills", "setup.py")
    folders = find_old_folders(root)
    edits, problems = plan_edits(root, setup)
    common = Path(git(root, "rev-parse", "--path-format=absolute", "--git-common-dir")[1])
    body = (common / "info" / "exclude").read_text(encoding="utf-8") if (common / "info" / "exclude").exists() else ""
    exclude = setup.EXCLUDE_START in body and setup.EXCLUDE_END in body
    if not (folders or edits or exclude):
        print("Already migrated: nothing to move or change.")
        return 0
    print(f"Migration of {root}: old folders {' '.join(folders) or 'none'}"
          + (", an old exclude block" if exclude else "")
          + (f", tracked files to rewrite: {' '.join(sorted(edits))}" if edits else ""))
    blockers = find_blockers(root, proc_root)
    branch, integration = git(root, "branch", "--show-current")[1], find_integration(root)
    dirty = [n for n in edits if n != ".gitignore" and git(root, "status", "--porcelain", "--", n)[1]]
    refusals = blockers + ([f"{root} is on {branch or 'a detached HEAD'}, not {integration}, where the "
                            "migration commits"] if branch != integration else []) \
        + [f"{n} has uncommitted changes, and the migration rewrites and commits it" for n in dirty]
    tickets, why = find_tickets(root)
    if tickets is None:
        refusals.append(why)
    for line in problems:
        print("PROBLEM " + line)
    if check:
        print("Would refuse: " + "; ".join(refusals) if refusals else "Would migrate.")
        print("Tickets to edit: " + (", ".join(f"#{n}" for n, _, _ in tickets or []) or "none"))
        return 0
    if refusals:
        for line in refusals:
            print("BLOCKED " + line)
        print("Nothing was moved. " + (
            "A one-shot or epic run ledger or a dispatch that a crash left behind is cleared with "
            "/recover drop; a live session has to end first. The migration has no override."
            if blockers else "Put that right and run the migration again."))
        return 1
    if tickets and not confirm:
        print("These open tickets name a spec at an old path; implement could not resolve it after the move:")
        for number, title, _ in tickets:
            print(f"  #{number} {title}")
        print("ASK the user once whether to rewrite those paths. On yes, run this again with --confirm. "
              "On no, nothing has changed: run the migration again once the tickets may be edited.")
        return 4
    failed = edit_tickets(root, tickets)
    if failed:
        print("BLOCKED could not edit " + "; ".join(failed) + ". Nothing was moved; run it again.")
        return 1
    if tickets:
        print("tickets edited: " + " ".join(f"#{n}" for n, _, _ in tickets))
    return finish(root, setup, common, folders, edits, integration, branch, proc_root)


def finish(root, setup, common, folders, edits, integration, branch, proc_root):
    """The moves and rewrites, once the refusals and the user's yes are behind it."""
    clashes = False
    for old in folders:
        new = os.path.join(root, OLD_TO_NEW[old])
        entries = list_entries(os.path.join(root, old))
        taken = find_clashes(new, entries)
        if taken:
            clashes = True
            print(f"CLASH {old}: " + ", ".join(taken) + f" exist in {OLD_TO_NEW[old]} too; "
                  f"{old} was not moved, nothing was overwritten")
            continue
        moved = move_entries(os.path.join(root, old), new, entries)
        rewrite_moved(root, moved)
        print(f"moved {old} -> {OLD_TO_NEW[old]} ({len(moved)} files)")
    setup.strip_exclude(common)
    for name in ("CLAUDE.md", ".pre-commit-config.yaml", ".gitignore"):
        if name in edits:
            write_text(os.path.join(root, name), edits[name])
    report = {"problems": []}
    setup.apply_region(Path(root), False, report)
    for line in report["problems"]:
        print("PROBLEM " + line)
    for line in clean_agent_branches(root, integration, proc_root):
        print(line)
    changed = [n for n in TRACKED if git(root, "status", "--porcelain", "--", n)[1]]
    if not changed:
        print("No tracked file changed: no ticket filed, no commit made.")
    else:
        number, why = file_ticket(root, branch)
        if number is None:
            print(f"PROBLEM could not file the ticket ({why}); tracked changes left uncommitted: " + " ".join(changed))
            return 1
        print(f"ticket filed: #{number}")
        for line in commit_tracked(root, changed, number):
            print(line)
    if clashes:
        print("The folders listed as CLASH stay where they are, and the session brief keeps its GAPS line "
              "until you resolve each clash and run this again.")
    return 0


def main(argv):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("repo", nargs="?", default=os.getcwd())
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--confirm", action="store_true")
    args = parser.parse_args(argv)
    if git(args.repo, "rev-parse", "--git-dir")[0] != 0:
        print(f"{args.repo} is not a git repository.", file=sys.stderr)
        return 1
    return migrate(PATHS.find_main_checkout(os.path.realpath(args.repo)), args.check, args.confirm)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
