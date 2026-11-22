# Run-tests, escalation rounds

Read from `SKILL.md` (steps 8 and 9) when a domain has a failure that persisted, or the round after a
failed hash check, and not before. A round whose failures are all new, with every hash intact, never reads it.

- **After a failed hash check** (step 8), the next round dispatches every worker of that round
  (implementer or test-author) fresh on `opus` with `Model row: run-tests escalation`, the ledger's
  round history and the violation named in the payload.
- **A failure that persisted** (a test dispatched in an earlier round that still fails) escalates its
  domain: dispatch every worker of that domain's round (implementer or test-author) fresh on `opus`
  with `Model row: run-tests escalation` and the ledger's round history in the payload. Read the
  ledger's rounds to tell: a test id that appears in an earlier round's findings is persisted.
- **A failure first seen in round 3 or 4** is not escalated by its round number. It takes the round
  1 and 2 rows: a `TEST` repair is a fresh test-author on `sonnet` with `Model row: repair
  step-down`, a `CODE` fix goes to the implementer on its pinned model, no model named. A domain
  that mixes persisted and first-seen failures escalates, because one worker owns the domain's round.
