---
name: stack-web
description: "Conventions and validation for a web front end on Vite or Vite+ (vite-plus, the `vp` command): layout, one API client (with tenant headers when the project is multi-tenant), routing with typed search params, server state vs client state, query keys, forms with a schema, offline outbox, sign-in, accessibility, tests and the checks to run. Use when building, fixing or refactoring a page, component, hook, store, route, form or mock in a web app; when touching vite.config.*; and when the user says 'frontend', 'UI', 'screen', 'page', 'component', 'Vite', 'Vite+', 'vp', 'typecheck' or 'vitest'."
---

# Web front end (Vite and Vite+)

The examples are React with TypeScript; the rules hold for Vue, Svelte or Solid. Read the app's
own README first. Find the app: the `[stack]` table of `shipkit.toml` may name it
(`web_dirs = ["apps/web"]`); otherwise look for `vite.config.*`.

**Which toolchain?** [references/vite.md](references/vite.md) for plain Vite (scripts in
`package.json` call `vite`, `vitest`, `tsc`, a linter); [references/vite-plus.md](references/vite-plus.md)
for Vite+ (the `vp` command: `vp dev`, `vp build`, `vp test`, `vp lint`, `vp fmt`, config in one
`vite.config.ts`, tests import from `vite-plus/test`). Use the package manager the lock file names
(`pnpm-lock.yaml`, `bun.lock`, `package-lock.json`, `yarn.lock`), never a different one.

## Layout

| Path | Holds |
|------|-------|
| `src/routes/` or `src/app/` | The route table and each page's search-param schema |
| `src/features/<feature>/` | Pages, feature components, feature hooks |
| `src/components/ui/` | Shared primitives; import them, never copy them into a feature |
| `src/lib/api.ts` | The one API client (auth refresh, tenant headers, idempotency keys) |
| `src/stores/` | Client state only: session, selected tenant, theme |

Two apps in one repository (a customer app and an operator console) never import from each
other; shared code goes in a package, and a boundary check in CI holds it.

## Talking to the API

- Use the one client (`api` from `@/lib/api`); never a second `fetch` wrapper or Axios instance,
  which would skip its auth refresh, its tenant header and its offline outbox.
- The API's route and schemas are the contract: match field names, query parameters and status
  codes exactly (wire-api skill). Prefer types generated from the OpenAPI document.
- **[multi-tenant]** Tenant-scoped calls send the tenant header (`X-Workspace-ID`). Headers are
  routing context, not authorization: the API enforces permissions. Skip this when the project
  profile (`project.py show`) is not multi-tenant.
- A change that may wait for a connection says so where it is made and handles a queued answer.
  Never queue a change that takes money, allocates a number, or would be wrong an hour later.
- **[self-hosted]** A web app served by a self-hosted server sends changes from its own origin
  only, with the same-origin credentials the server checks (Origin or a CSRF token); never turn
  those checks off for convenience in development builds that ship.

## Routing

- A page reads its own params and search through the router's typed API, never by parsing
  `window.location` or building a `URLSearchParams` by hand.
- Everything after the `?` is declared in a schema (zod); a bad value is dropped, never an error.
- Guards decide signed in or not (and, with tenants, tenant chosen or not); what a role may see follows the API's
  answer.
- A loader starts a request and never waits for it; the page's hook uses the same query options,
  or the request is made twice.
- Only a change of page scrolls to the top; a changed filter, tab or year kept in the search params
  keeps the reader's place. A router's scroll restoration may treat every change of the address as
  a new page: check what yours does, and turn the reset off for those changes (TanStack Router
  `resetScroll: false`, React Router `preventScrollReset`, or one rule in the router's set-up, which
  also covers switches added later). A paging offset, or tabs that act as pages, may count as new
  pages. Content that loads shorter than before can still pull the reader up: hold the page's height
  while it loads. When one app of a repository has this, check the others (suit-up has the probe).
