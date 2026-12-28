# Words for what is wrong

Use these to turn a vague request into a change.

## How it looks and behaves

- **Visual hierarchy.** The order the eye takes things in. Size, weight, colour and position say
  what matters first; when all are equal, nothing leads.
- **Whitespace.** The empty room around and between things. It does the grouping: things close
  together read as one, things apart as separate.
- **8-point grid.** Sizes and gaps are multiples of 8 (4 for fine detail), so edges line up and the
  spacing stops drifting. The repo's own spacing scale wins.
- **Type scale.** A short, fixed set of text sizes, each a set ratio above the last, in place of a
  new size per element.
- **One accent colour.** A single strong colour kept for the thing to act on or notice. Two or
  three competing ones point nowhere.
- **Contrast ratio.** How far text stands out from its background, as a number. Aim for 4.5 to 1 for
  body text and 3 to 1 for large text.
- **Optical alignment.** Placing things so they look aligned, which for round or pointed shapes such
  as a play icon means nudging past the exact measurement.
- **Empty state.** What a screen shows when there is nothing yet: a sentence on why, and what to do
  if anything can be done.
- **Skeleton screen.** Grey shapes in the layout of the content while it loads, so the page does not
  jump when it arrives.
- **Micro-interaction.** A small response to one action: a button pressing in, a tick after saving.
- **Affordance.** What a thing's look tells you it can do. A button that looks like a label has
  none.
- **Restraint.** Leaving out the decoration that does not help, even when it would be easy to add.

## How the code is built

- **Idempotent.** Doing it twice has the same effect as doing it once, so a retry is safe.
- **Invariant.** Something that must always hold, whatever happens in between.
- **Tracer bullet.** The thinnest version that goes through every layer for real, built first to
  find out whether the pieces connect.
- **Deep module.** A lot of behaviour behind a small interface. Its opposite passes calls along and
  hides nothing.
- **Seam.** A place where behaviour can be swapped or observed without editing the code around it.
- **Guard clause.** An early return that deals with a special case at the top, so the main path is
  not nested inside conditions.
- **Blast radius.** Everything that breaks or changes if this one thing does.
- **Feature flag.** A switch that turns a behaviour on or off without a new release. It needs a
  date to be removed.
- **Backoff with jitter.** Waiting longer after each failed try, by a slightly random amount, so
  many clients do not retry at the same instant.
- **Golden test.** Comparing output to a saved copy that a person approved.
- **Single source of truth.** Each fact is kept in one place; everything else reads it from there.
- **Property-based test.** Stating what must be true for any input and letting the tool generate the
  inputs, in place of a few chosen examples.
