---
name: suit-up
description: "Suit Up: audit and fix UI and UX bugs in a web front end by measuring every page in a real browser at desktop and phone widths, then fixing what the numbers and a look show: text squeezed to one letter a line, a page wider than the phone, tap targets under 40 px, icon buttons with no name, tiny text, uneven cards and gaps, orphaned or misaligned controls, responsive regressions, accessibility gaps, broken interactions and state that does not match. Use when the user says 'suit up', 'fix the UI', 'UX bug', 'layout is broken', 'button is in the wrong place', 'something looks off', 'no symmetry', 'too much space between the cards', 'text wraps one letter per line', 'audit the front end' or 'review the interface'. Follows the stack-web project profile; reports through triage-report."
---

# Suit Up

Measure the interface in a browser, fix what the measure and a look find, and prove the fix with the
same measure. Run `python3 $SK/switchboard/scripts/project.py show` first (`$SK` is the skills folder
this skill is installed in) and follow stack-web for the project's conventions and checks. Backend
logic, API contracts and queries belong to bug-sweep and harden.

## 1. Measure every page

With the app running, from the front end's folder:

```bash
node "$SK/suit-up/scripts/walk.cjs" http://localhost:5173 / /invoices /settings > views.json
python3 "$SK/suit-up/scripts/check_layout.py" views.json
```

- walk.cjs opens each path at 1360 px and as a 390 px phone with touch (`--widths 1360,768,390,360` for
  more), reads it as it loads, again with its collapsed sections open (`<details>`, accordion buttons),
  and once for each tab in `main`. `--state state.json` signs in (Playwright's `storageState`, one run
  for each role).
- It loads the project's own Playwright. When the project has none, install `playwright` in a scratch
  folder outside the project, using a browser build already in the Playwright cache, and run it from
  there.
- In another browser tool: open the collapsed sections, then evaluate `scripts/layout_probe.js`
  followed by `probeLayout({ label })` at each width, and pass the results to check_layout.py.
- Measure before you change anything and keep that count: it is the proof. Give check_layout.py every
  view at once. It judges gaps across pages of the same width and lists a finding seen on several
  views once.

| Kind | What it measured | Fix |
|---|---|---|
| `squeeze` | 20+ characters in a box under 110 px wide, over 3 lines: fixed-width siblings left the text no room | Its own line on a phone (section 3) |
| `wide` | The page scrolls sideways (it names what sticks out), or a phone lays the page out wider than its screen | `min-w-0 wrap-anywhere` on the flex child, `max-w-full`, `overflow-x-auto` on a data-only table's wrapper (not alone when a row has actions); the viewport tag |
| `hidden-action` | On desktop, a button, link or field sits past the right edge of a sideways-scrolling box (skips code blocks, tab strips and carousels) | In order: stack secondary facts under a main one, let the longest text column shorten, then keep the action column in view (for example sticky right) |
| `tap` | On touch, a control under 40 x 40 px. A checkbox counts with its label; a link inside a sentence is exempt | `min-h-10 min-w-10`, or `pointer-coarse:` to keep the desktop dense |
| `unnamed` | A button, link or field a screen reader announces with no name | `aria-label`, a `<label>` or visible text; `aria-hidden="true"` on the icon |
| `tiny` | Text under 13 px on a phone | 13 px or more |
| `hole`, `blank`, `gap`, `split`, `spill` | Uneven cards: a hole under a short card, a card half empty, odd gaps, a column line that moves, a chart outside its card | [references/even_layouts.md](references/even_layouts.md): one gap, two columns that end together |

The numbers lie when the page is not what a person sees:

- A page that failed or answered an error is measured as it is. walk.cjs prints each error status, and
  check_layout.py lists the views with no cards.
- With too little data nothing squeezes, spills or leaves a hole. Seed long, real values (seedbed), then
  also try one row and none.
- When a finding is wrong (text it could not see, a pane that scrolls), fix the measure, and say so when
  you compare the counts.

## 2. Look at what it cannot measure

Open the screenshots at each width, or the live page, and check:

- **Grouping:** a status text and its button as separate children of a `justify-between` row end up at
  opposite edges. Wrap them in one `flex items-center gap-2`. The same goes for a label, chip or icon
  outside the row of the thing it describes, in headers, card titles and dialog footers.
