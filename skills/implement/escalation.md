# Implementer escalation

Read from `SKILL.md` (Dispatch, the `blocked` status) and from `ship` when a fix-wave implementer
returns `blocked`, at the point of escalating and not before.

The row, quoted from the model table:

| Row | Role | Named model | Licensed when |
|---|---|---|---|
| implementer escalation | implementer | Opus | the same ticket, in the same stage, got a `blocked` report or a failed fix wave |

Read each `blocked` report for what would unblock the ticket. This holds for `implement` and for
a fix-wave implementer in `ship` that returns `blocked`.

- **A decision** (a design choice the ticket and the spec do not make): the design is unsettled.
  The ticket stops, the user is told, and the design is settled upstream by an addendum or a
  superseding spec. Nothing is escalated.
- **Anything else** (a missing fact now supplied, a tool, an access, a failure the worker could
  not get past): dispatch once on the row.

The escalation is a fresh dispatch, never a resume, because a resumed agent cannot change model.
It names `model: opus`, no effort, and adds two lines to the stage's payload:

```
Model row: implementer escalation
Failed report: <the blocked report, or the failed wave's re-review report, verbatim, with its ledger path>
```

In `implement` the rest of the payload is the one in `implementer-prompt.md`. In `ship` it is the fix-round `Findings`
payload; the escalation hashes the test files before and checks them after, as the first fix
dispatch does. A failed fix wave is a `CODE` finding the scoped re-review reports `not addressed`
or `disputed`.

At most once per ticket per stage (implement, ship). Before escalating, read the stage's ledger
for `Escalation: implementer escalation, <stage>, <date>`; when it is there, do not escalate.
Otherwise write that line (`.epf3/implement/<n>.md` for implement, `.epf3/ship/<n>.md` for ship) and
dispatch. When the Opus attempt also fails in `implement`, the ticket stays `blocked` with both
reports on it, no third attempt is dispatched, and the user is told in the stage's report. In
`ship` the escalation is the second review fix wave, and when it fails the outcome is `ship`'s
breaker (`../ship/SKILL.md` step 9), not a `blocked` ticket: no third attempt is dispatched there either.
