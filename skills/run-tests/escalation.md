# Run-tests, escalation rounds

Read from `SKILL.md` (steps 8 and 9) when a domain has a failure that persisted, or the round after a
failed hash check, and not before. A round whose failures are all new, with every hash intact, never reads it.

- **A blocked worker on a limit is not escalated.** Before escalating a domain whose last worker
  returned `blocked`, read the block. A block on a file or action the worker's invariants forbid
  (implementer invariant 6, the test-author's write rules), or on a decision the ticket and spec do
  not make, is not escalated: the failure goes to step 9's breaker at once, parked with a ruling that
  names the file or the decision for the user. Any other block escalates as the bullets below say.
- **A `blocked` with a `Test change` field** (a fix-round implementer whose fix needs a change inside
  an existing test file) is not escalated either: when the ticket covers every item the field
  names, each file of the field is a `TEST` finding for the next round, its authority the spec
  item, and a file with no item, or an item the ticket does not cover, parks as `SPEC` at the
  breaker (a divergence for the user), as `../implement/escalation.md` routes the same field.
- **After a failed hash check** (step 8), the next round dispatches every worker of that round
  (implementer or test-author) fresh on `opus` with `Model row: run-tests escalation`, the ledger's
  round history and the violation named in the payload.
- **A failure that persisted** (a test dispatched in an earlier round that still fails) escalates its
  domain: dispatch every worker of that domain's round (implementer or test-author) fresh on `opus`
  with `Model row: run-tests escalation` and the ledger's round history in the payload. Read the
  ledger's rounds to tell: a test id that appears in an earlier round's findings is persisted.
- **Every escalated dispatch**, of either kind above, carries the line `Shared assumption: <what the
  failed fixes all took for granted, in one line>. Test this first.`, written from the ledger's round
  history as something that can be checked.
- **A failure first seen in round 3 or 4** is not escalated by its round number. It takes the round
  1 and 2 rows: a `TEST` repair is a fresh test-author on `sonnet` with `Model row: repair
  step-down`, a `CODE` fix goes to the implementer on its pinned model, no model named. A domain
  that mixes persisted and first-seen failures escalates, because one worker owns the domain's round.
