# Visual defaults

Read only when the repo has no token set, by the ticket that carries the foundation
(`frontend-visual.md`, rule 2), and by brainstorm when nobody is present to choose a direction
(the restrained default). A repo with a token set never reads it: the repo's tokens decide. The
values go into the repo's own theme (a Tailwind theme block or CSS custom properties) and nowhere
else; the design doc names tokens and never holds their values.

| Axis | Default |
| --- | --- |
| Spacing (px) | 4, 8, 12, 16, 24, 32, 48, 64, 96. Inside components 4 to 16, between components and sections 16 and up |
| Type (px) | 12, 14, 16, 18, 20, 24, 30, 36, 48, 60. Body 16. A system font stack |
| Colour | OKLCH. One neutral ramp of 9 to 11 steps tinted toward the brand hue, one brand ramp, three status ramps. Tokens named by role (text, text-muted, surface, surface-raised, border, accent, danger). No pure black |
| Dark mode | A second set of values under the same token names, never an automatic invert |
| Contrast | WCAG 2.2 AA: 4.5:1 for text, 3:1 for large text, control borders, focus rings and icons |
| Motion | 100 ms for small feedback, 200 to 300 ms for larger changes, 400 ms at most. Off under `prefers-reduced-motion` |
| Targets | At least 24 by 24 CSS px (WCAG 2.5.8). More in touch layouts |
| Direction | One font family and one accent, chosen once and locked in the tokens. The restrained default is the system font stack, the neutral ramp and a single accent |