- Split pages into their own chunks (`React.lazy` per route) when the entry chunk is large, and
  prefetch the other route chunks in `requestIdleCallback` once the app is ready, so navigation
  stays instant without growing the entry. Browser checks then wait for the destination element
  (`await expect(page.getByRole("heading", ...)).toBeVisible()`), never a fixed
  `waitForTimeout`, which fails in dev while a chunk loads.

## State

- Server data lives in the server-state cache (TanStack Query or the framework's equivalent).
  Client stores (Zustand, Pinia) hold only client state: session, selections, theme. Never a whole
  dataset.
- Query keys include every input the answer depends on (user, tenant, role, filters, ids), so one
  tenant's data never shows for another.
- Invalidate the affected keys after every mutation.
- Data that must survive offline goes in IndexedDB (Dexie), not in the query cache, and is wiped
  on sign-out.
- A value many components read on a timer (a shared clock, "now" for countdowns) lives in one
  module-level store read with `useSyncExternalStore`. Create `subscribe` and `getSnapshot` once
  per store, never inline: a new `subscribe` each render makes React resubscribe every render, and
  if subscribing also updates the stored value the snapshot changes each time and React throws
  "Maximum update depth exceeded". `subscribe` never changes the snapshot.
- Forms: one schema (zod) with a form library (React Hook Form); no hand-rolled form state.
- Sign-in: the identity provider owns the session; a store may read the user, never decide it.

## Buttons, dialogs and focus

- A shared `Button` takes `onClick: () => unknown` and, when the handler returns a promise, shows
  a pending state (disabled, a spinner) until it settles. Pass the action straight through
  (`onClick={save}` or `onClick={() => save(id)}`); never `onClick={() => void save()}`, which
  throws the promise away so the button cannot show that anything is happening.
- Give buttons and tappable rows `touch-action: manipulation` and an `:active` style, so a tap
  shows at once on a phone.
- An effect that moves focus (a dialog or focus trap saving the focused element, focusing the
  first field, giving focus back on cleanup) must not list callback props (`onClose`) as
  dependencies. Callers pass a new arrow on every render, so the effect re-runs on each render:
  on a page that polls, open dropdowns close by themselves and typing jumps to another field.
  Read the callback through `useEffectEvent` (React 19.2+) or a ref updated in an effect, so the
  effect runs once each time the dialog opens. The same holds in React Native.
- When a report says "typing gets interrupted", "I can't type" or "a dropdown closes by itself",
  look first for focus effects that re-run on each render, before blaming keyboard shortcuts.
  Check it in a browser: open the dialog on a page that polls, focus a select, wait through two
  polls and check that `document.activeElement` has not changed; type, wait, type again and check
  that the field holds both halves.

## Long text from outside the app

Text the app did not write has no break points: file paths, emails used as names
(`name-12345@example.com.json`), URLs, tokens, IDs, provider and machine error messages, stack
traces. In a flex or grid item the default `min-width: auto` makes the item at least as wide as its
longest word, so such a value spills out of its card; `overflow-wrap: break-word` alone does not
fix a flex child.

- Base styles: `overflow-wrap: break-word` on `body`, so every block of text breaks long words.
- Every flex or grid child that shows outside text gets `min-width: 0` and
  `overflow-wrap: anywhere` (Tailwind v4: `min-w-0 wrap-anywhere`). Unlike `break-word`,
  `anywhere` lowers the element's min-content width, so the item can shrink. Use `truncate` with a
  `title` only where the full value is not needed.
- A row of fixed-width parts (`shrink-0` labels, badges, times) beside one `flex-1 min-w-0` text
  can leave the text 0 px wide on a phone. It wraps one character per line and the row grows
  thousands of pixels tall, while nothing overflows. On narrow screens give long text a full-width
  line of its own: `flex-wrap` on the row, then `max-sm:order-last max-sm:basis-full` on the text.
- When a spill is reported on one screen, search every screen for flex and grid children that
  render such fields without `min-w-0`.
- Mocks and seeds hold one long, unbroken, realistic value for each field that shows outside text
  (seedbed); tidy short mock strings hide this bug.

## Third-party renderers

Tailwind's preflight resets `list-style` on `ul` and `ol`, so a component that relies on browser
defaults (a markdown renderer, rich text, a docs viewer) shows lists with no bullets or numbers.
Restore them on the renderer's wrapper (`[&_ul]:list-disc [&_ol]:list-decimal`, with padding), and
assert the computed `listStyleType` of a rendered list item in the browser check.

## Charts

- Pick the time range from the signal's period. A value that resets on a short cycle (a quota
  window of a few hours, a rate-limit counter) drawn raw over days is a sawtooth that hides every
  other series. Over a long range draw it as its peak per day (bars) under the slow series' line,
  and offer a short range where the raw line is readable.
