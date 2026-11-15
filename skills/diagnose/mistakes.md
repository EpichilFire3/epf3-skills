# The mistakes record

`docs/MISTAKES.md`, committed in the target repo (`../ship/hooks.md`, Document paths). It
records **classes** of mistake, not bugs. The fix commit is the record of each bug
(`git log --grep '^Root cause:'`); this file is the record of what keeps happening, where, and
what now stops it.

It is read on demand and never loaded into every session:
- by the `debugger`, at Spread;
- by `ship-reviewer`, on the Fix axis;
- by anyone about to work in a path listed under an entry's `Where`.

A one-line pointer in `CLAUDE.md` makes it findable. Prose in context files does not measurably
make agents more correct, so this file's job is counting and routing. A lesson that matters ends up
as a mechanism.

## The file

`diagnose` creates it the first time a class passes the durable bar, starting from this header:

```markdown
# Mistakes

Recurring classes of bug in this repo, one entry per class. Each bug's own root cause is in its
fix commit (`git log --grep '^Root cause:'`). Maintained by `diagnose`. Correct an entry's
`Instead` line by hand when it is wrong; leave `Seen` alone.

Status: `candidate` (seen once), `recurring` (seen twice or more, mechanism pending), `encoded`
(a type, lint rule, helper, check or test now fails on it).
```

When `CLAUDE.md` exists, the same commit adds one line to it:

```
Recurring bug classes and what prevents them: docs/MISTAKES.md. Read the entries whose Where matches the files you are changing.
```

When `CLAUDE.md` does not exist, nothing creates it. That file belongs to `setup-skills`.

## An entry

```markdown
## <class-slug>: <one-line name>

Pattern:  <the root cause generalised to one sentence: what reaches what without what, or which invariant breaks>
Where:    <paths or modules>
Origin:   <implementation | spec gap | ticket gap | guideline | environment | inherited>
Instead:  <what to do, one or two lines>
Seen:     #<bug> <YYYY-MM-DD>
Status:   candidate
```

New classes go at the end. The slug is kebab-case and never changes, because commits and reviews
cite it. `Seen` lists bug tickets rather than SHAs: a commit cannot contain its own SHA, and each
ticket's timeline links its fix commit through `Closes:`.

## On every fix commit

`diagnose` step 9 decides, from the diagnosis's `Seen before` line.

1. **The cause matches a class** (the same Pattern, allowing for different names): append
   `; #<n> <date>` to its `Seen`, and add any new path to `Where`. Normally that is one line.
2. **A new class** gets an entry only when it passes the durable bar. The test: without the entry,
   would someone reading the fixed code, its test and its commit message still be likely to repeat
   the mistake or redo the investigation? A typo, a one-off slip the regression test fully
   explains, or a bug with no pattern beyond its one site gets no entry. Effort and diff size are
   not reasons.
3. **Neither:** nothing. Most fixes land here, and the commit message is the record.

## The second sighting

When `Seen` reaches two entries, the class is `recurring`. The fix that records the second
sighting also carries a mechanism, at the strongest rung that works:

1. A type or data shape that makes the bad state impossible to represent.
2. A lint rule or banned API that fails the build, in `.pre-commit-config.yaml` or the stack's lint
   config.
3. A canonical helper that does it right, with the variants moved onto it.
4. A runtime check at the boundary that owns the invariant.
5. A test that pins the invariant for every variant.
6. Only when it genuinely needs judgement: a line in a path-scoped `.claude/rules/<area>.md`, with
   `paths:` frontmatter matching `Where`, so it loads whenever those files are read.

Stronger rungs win because agents copy the code around them. A check that fails the build gets
copied along with the code; a note does not. Set `Status: encoded: <the mechanism and its path>`
and shrink `Instead` to a pointer to it.

When no rung fits inside this fix (for example, a lint rule the repo has no baseline for yet), set
`Status: recurring` and propose a ticket for the mechanism and file it on the user's yes.

`ship-reviewer` checks the second-sighting rule on the Fix axis.

## A sighting after `encoded`

The mechanism did not hold. `Status` goes back to `recurring`, the entry says what got past the
mechanism, and the fix strengthens it or moves it up a rung.

Entries are never deleted. An `encoded` entry costs nothing while unread, and it is the history
that shows when a mechanism fails.

## Guideline and spec origins

- **A target-repo instruction caused it** (`CLAUDE.md` or a rules file):
  the instruction changes in the same commit as the fix, and the entry's `Origin` says `guideline`
  and names the file.
- **An `implement` profile rule caused it:** the profile lives in the skills repo, so this commit
  cannot change it. The report's `Profile` line names the rule and the change, and the entry says
  so.
- **A spec gap:** the spec is frozen. The entry records the gap, and the divergence goes to a
  person.
