# Implementer escalation

Read from `SKILL.md` (Dispatch, the `blocked` status) and from `ship` when a fix-wave implementer
returns `blocked`, at the point of escalating and not before.

The row, quoted from the model table:

| Row | Role | Named model | Licensed when |
|---|---|---|---|
| implementer escalation | implementer | Opus | the same ticket, in the same stage, got a `blocked` report or a failed fix wave |

Read each `blocked` report for what would unblock the ticket. This holds for `implement` and for
a fix-wave implementer in `ship` that returns `blocked`.

- **A `Test change` field** (the implementer's fix needs a change inside an existing test file; the
  code part is already committed on the branch): neither a decision nor a failure to escalate, and
  no implementer is dispatched for it, Opus included. Read the field against the ticket's `Covers`
  line: the items it names are `Behaviour <n>` and `Failure <n>`.
  - **Every test file has a spec item and the ticket covers every item named**: dispatch a
    `test-author` repair for those files, the dispatch `../run-tests/triager-prompt.md` (TEST and
    HARNESS fix) gives for a test fault, with the field appended to the ticket's implement-tests
    ledger under `## Round <k>` as the finding (`change` is the field's entry, `authority` the
    spec item quoted from the spec). The implement-tests ledger's header and ticket text are
    written first when that stage has not run (`../implement-tests/SKILL.md`, Ledger). The
    dispatch names no model, so the agent's pin applies. The author never edits code. On its
    `done`, the orchestrator commits the files as `triager-prompt.md` says (a `test(` subject), and
    in `implement` that stage counts as finished and the chain continues from the stage after it.
    That stage, `implement-tests`, runs with `--again`, because the repair commit already carries a
    `test(` subject and its input gate would otherwise say the suite exists, and it resumes the
    implement-tests ledger written first here (its Ledger, Resume rule). In `ship`, a fix-wave
    implementer's `Test change` is routed by `ship` step 7's `TEST` route (a `test-author` dispatch
    with the field as the finding), never an implementer, and no chain continues. A repair that does not
    resolve the change ends where `run-tests` ends after its last repair round (its step 9, the
    breaker): each open failure parked with a ruling, the ticket `in-progress` with a `blocked`
    comment naming them.
  - **Any test file has no spec item, or the field names an item the ticket does not cover**: the
    report is a `divergence` (`manage-tickets` divergence, quoting the field and the `Covers`
    line), and it travels to the user as a referral. Nothing is escalated. The user's answer that a
    test file has to change is carried out by a `test-author` repair as above, never an
    implementer; any other answer is the ruling for that stop.
- **A decision** (a design choice the ticket and the spec do not make): the design is unsettled.
  The ticket stops, the user is told, and the design is settled upstream by an addendum or a
  superseding spec. Nothing is escalated.
- **Anything else** (a missing fact now supplied, a tool, an access, a failure the worker could
  not get past): dispatch once on the row.

The escalation is a fresh dispatch, never a resume, because a resumed agent cannot change model.
It names `model: opus`, no effort, and adds three lines to the stage's payload:

```
Model row: implementer escalation
Failed report: <the blocked report, or the failed wave's re-review report, verbatim, with its ledger path>
Shared assumption: <what the failed attempts all took for granted, in one line>. Test this first.
```

The orchestrator writes the assumption from the reports, and writes it as something that can be
checked: a fact about the code, the data or the environment that every attempt relied on.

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
