# epf3 tools

Tools and improvements for [Claude Code](https://claude.com/claude-code). They live in the `tools` folder of the
epf3-skills repository, each in its own folder with its own README, installer and uninstaller, so you
can use one tool without the others.

## Tools

| Tool | What it does |
|---|---|
| [wsl-notify](wsl-notify/) | Native Windows toasts for Claude Code running in WSL. Clicking a toast opens that exact session in VS Code: where it is already open, else in the Claude sidebar or an editor tab as `claudeCode.preferredLocation` says. |
| [input-cap](input-cap/) | Caps the height of the Claude Code VS Code chat input so long drafts scroll instead of covering the chat. Survives extension updates. |
| [weekly-warning](weekly-warning/) | Shows Claude Code's weekly usage-limit warning only from 95% instead of 70%. Survives Claude Code updates. |
| [group-right](group-right/) | Keeps the Claude Code editor group as the rightmost editor group in VS Code. A small helper extension; no hooks. |
| [slash-enter](slash-enter/) | In the Claude Code chat box, the first Enter on a half-typed slash command completes its name instead of sending it. Re-patches after Claude Code updates. |
| [status-board](status-board/) | A panel in VS Code's right sidebar listing what is blocked on you across every Claude Code session, with answer, open and dismiss. A recording hook and a helper extension. |
| [browser](browser/) | Connects Claude Code to the browser you already have open on Windows, from WSL or native Windows. Chrome, Edge (same path as Brave, only Brave has been run) and Brave; not Firefox. |

## Usage

```bash
git clone https://github.com/EpichilFire3/epf3-skills.git
cd epf3-skills/tools/<tool>
```

Then follow that tool's README. With the skills installed, `/setup-tools` lists the tools and
`/setup-tools <tool>` installs or reinstalls one from the main checkout, wherever you typed it, and
records a tool stamp beside the tool's config. A tool is installed when `~/.local/share/claude-<tool>/config.json`
exists; its own `uninstall.py` removes that folder, stamp included.

## Adding a tool

- Give it its own folder under the `tools` folder with a `README.md`.
- Keep it self-contained: no imports across tool folders.
- If it changes `~/.claude/settings.json` or anything else outside the repo, ship an `install.py` and
  an `uninstall.py` that undoes it, and support `--dry-run`.
- Keep its data folder at `~/.local/share/claude-<tool>/` with a `config.json` in it, the file that marks it installed.
- Add a row to the table above; `/setup-tools` reads the one-line description from it.

## License

MIT, see [LICENSE](LICENSE).
