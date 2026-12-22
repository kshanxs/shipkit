---
name: ui-sweep
description: "Audit and fix UI and UX bugs in web front ends: layout breaks (misaligned buttons, orphaned text, overflow, broken symmetry, uneven gaps between cards), responsive regressions, accessibility gaps, interactive elements that do not work, visual hierarchy errors and state that does not match. Use when the user says 'fix the UI', 'UX bug', 'layout is broken', 'button is in the wrong place', 'something looks off', 'no symmetry', 'too much space between the cards', 'audit the front end', or 'review the interface'. Follows the stack-web project profile; pairs with bug-sweep for deeper review and docsync for changelogs."
---

# UI sweep

Audit the visible interface for layout, responsive, accessibility and interaction bugs, fix the ones
you find, and file shipkit feedback when a pattern is not yet in this skill.

Run `python3 $SK/switchboard/scripts/project.py show` first (`$SK` is the skills folder this skill is
installed in): the profile says which front-end stack and surfaces apply. Follow stack-web for the
project's conventions and checks.

## 0. What is in scope

| Surface | Look at |
|---|---|
| Web front end (Vite, React, Vue, Svelte, Tailwind, etc.) | Every `.tsx`, `.jsx`, `.vue`, `.svelte` file and every CSS/Tailwind class |
| Responsive | `sm:`, `md:`, `lg:`, `max-sm:`, `pointer-coarse:` and any media-query equivalent |
| Accessibility | Labels, roles, aria attributes, focus order, keyboard operability |
| Interaction | Click targets, disabled states, loading indicators, error display |
| Visual hierarchy | Spacing, alignment, symmetry, grouping of related elements |

Not in scope: backend logic, API contracts, database queries (use bug-sweep or harden for those).

## 1. Audit checklist

Run every item below against the changed files and the pages they affect. Focus first on the
viewport widths the project targets (usually 375 px phone, 768 px tablet, 1280 px desktop). When a
browser is available, look at the real page at those widths instead of reasoning from the code.

### A. Layout and grouping

- **Sibling confusion:** a status text, badge or label and its action button are separate siblings
  in a flex or grid container but should be grouped. They end up far apart, with the text on one
  side and the button on the other, breaking visual symmetry.
  - *Fix:* wrap them in one flex container with a gap (`flex items-center gap-2`) so they move as
    one unit.
- **Orphaned elements:** a label, chip or icon that is not inside the same flex row as the element
  it describes. Common in page headers, section and card titles, and dialog footers.
- **Flex overflow:** a long word (URL, error, machine name) without `break-words`, `truncate` or
  `min-w-0` on its container pushes the layout wider than the viewport.
- **Grid gaps:** a grid item missing `min-w-0` lets long content stretch the column; a cell missing
  `px-*` padding sits flush against the border.
- **Misaligned baselines:** text and controls that should sit on the same baseline have mismatched
  `mt-*`, `py-*` or font sizes.

- **Uneven cards:** a hole under a short card, a card stretched half empty, gaps that differ between
  pages, or a line between columns that moves from row to row. Reported as "too much space" or "no
  symmetry". Do not answer it with padding: read [references/even_layouts.md](references/even_layouts.md),
  measure every page, and give the page one gap and two equal columns that end together.

### B. Buttons and controls

- **Button bar asymmetry:** N buttons on the left, M on the right, no logical grouping. The row
  looks unbalanced.
- **Ghost buttons on dark backgrounds:** ghost buttons (muted text, no fill until hover) blend into
  dark surfaces. Check contrast on every theme.
- **Disabled state visibility:** a disabled button should still look clickable but muted, not
  invisible or identical to its enabled state.
- **Loading state:** an async action must show a spinner; a button that does nothing during the
  wait feels broken.
- **Touch target size:** every interactive element is at least 40 x 40 px on touch devices
  (`pointer-coarse:`). Check `h-8` on a phone: it is 32 px, too small.

### C. Responsive

- **Mobile overflow:** horizontal scroll where there should be wrapping or stacking. Check
  `flex-wrap`, `overflow-x-auto` and `min-w-0` on flex children.
- **Hidden columns:** a `<col className="hidden">` that should be visible at a breakpoint, or one
  that is still visible when it should be hidden. Verify every `hidden`, `sm:table-cell`,
  `xl:table-cell`, `max-sm:*` class.
- **Font and tap sizes:** text smaller than 13 px on mobile; tap targets smaller than 40 px.
- **Dialogs and drawers:** a dialog wider than the viewport, or a drawer that covers the system
  navigation bar. Check `w-full`, `max-w-*` and safe-area insets.

### D. Accessibility

- **Clickable elements without labels:** an icon button without `aria-label` or visible text. Screen
  readers announce nothing.
