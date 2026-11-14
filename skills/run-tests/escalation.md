# Run-tests, escalation rounds

Read from `SKILL.md` (steps 8 and 9) when a round is round 3 or later, or the round after a failed
hash check, and not before. Rounds 1 and 2 with every hash intact never read it.

- **After a failed hash check** (step 8), the domain's next round goes to `opus` on the
  `run-tests escalation` row (`triager-prompt.md`) with the violation named in the payload.
- **Round 3 and later, and the round after a failed hash check (step 8),** dispatch every worker of
  that round (implementer or test-author) fresh on `opus` with `Model row: run-tests escalation` and
  the ledger's round history in the payload. The row has no once-per-stage limit: the breaker (step
  9) is the limit.
