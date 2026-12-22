# Even layouts

For pages built from cards or panels: dashboards, admin pages, settings, record pages. It does not apply
to prose, a single form, a full-screen canvas or a deliberate masonry feed.

**How it is reported:** "too much space between the cards", "no symmetry", "it looks unfinished". Tightening
padding does not answer it. The cause is almost always one of these:

| What is seen | Cause in the code | Fix |
|---|---|---|
| A hole under a card | `items-start` on a grid of cards, or a short side rail beside a long record | Two columns that end together (below); move a short card into the figures at the top, or into a pair after the record |
| A card half empty | a stretched row: a short list beside a tall chart | Pair cards so that each column has something that can grow |
| The line between columns jumps | rows split 8/4, then 6/6, then 5/7 | One split for the whole page. Equal halves; a wide table takes the full width between two pairs |
| Gaps differ | each page picked its own `gap-*`; side by side and stacked cards use different ones | One gap for cards in both directions, on every page |
| A chart sits in the top of a tall card | a fixed chart height | The height is a minimum and the chart grows |
| Pages match themselves and not each other | each page was checked alone | Measure all pages in one run |

When it is reported on one page, measure every page before fixing any: it is rarely one page.

## Two columns that end together

Each card is as tall as its content. The spare height of the shorter column goes to a chart or a list that
scrolls; only when a column has neither does its last card stretch.

```css
.pair { display: grid; gap: 1rem; }
.pair > .column { display: contents; }                     /* a phone: one list */
@media (width >= 64rem) {
  .pair { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .pair > .column { display: flex; flex-direction: column; gap: 1rem; min-width: 0; }
  .column > .card { display: flex; flex-direction: column; }
  .column > .card:has([data-fill]), .column:not(:has([data-fill])) > .card:last-child { flex: 1 1 auto; }
  .card [data-fill="chart"] { flex: 1 1 auto; }            /* its height prop becomes min-height */
  /* A list asks for its rows, up to 18rem, then takes what is left. --rows: how many it has. */
  .card [data-fill="list"] { flex: 1 1 0; min-height: min(18rem, var(--rows) * 3.5rem); overflow-y: auto; }
}
```

- Every wrapper between the card and the growing part must be a flex column too, or the height stops there.
- A drawing sized by script reads its box with `ResizeObserver`, and is `position: absolute` in it. In the
  flow, its old height keeps the box from ever shrinking.
- On a phone, set `order` so the list takes from each column in turn. Otherwise all of the second column,
  which may hold the alerts, lands below the whole first one.
- A card the person may not see is left out, not rendered empty. With one column empty, the other takes the
  full width.
- Text centred in a stretched card reads as intended; text at its top reads as half empty.

## Measure

`scripts/walk.cjs` reads every page and tab at desktop and phone widths, and `scripts/check_layout.py` names
the holes, blank cards, odd gaps, moving splits and spills (SKILL.md, section 1). Add a wide desktop:

```bash
node "$SK/suit-up/scripts/walk.cjs" http://localhost:5173 /dashboard /fees --widths 1360,1920,390 > views.json
python3 "$SK/suit-up/scripts/check_layout.py" views.json --gap 16
```

Run it before and after. Keep the first count: it is the proof. A card is a box with a border on four sides
and rounded corners; pass `--card '<selector>'` when the project's cards are not.

**What makes the numbers lie:**

- A page that did not load has no cards, so it looks even. The script lists views with no cards.
- Opening a page a second can hit the API's own rate limit, and error screens get measured. Lift the limit on
  a throwaway local copy, never on a shared one.
- With too little data nothing is uneven. Seed real amounts, then also try one row and none.
- Fix the measure when a finding is wrong (text it could not see, a pane that scrolls), and say so when you
  compare the counts.

**What it does not see, so look yourself:**

- A filtered or narrowed mode, which often has its own layout code: choose a filter and measure again. Deal
  the cards that remain into the same two columns.
- Columns too narrow for their table: names wrapping over three lines (`squeeze` finds only the worst). Drop a
  column or give it full width.
- A toolbar that wraps one button onto a second line. Often two controls do the same thing: remove one.
- Whether it looks right. Open the pictures. A chart that crosses into the next card in a full-page
  screenshot can be the screenshot (the page was resized for it): check it in the live page first.

## Keep it

Add a source test, so the next page cannot bring it back: no card gap but the project's one in page code, and
no `items-start` on a multi-column grid of cards. Give the pair one shared component, and say in the
front end's README to use it.
