## Agent workflow

This repo uses the epf3 skills, and is where they live. Install them into this checkout with
`python3 skills/setup-skills/setup.py` from its root. The session brief lists the lanes; start
work through them.

- Codebase map: docs/ARCHITECTURE.md (committed) and .epf3/recon/index.md (derived). Ask Explore where
  things live; it reads the map first.
- Recurring bug classes and what prevents them: docs/MISTAKES.md. Read the entries whose Where matches the files you are changing.
- Integration branch: main. This is a main-only repo: ticket branches stay local and merge into main with --no-ff; there is no development branch.
- When compacting, keep the run's slug, its ledger paths and the pending question; the ledgers hold the rest.
