# epf3-tools

Tools and improvements for [Claude Code](https://claude.com/claude-code). Each tool lives in its own
folder with its own README, installer and uninstaller, so you can use one tool without the others.

## Tools

| Tool | What it does |
|---|---|
| [wsl-notify](wsl-notify/) | Native Windows toasts for Claude Code running in WSL. Clicking a toast opens that exact session in the VS Code Claude sidebar. |

## Usage

```bash
git clone git@github.com:EpichilFire3/epf3-tools.git
cd epf3-tools/<tool>
```

Then follow that tool's README.

## Adding a tool

- Give it its own top-level folder with a `README.md`.
- Keep it self-contained: no imports across tool folders.
- If it changes `~/.claude/settings.json` or anything else outside the repo, ship an `install.py` and
  an `uninstall.py` that undoes it, and support `--dry-run`.
- Add a row to the table above.

## License

MIT, see [LICENSE](LICENSE).