- Round the chart's "now" down to the sampling step, so a countdown that ticks every few seconds
  does not redraw every chart on the page.

## Dependencies

- `--legacy-peer-deps` (or `legacy-peer-deps=true` in `.npmrc`), used to keep one large unwanted peer
  out, drops every package's peers: a peer another library imports (such as `react-is` for a
  charting library) vanishes while typecheck, lint, unit tests and the dev server still pass, and
  only the production build fails to resolve it. After any install with it, run the production
  build, and list the peers other packages need as direct dependencies.
- `npm ci --dry-run` still deletes `node_modules`: it is not a safe lockfile check in a working tree
  in use. Check with `npm ls`, or run it in a throwaway copy.
- A library built for React Native whose web build imports only a few things from `react-native`
  (`Platform.OS`, `processColor`) can run without react-native-web: point `resolve.alias` for
  `react-native` at a small shim that exports just those. A missing export then fails the build
  instead of failing silently at run time.

## Accessibility

- Set `type` on every button in a form. Keep native attributes, refs, labels (`htmlFor`/`id`) and
  keyboard focus.
- Decorative elements get `aria-hidden="true"`; icon-only buttons get an `aria-label`.
- Check keyboard focus, a phone-width viewport and dark mode for every changed screen. At 360 and
  390 px wide, no page is wider than the screen, and every page and tab is reachable without a
  hamburger menu (a bottom tab bar with a "More" sheet works well).
