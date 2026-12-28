# Motion guide

Read when a change adds or alters movement on screen.

## Library

- A React project (`react` in its dependencies): **Motion** (the `motion` package, `motion/react`).
- Everything else: **anime.js**.

A plain CSS transition is enough for a hover, a fade or a colour change; add a library only when the
movement needs sequencing, gestures, layout or exit animation. A project that already has an
animation library keeps it. Check the installed version's docs before writing against either.

## How it moves

- Motion explains a change: where something came from, what it became. Movement with nothing to
  explain is left out.
- Small responses take about 100 to 200 ms, panels and page parts 200 to 300 ms.
- Things entering ease out, things leaving ease in.
- Animate `transform` and `opacity`; animating size or position reflows the page.
- Honour `prefers-reduced-motion`: the end state appears without the movement.
