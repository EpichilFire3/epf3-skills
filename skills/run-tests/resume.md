# Run-tests, resume

Read from `SKILL.md` (Ledger) when a ledger for this ticket is already on disk, and not before. A
fresh run has no ledger and never reads it.

**Resume.** A ledger on disk means a previous run. Read it, `git log` the branch, continue from the
last complete round (an old layout is read as `../implement/ledger.md` says). A round whose last
line is a dispatch with no status is mid-round: check `git log` for the worker's commit and either
read its ledger or re-dispatch.
