# Goal profile: frontend visual

Loaded after `frontend.md` and before the stack profile, on a ticket whose change alters what
renders: pages, components, markup, styles. A ticket that changes only hooks or client state skips
it. Thirty-five rules. `frontend.md` holds the engineering rules (state, data, accessibility,
bundle); this file holds what the page looks like and how it reads. Each rule carries the mistake
it prevents and a mark: `Audit: measured` when the visual audit reports a miss as a finding,
`Audit: not measured` when only a person or the visual reviewer can tell. A measured rule comes
back as a fix wave if you break it, so follow it now; a rule not measured is yours alone. The
default token values are in `frontend-visual-defaults.md`, which you read only when the repo has no
token set. Movement follows `motion.md`, read only when the change adds or alters it: Motion for
React projects, anime.js for the rest. A rule that is true of all code belongs in `core.md`.

## Start from the token set

1. Read the repo's token set (the theme block or the custom properties, and the design doc's
   Tokens table) before writing any value. Prevents: a value invented on the spot that sits on no
   scale. Audit: measured (an off-scale padding, margin, gap, font size, colour or radius).
2. With no token set, only the ticket that carries the foundation writes one, from the defaults
   file, into the repo's own theme. Any other visual ticket stops and says so in its report.
   Prevents: each screen inventing its own token set inline. Audit: not measured.

## Spacing

3. Use only values on the spacing scale. Prevents: 13 px here and 18 px there, the drift that
   makes a page look unfinished. Audit: measured.
4. Make the gap inside a group smaller than the gap between groups. Prevents: equal spacing
   everywhere, so nothing reads as grouped. Audit: not measured.
5. Put more space above a heading than below it. Prevents: a heading that floats between two
   blocks and reads as belonging to neither. Audit: not measured.
6. Give a component no outer margin; its parent owns the spacing through `gap`. Prevents: the same
   component spaced differently in each place and margins that collapse unpredictably. Audit: not
   measured.

## Hierarchy

7. Before editing a view, write a spatial thesis in the ledger: the reading path, what groups, what
   leads, the density. Before a large redesign, show the user about three structurally different
   options. Prevents: a view assembled element by element with no order. Audit: not
   measured.
8. Give each view one dominant element and one primary action. A button names its action.
   Prevents: every element at the same
   weight, so the eye has nowhere to start. Audit: not measured.
9. Quiet the secondary content before enlarging the primary, and reach for weight and colour before
   size. Prevents: a page that grows louder until nothing stands out. Audit: not measured.
10. Use at most three type sizes in running UI. Prevents: a size per element and a page that
    reads as noise. Audit: not measured (a size off the scale is, rule 3).

## Type

11. Pick the scale ratio by density: about 1.2 for dense UI, 1.25 for most product UI, 1.333 for
    expressive pages. Prevents: steps too close to tell apart, or so far apart that the middle
    sizes are missing. Audit: not measured.
12. Set body line height to about 1.5, and headings of 30 px and up to 1.1 to 1.25. Prevents:
    cramped paragraphs and headings that fall apart across two lines. Audit: not measured.
13. Keep running text 60 to 75 characters wide. Prevents: lines too long to track back to the
    start. Audit: not measured.
14. Never fix the height of a text box. Prevents: text that clips or overflows at a larger font
    size or in a longer translation. Audit: measured (overflow and clipping).

35. Delete text the user can act without. State each fact once and use one term per concept.
    Prevents: screens read slowly because they explain, repeat and rename. Audit: not measured.

## State matrix

15. Give every data-bound view loading, empty, error and populated states, and list each state in
    the screen's Screens row with how it is reached. Prevents: the most reported failure of
    generated UI, a view that only works with data. Audit: measured (a state with no way named is
    not reached); that a state looks right is not.
16. Give every interactive element hover, focus-visible, active and disabled states. Prevents: a
    control that gives no feedback, or that a keyboard user cannot see. Audit: not measured.
17. Give an empty state a message, and an action only when the user can add the data. Prevents: a blank panel that tells the person
    nothing about what to do next. Audit: not measured.
18. Never show loading as empty, and never show an error as empty. Use one skeleton, matching the
    layout it stands in for. Prevents: a person reading
    "no results" while the request is still in flight or has failed. Audit: not measured.

## Surface purpose

19. Name each screen's purpose in the Screens row: operate, persuade or read. Prevents: marketing
    flourish on a work screen, and a plain list on a landing page. Audit: not measured.
20. Apply the `frontend-design` plugin to persuade surfaces only. Prevents: one bold aesthetic move
    pushed onto a table the person works in all day. Audit: not measured.

## Operator density

21. On an operate surface, default to comfortable density and offer compact as an opt-in that
    persists. Prevents: a dense default that tires new users, or a compact choice lost on reload.
    Audit: not measured.
22. Give a long table a sticky header and a visible active-filter indicator, and keep the selected
    tab and filters in the URL. Prevents: scrolling
    away from the column names, and a filtered list taken for the whole data. Audit: not measured.
23. Make a whole row clickable, and edit it in a side panel, not a modal. Never open a modal from
    a modal. Prevents: the list vanishing behind the form that
    refers to it. Audit: not measured.
24. Right-align numbers in tabular figures. Prevents: digits that do not line up, so columns cannot
    be compared at a glance. Audit: not measured.

## Surface details

25. Make an outer radius equal the inner radius plus the padding between them. Prevents: nested
    corners that pinch or gape. Audit: not measured (a radius off the scale is, rule 3).
26. Use shadows for elevation and borders for structure, and reach for space or a background before
    a border. Prevents: a border around everything, and shadows that mean nothing. Audit: not
    measured.

## Refuse list

Each ban means: choose from the token set or the reference instead.

27. No grid of identical cards, no bordered card inside a bordered card, and no tiles for
    low-value figures. Prevents: the generic
    dashboard where structure comes from boxes, not from the content. Audit: not measured.
28. No single large radius and heavy shadow on every surface. Prevents: one look applied
    everywhere, which removes the elevation it was meant to show. Audit: not measured.
29. No purple or indigo gradient, no gradient text, no side-stripe card. Prevents: the stock
    generated look. Audit: not measured (a colour off the token set is, rule 3).
30. No monospace uppercase eyebrow label, no emoji as navigation, no invented status badge, no
    marketing verb on a work screen, no separator characters between words and no sparkle icon.
    Badges mark exceptions only. Prevents: decoration that claims a status or an action the
    product does not have. Audit: not measured.

## Logical properties

31. Write new CSS with logical properties: inline start and end, not left and right. Prevents: a
    layout that breaks for a right-to-left reader. Audit: not measured.

## This pipeline

32. A ticket that adds a screen adds its row to the design doc's Screens table. Prevents: a screen
    the audit never renders, so nothing measures it. Audit: not measured (the visual reviewer
    reports a route with no row).
33. An audit exception names the narrowest selector, the check and a reason. Prevents: a broad
    exception that silences a check for the whole page. Audit: not measured (it ignores a row whose
    selector matches every element of a screen; the Standards axis judges any other broad row).
34. Run the visual audit last in Verify, before the report, on the committed head after the test
    runs, as `worker.md` says. Prevents: a measured finding that reaches ship as a fix wave. Audit:
    not measured (this rule is the run itself).