- Check phone widths with device emulation, never by shrinking a desktop window. Desktop Chrome
  will not go below a minimum width (about 500 px), so a 390 px headless window screenshot shows a
  page laid out wider and then cropped, which looks like overflow that is not there and hides real
  problems; it also skips touch, `hover: none`, `pointer: coarse` and the pixel ratio. Use
  Playwright's `newPage({ viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true,
  deviceScaleFactor: 2 })` or the Chrome DevTools Protocol `Emulation.setDeviceMetricsOverride`
  with `mobile: true`. Assert on numbers as well as the picture: `scrollWidth === innerWidth`, and
  the bounding boxes of controls that must stay on screen (a primary button above a fixed bottom
  bar), at full height and at short heights such as 390x664 (browser toolbars showing) and 360x640.
- A global reduced-motion rule (`* { animation-duration: 0.01ms !important }`) fits one-shot
  transitions but makes an `infinite` animation (a pulse, a spinner, a flowing SVG dash) run
  thousands of cycles a second, which flickers. Give looping animations a class and set
  `animation: none !important` on it under `prefers-reduced-motion: reduce`, and keep the state
  readable without motion (colour, shape, an icon). Check with Playwright's
  `reducedMotion: 'reduce'` page option.
- With several themes or palettes, run the contrast check in a real browser once per theme, not only
  on the default. Measure text against the background it actually sits on: status text on its own
  tinted chip (red on red at 15%) often passes on the page and fails on the chip, and palettes
  derived from another source need their text roles lifted until every one passes.
- Theme tokens written with `light-dark()` follow the `color-scheme` of the element that uses them,
  so a dark panel inside a light page only needs `color-scheme: dark`. Below Chrome 123, Edge 123,
  Firefox 120 and Safari 17.5, Lightning CSS (Vite's CSS minifier) lowers `light-dark()` into
  `var(--lightningcss-light, ...) var(--lightningcss-dark, ...)`, which resolves where the custom
  property is declared (usually `:root`): every nested `color-scheme` silently stops working in the
  production build while dev may look right. Set `build.cssTarget` to those versions or newer, and
  check the built CSS: `grep -l lightningcss- dist/assets/*.css` must find nothing.
- SVG presentation attributes (`fill="..."`, `stroke`, `stop-color`) do not accept `var()` or
  `color-mix()`. Set theme colours on SVG through `style` (`el.style.fill = "var(--accent)"`), and
  resolve tokens to numbers (a hidden probe element's computed `color`, drawn on a 1x1 canvas) for
  Canvas drawing and colour maths. An element not yet in the document has no computed style (the
  colour reads as empty, then black): components built before they are attached must read through
  the document root until then and must not cache that result.
- A contrast check that reads `getComputedStyle(el).color` with a regex for `rgb()` misreads modern
  colours: computed values may stay `oklch(...)`, `color(srgb ...)` or `color-mix(...)`, and the
  numbers it pulls out are not red, green and blue, so it reports passes and failures at random.
  Resolve each colour to sRGB in the page first: paint it into a 1x1 canvas
  (`ctx.fillStyle = value; ctx.fillRect(0, 0, 1, 1); ctx.getImageData(0, 0, 1, 1).data`) and use
  those values. The same trick turns a theme colour into a hex string for
  `<meta name="theme-color">`, which some browsers do not accept as `oklch()`.
- Effects tuned for a dark theme often break in a light one: a blurred glow or bloom (an SVG
  `feGaussianBlur`, a large coloured `box-shadow`) turns into a smeared haze on a pale surface, and
  very bright accent colours (neon green or red) drop below 3:1 against it. Give the light theme its
  own treatment, such as solid fills, a faint halo and deeper mid-tone accents, and check every
  light palette in a real browser rather than assuming the dark styles carry over.
- Avoid a vertical scroll box inside a scrolling page on touch screens: a swipe on it can trap the
  page. Cap the rows with "Show more", or release the box under `@media (pointer: coarse)`
  (`max-height: none; overflow-y: visible; overscroll-behavior: auto`). Use `overscroll-contain`
  only on overlays (sheets, dialogs, viewers).
- When this is reported on one page, search every page for `overflow-y-auto`, `overflow-auto`,
  `max-h-` and `overscroll`. Check with touch emulation (Chrome DevTools Protocol
  `Emulation.setTouchEmulationEnabled` and `Emulation.setEmitTouchEventsForMouse`), then confirm
  `matchMedia('(pointer: coarse)').matches`.

## Validate

Run the app's own scripts (see the reference for your toolchain): install from the lock file,
typecheck, test, lint (compare with the baseline count), build. Tests run in a DOM environment
(happy-dom or jsdom); a file that needs none says so (`// @vitest-environment node`). If the app
has no formatter configured, do not run one: it would rewrite every file. Run Vite+ through the
project's script or `node_modules/.bin/vp`: `npx vp` without the local install fetches an unrelated
npm package named `vp`.

Make a check fail once before trusting its pass: a typecheck script can exit 0 having read no file
([references/vite.md](references/vite.md)).

**DOM tests that fail in storage setup.** Recent Node versions ship their own Web Storage, and a
global `localStorage` from the runtime can shadow the one happy-dom or jsdom provides (the runner
may warn that `localStorage` needs a storage file). When several unrelated tests fail while setting
up storage, check the Node version and where the global comes from before changing how the app
stores state: run the failing files once with `NODE_OPTIONS=--no-experimental-webstorage` (when
that Node accepts the flag) and compare. If they pass, set the flag for the test command only, in
its script or the test config, never globally, and keep the comparison in mind so it does not
hide a real bug in the app's storage code.

**Checking in a real browser on a Linux server.** A headless Chromium on a fresh server often fails
to start with `error while loading shared libraries`. Run `ldd <chromium binary> | grep "not found"`
to list what is missing and install only those packages (or `npx playwright install-deps`, which
installs many more). Use a browser build that is already in the Playwright cache through
`executablePath` (from an environment variable, never a hard-coded path) rather than downloading
another. Measure layout after CSS transitions finish, and select the exact element under test (give a
decorative SVG a data attribute): an icon's `<svg>` matches a bare `svg` selector.

**Overflow checks at each width.** Comparing `document.documentElement.scrollWidth` with
`clientWidth` misses a child spilling out of its card when an ancestor clips it or a grid track
absorbs it. Also check each bordered box, at every width you test:

```js
// Run with page.evaluate(auditSpill) in Playwright; expect an empty list.
function auditSpill() {
  return [...document.querySelectorAll("body *")].filter((el) => {
    const s = getComputedStyle(el);
    const bordered = parseFloat(s.borderLeftWidth) > 0 || parseFloat(s.borderRightWidth) > 0;
    return bordered && s.overflowX === "visible" && el.scrollWidth > el.clientWidth + 1;
  }).map((el) => `${el.tagName.toLowerCase()}.${[...el.classList].join(".")}`);
}
```

For a wider sweep, append a long unbroken token (`/srv/app/data/subfolder/a-long-file-name.json`)
to each text leaf and run the check again; it finds every place that would spill. Expect noise
from short fixed labels (counts, times, badges) and keep the places that can hold outside text.

**Squeezed text at each width.** Text squeezed into a narrow box passes both overflow checks:
`scrollWidth` equals `innerWidth` and no box spills. At 390 px, open the collapsed sections
(`<details>`, accordions), then flag any element with 20 or more characters of its own text that is
under about 110 px wide and more than 3 lines tall. suit-up's `walk.cjs` and `check_layout.py` run
this check with the page-width, tap-target, control-name and text-size checks, at desktop and phone
widths.

**Compression on a server that serves the app itself.** When the project's own server sends the
built front end and its JSON, with no web server (nginx, Caddy) in front, nothing compresses them
unless the server does: tunnels and serve commands (`tailscale serve`, `cloudflared`, `ssh -L`)
pass bodies through. On localhost that looks instant; over a relayed or mobile link a megabyte of
script and a large poll every few seconds make the app feel stuck while the API answers in
milliseconds. Check the largest asset and the busiest API route, with and without compression:

```bash
curl -s -H 'Accept-Encoding: br, gzip' -o /dev/null -w '%{size_download}\n' "$URL"
curl -s -o /dev/null -w '%{size_download}\n' "$URL"
```

The first must be much smaller (and the response must carry `Content-Encoding` and
`Vary: Accept-Encoding`). Judge load time in a throttled browser (Chrome DevTools Protocol
`Network.emulateNetworkConditions` at about 1.5 Mbit/s and 150 ms), not on localhost. How to
compress in a Node server: stack-backend, `references/node.md`.

**Vite returns 403 for assets in a worktree.** A `node_modules` symlinked into a worktree resolves
to a real path outside the worktree root, and Vite's dev server refuses to serve files from it
("outside of Vite serving allow list"), such as font files. Browser checks then fail on console
errors that have nothing to do with the change. Install dependencies in the worktree from the lock
file instead (fanout); if it must stay a link, add the real `node_modules` path to
`server.fs.allow`. When a browser check fails only on 403s for assets, read the Vite log for that
message before debugging the change.

## Finishing a change

1. The validation above, for each app you changed.
2. A changelog line under Unreleased in that app's `CHANGELOG.md` (docsync: `changelog.py add`).
3. The feature's spec and tracker row; `check_docs.py --changed`.