- **Button rows:** groups that do not balance; a dialog footer that is not `flex flex-wrap justify-end
  gap-2`; a toolbar that wraps one button onto a second line (often two controls do the same thing:
  remove one).
- **Alignment:** text and controls that should share a baseline but have different `mt-*`, `py-*` or
  font sizes.
- **States:** a ghost button lost on a dark surface; a disabled state that is invisible or looks
  enabled; an async action with no spinner; an error, warning or success shown by colour alone.
- **Breakpoints:** every `hidden`, `sm:table-cell` and `max-sm:*` shows and hides the right thing at
  each width; a dialog fits a phone (`w-full max-w-*`) and clears the safe area.
- **Accessibility beyond names:** radios inside `role="radiogroup"` carry `role="radio"` and
  `aria-checked`; `aria-expanded` follows its panel; Tab order follows the visual order, and Tab and
  Enter reach and use every control.
- **Keeping the place:** at each width, scroll down, use every filter, tab, year and toggle, and
  compare the clicked control's position on screen before and after (`getBoundingClientRect().top`,
  not `scrollY`: content above it may rightly get shorter). A jump to the top means the router took
  the change for a new page (stack-web, Routing). Found in one app, check every app.
- **Data states:** an empty filtered list says why ("No items match", "Clear filters"); an API error
  shows where the action happened; "just now" re-reads the server.
- **Modes:** a filter or a narrowed mode often has its own layout code. Choose one and measure again.

## 3. Fixes to copy

Long text in a row of fixed-width parts (`squeeze`):

```tsx
{/* Before: on a phone the fixed parts take the row and the text gets 0 px, one letter a line */}
<li className="flex items-start gap-2">
  <span className="w-32 shrink-0">{term}</span>
  <Badge className="shrink-0">{status}</Badge>
  <span className="min-w-0 flex-1">{reference}</span>
  <time className="shrink-0">{time}</time>
</li>

{/* After: on a narrow screen the text takes a full-width line of its own */}
<li className="flex flex-wrap items-start gap-2">
  <span className="w-32 shrink-0">{term}</span>
  <Badge className="shrink-0">{status}</Badge>
  <span className="min-w-0 flex-1 max-sm:order-last max-sm:basis-full">{reference}</span>
  <time className="shrink-0">{time}</time>
</li>
```

A long word that pushes the page wide (`wide`): the flex or grid child itself gets the fix, since
`min-w-0` on its parent does not let it shrink.

```tsx
<div className="flex items-center gap-2">
  <span className="min-w-0 wrap-anywhere">{longErrorMessage}</span>
</div>
```

An icon button (`unnamed`):

```tsx
<button onClick={toggle} aria-label="Close"><X aria-hidden="true" /></button>
```

A status label grouped with its button:

```tsx
<span className="flex flex-wrap items-center gap-2">
  <span className="text-xs text-muted">Synced 2 min ago</span>
  <Button onClick={sync}>Sync</Button>
</span>
```

Cards side by side that end together: the `Pair` component and its CSS in
[references/even_layouts.md](references/even_layouts.md).

## 4. Prove the fix

1. Run walk.cjs and check_layout.py again at the same widths. The count goes down and nothing new
   appears. Give both counts.
2. The project's typecheck, lint and tests, as stack-web runs them.
3. A line under `## [Unreleased]` in the package's `CHANGELOG.md`, then
   `python3 "$SK/docsync/scripts/check_docs.py" --changed`.
4. Give what you found, fixed and left open to triage-report, with a file link or a screenshot for
   each. In `/break` it goes into that run's one report.

## 5. A bug this skill does not know

Draft shipkit feedback so the skill learns it: a check for check_layout.py when a number can show it,
otherwise a line in section 2 and a fix in section 3. Do not edit the installed copy, since the next
install replaces it. Filing follows shipkit-feedback's consent rules.

```bash
python3 "$SK/shipkit-feedback/scripts/feedback.py" draft --skill suit-up \
    --title "<the pattern>" --happened "<the symptom, in generic terms>" \
    --lesson "<the rule>" --change "<the check or line to add to skills/suit-up>"
```

`draft` refuses project names, private paths, secrets and other packs' skills. If it does, rewrite the
draft in generic terms.
