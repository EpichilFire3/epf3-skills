---
name: setup-tools
description: "List the epf3 tools, or install or reinstall one. Runs tools.py beside this file, which runs the tool's installer from the tools folder of the main checkout, wherever the session is, and writes the tool stamp on success. Never removes a tool: its own uninstaller does that. Use when the user types /setup-tools."
disable-model-invocation: true
---

# Setup tools

The epf3 tools live in the `tools` folder of `epf3-skills`. `/setup-tools` installs one on this
machine. A tool's hooks run its scripts in place from the main checkout, so the installer runs
from there too, never from a linked worktree.

| Command | Does |
| --- | --- |
| `/setup-tools` | List each tool with one line on what it does, and the usage; change nothing |
| `/setup-tools <tool> [args...]` | Install the tool, or reinstall it when it is installed, then write its tool stamp if it is installed; `args` go to its installer (`browser --browser edge`) |

## Run

```bash
python3 <this skill's directory>/tools.py [<tool> [args...]]
```

On Windows without `python3`, use `python`. Show the output as it is. The installer's own output
is part of it.

When an installer stops on a missing package, install it without asking and run the installer
again. Ask first only when the install is risky: it is unclear what it is, it needs `sudo`, or it
replaces or removes something already there.

## What it does

- **Finds the main checkout** from this file's real path: the primary working tree of the repo it
  belongs to, never a linked worktree. A copy-mode skill install carries no tools folder; with
  no main checkout it says so and changes nothing.
- **Refuses off the default branch.** A main checkout on a work branch installs nothing, first
  install or reinstall, writes no tool stamp, and says so: a stamp from a work branch would not
  describe the default branch. The default branch is `origin/HEAD`, else `main`, else `master`.
- **Unknown name:** lists the tools that exist and changes nothing.
- **Runs `tools/<tool>/install.py`** from the main checkout, with any further arguments; `sync`
  passes none. A run that succeeds and leaves the tool installed writes the tool stamp (a `--dry-run`,
  or an option that installs nothing such as `browser --decline`, writes none),
  the git tree hash of `tools/<tool>` at HEAD, as `tool-stamp` in `~/.local/share/claude-<tool>/`,
  beside the config file. An installed tool is one that has that config file.
- **Failure:** the installer's output is shown, no tool stamp is written, and a failed first
  install leaves the tool not installed (the config file it may have written is removed). A failed
  reinstall leaves the old stamp.

It does not remove tools. Run the tool's own `uninstall.py` from its folder; it deletes the data
folder, tool stamp included. `/sync-skills` runs the same `tools.py` as `tools.py sync [check]`, which reinstalls each installed tool whose stamp differs from the tree hash.

Plain ASCII. No emoji, no em dashes, no curly quotes.