- **Checkboxes without labels:** a checkbox without an `<label>` or `aria-label`.
- **Role mismatches:** `role="radiogroup"` without `role="radio"` children, `aria-checked` missing
  on the radio buttons, or `aria-expanded` not toggling with the element it controls.
- **Focus order:** keyboard navigation jumps to an unexpected element. Check that `tabIndex` and
  DOM order match the visual order.
- **Color-only meaning:** error, warning or success conveyed only by color, with no icon or text.

### E. State and feedback

- **Empty states:** a filtered list shows nothing but does not say why. Add "No items match" or
  "Clear filters".
- **Error display:** an error from an API call is not shown, or is shown in the wrong place.
- **Stale data:** a timestamp says "just now" after a refresh did not re-read from the server.

## 2. Common fixes (copy these patterns)

### Group a status label with its button

```tsx
{/* Before: broken symmetry: label floats left, button floats right */}
<span className="text-xs text-muted">Synced 2 min ago</span>
<Button onClick={sync}>Sync</Button>

{/* After: grouped, moves together */}
<span className="flex flex-wrap items-center gap-2">
  <span className="text-xs text-muted">Synced 2 min ago</span>
  <Button onClick={sync}>Sync</Button>
</span>
```

### Even out cards side by side

```tsx
{/* Before: the shorter card leaves a hole, and the next row splits somewhere else */}
<div className="grid items-start gap-6 lg:grid-cols-[2fr_1fr]">
  <TrendCard />
  <AlertsCard />
</div>

{/* After: two equal columns; each column's spare height goes to its chart or scrolling list */}
<Pair
  left={[<TrendCard key="trend" />]}
  right={[<AlertsCard key="alerts" />, <PaymentsChart key="payments" />]}
/>
```

`Pair` is a small shared component to add to the project; its CSS is in
[references/even_layouts.md](references/even_layouts.md).

### Prevent text overflow in flex

```tsx
{/* Before */}
<div className="flex items-center gap-2">
  <span>{longErrorMessage}</span>
</div>

{/* After */}
<div className="flex min-w-0 items-center gap-2">
  <span className="break-words">{longErrorMessage}</span>
</div>
```

### Align a dialog footer

```tsx
{/* Before: the footer is not a flex row, so the buttons stack or hug the left edge */}
<div className="mt-4">
  <Button onClick={cancel}>Cancel</Button>
  <Button variant="primary" onClick={submit}>Save</Button>
</div>

{/* After: one row, actions on the right, wrapping on a narrow screen */}
<div className="mt-4 flex flex-wrap justify-end gap-2">
  <Button onClick={cancel}>Cancel</Button>
  <Button variant="primary" onClick={submit}>Save</Button>
</div>
```

### Accessible icon button

```tsx
{/* Before */}
<button onClick={toggle}><X /></button>

{/* After */}
<button onClick={toggle} aria-label="Close"><X aria-hidden="true" /></button>
```

## 3. Checking your fix

1. **Checks:** the project's typecheck, lint and tests, as stack-web runs them; no new errors.
2. **Visual:** open the page at every breakpoint (phone, tablet, desktop; with no browser, think through each one). Does the fix hold at
   375 px? Does it wrap sensibly at 768 px? For a page of cards, run `scripts/layout_probe.js` in it and
   `python3 "$SK/ui-sweep/scripts/check_layout.py"` on the result, before and after.
3. **Keyboard:** can every interactive element be reached and activated with Tab + Enter?
4. **Changelog:** add a line under `## [Unreleased]` (`### Fixed` or `### Added`) in the package's
   `CHANGELOG.md`.
5. **Docsync:** run `python3 "$SK/docsync/scripts/check_docs.py" --changed` and fix what it reports.
6. **Report:** give what you found, fixed and left open to triage-report, with a file link or a
   screenshot for each. In `/break` it goes into that run's one report.

## 4. When you find a new UI/UX pattern

This skill is a living document. When you fix a bug whose root cause is not listed above:

1. Add the pattern to section 2 with a Before / After example.
2. If the checklist is missing the symptom, add it to section 1.
3. Draft shipkit feedback so the skill improves for everyone, following the shipkit-feedback skill:

```bash
F="python3 $SK/shipkit-feedback/scripts/feedback.py"
$F draft --skill ui-sweep \
    --title "<the new pattern>" \
    --happened "<generic description of the symptom>" \
    --lesson "<the rule>" \
    --change "Add the pattern to skills/ui-sweep/SKILL.md, section 2 (or the symptom to section 1)"
```

`draft` refuses project names, private paths, secrets and skills from other packs; if it does,
rewrite the draft in generic terms. Filing follows shipkit-feedback's consent rules.
