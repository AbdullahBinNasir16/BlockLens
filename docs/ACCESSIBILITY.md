# Accessibility audit (Form 10, action A16)

**Date:** 7 December 2026.
**Tool:** axe-core 4.13.0 through `@axe-core/playwright` 4.13.0, driven by
Playwright 1.64.1 in Chromium (Chrome for Testing 156).
**Standard:** WCAG 2.1 level AA, as far as axe's automated rules reach it:
the rules tagged `wcag2a`, `wcag2aa`, `wcag21a` and `wcag21aa`. axe's
`best-practice` rules (landmarks, heading order) were run as a second pass
and are reported apart from the WCAG count.

## What was audited

The production bundle (`npm run build`, then `vite preview`), not the dev
server. Each screen was audited in three data states:

- **Live:** `/api` forwarded to a running API with real data.
- **API unreachable:** every `/api` request aborted in the browser, so each
  screen falls back to its dated sample under the "Sample data" badge.
- **Empty store** (after the fixes only, 1280 × 720): the live responses
  with every list emptied, to stand in for CI's freshly migrated database.

19 screen states: the landing page; New Investigation; Investigating
(mid-run); the three case studies (Nockchain, Sibyl, Dot); the token page
for a tracked launch and for an unknown address; Trending; Fresh Launches;
Fresh Launches with the "why" drawer open; the Screener idle, with results,
and with the wallet drawer open; Model Health; Paper Agent; Watchlist (two
rows in the live state); History; and the narrow-screen navigation drawer
at 390 px.

Viewports: 1440 × 900 and 1280 × 720 (Playwright's default, where wide
tables start to scroll sideways). After the fixes also 1024 × 768.

## Results

Counts are elements that failed (axe "nodes"), summed over the 19 screen
states. The same element failing on two screens counts twice.

| Rule (axe id) | Impact | Live, 1440 | API down, 1440 | Live, 1280 | API down, 1280 | After |
|---|---|---:|---:|---:|---:|---:|
| `color-contrast` | serious | 384 | 358 | 322 | 303 | 0 |
| `scrollable-region-focusable` | serious | 2 | 2 | 4 | 4 | 0 |
| `aria-prohibited-attr` | serious | 3 | 3 | 3 | 3 | 0 |
| **Total** | | **389** | **363** | **329** | **310** | **0** |

Before the fixes, 18 of the 19 screen states failed. Only the landing page
passed. After the fixes, axe found no WCAG violations of any impact
(critical, serious, moderate or minor) in any of these runs, 19 screen
states each:

- the final build: live and API down at 1280 × 720, live at 1024 × 768,
  and the empty store at 1280 × 720;
- the build just before the last change: live and API down at 1440 × 900.
  The last change only wrapped the tables in a focusable region.

Best-practice pass (live, 1440 × 900). The "After" pass ran before the
last fix. That fix gave the token page's pools table its hidden
"Actions" header, and the pass was not re-run after it.

| Rule (axe id) | Impact | Before | After |
|---|---|---:|---:|
| `region` (content outside any landmark, landing page) | moderate | 31 | 0 |
| `empty-table-header` | minor | 6 | 1 (since fixed, not re-run) |
| `landmark-unique` (unnamed `nav` / `aside`) | moderate | 5 | 0 |
| `aria-dialog-name` (drawers had no name) | serious | 2 | 0 |
| `landmark-one-main` (landing page had no `main`) | moderate | 1 | 0 |
| `page-has-heading-one` (Investigating) | moderate | 1 | 0 |
| `heading-order` (wallet drawer: `h3` straight after `h1`) | moderate | 1 | 0 |
| `image-redundant-alt` (chain logo repeating its name) | minor | 1 | 0 |

## What was fixed

**Colour contrast.** Five colours fell short of 4.5:1 for text. Each was
darkened only as far as needed to pass on every surface it sits on
(`src/styles/global.css`):

| Colour | Before | After | Worst surface | Ratio before → after |
|---|---|---|---|---|
| `--ink-4`, secondary text | `#9a9891` | `#716e67` | `--paper-sunken` | 2.55 → 4.51 |
| `--ink-5` used as text (row numbers, pending checklist steps, section numbers, placeholders) | `#bfbcb3` | now `--ink-4` | `--paper` | 1.80 → 4.83 |
| `--warn`, the amber of "Sample data" | `#a8790e` | `#8d650c` | `--warn-soft` | 3.35 → 4.54 |
| `--pos`, the green of "Live" | `#1a7f4b` | `#197a48` | `--pos-soft` | 4.25 → 4.55 |
| Reason text in the provenance chip (90 % opacity) | blended | full opacity | `--warn-soft` | 2.91 → 4.54 |

The old light grey is kept as `--ink-4-soft` for hairlines, dashed
borders, status dots and fills, so the "paper and hairlines" look holds.
Screenshots of Fresh Launches, its drawer and the landing page were
compared before and after: the only visible change is slightly darker
small text and a deeper amber.

**Names and roles.**
- The screener's "derived" ring had `aria-label` on a bare `span`. The ring
  and the logo are now `role="img"`.
- Chain logos sit beside the chain's name, so they have empty `alt`.
- Inline icons are `aria-hidden`. Icon-only links and buttons are named,
  for example "CKB on DexScreener (opens in a new tab)". The watchlist's
  star button reads "Remove (token) from watchlist".
- Filter chips announce their state (`aria-pressed`). Trending's sortable
  columns carry `aria-sort`. The case study's section index marks the
  current section (`aria-current`).
- The "Select chain" label that pointed at no control is now the name of a
  group.

**Keyboard access.**
- Rows in Fresh Launches, Trending, Paper Agent, Watchlist and the screener
  results were opened by clicking the `<tr>`, which a keyboard cannot
  reach. Each row now ends in a real "Open" link (a button for the wallet
  drawer). It appears on hover as before, and also when it has focus. A
  mouse can still click anywhere on the row.
- The page's scroll container (`main`), the drawer body, and every table
  that scrolls sideways (`TableWrap`, a named region) take focus. A
  keyboard can then scroll them even when they hold no link.
- A "Skip to content" link is the first Tab stop in the workspace.

**Dialogs.** The "why" drawer and the wallet drawer are named dialogs, and
their titles are `h2`. Focus moves in on open and stays inside while you
press Tab or Shift+Tab. Escape closes the drawer (it already did) and focus
goes back to the control that opened it. The narrow-screen navigation drawer
now does the same: before, it had no Escape and no focus handling. Its menu
button reports `aria-expanded`.

**Landmarks and headings.**
- The landing page's content sits in `main`.
- The landmarks are named: "Site" and "Workspace" for the two `nav`s, and
  "Workspace sidebar" for the sidebar.
- The Investigating screen's title is an `h1`, styled exactly as before.
- Empty action-column headers carry the hidden text "Actions".

**Visible focus.** The global focus ring was already there. The big
contract-address field on New Investigation removed its outline and never
changed on focus. Its underline now thickens when it has focus.

**Kept fixed.** `e2e/a11y.spec.ts` runs in the existing CI e2e job. It
checks each main route with the API as CI has it, and five screens plus
both drawers with the API cut off. It fails on any violation of serious
or critical impact. It also checks four keyboard behaviours:
- the "why" drawer opens with Enter, closes with Escape, and returns focus;
- a screener row opens the wallet drawer from the keyboard;
- a launch row's link is reachable and works;
- the narrow-screen navigation closes with Escape.

## Keyboard walk (Playwright, Chromium, 7 Dec 2026)

Driven by key presses only, against the fixed build with live data at
1440 × 900:

- **Focus order and rings.** 30 Tab presses on each of New Investigation,
  Fresh Launches, Trending, Screener, Paper Agent, Watchlist, History, the
  Nockchain case study and the token page, and 20 on the landing page.
  Every stop was on screen and showed the focus ring, except the landing
  page's contract field. Its focus shows only as its underline darkening,
  a colour change.
- **Order.** The order is skip link, sidebar, then the page, top to
  bottom. A scrolling table's region is one stop before its rows.
- **Skip link.** Enter on "Skip to content" moves focus to `main`.
  PageDown and Space then scroll Model Health, a page with no controls.
- **Why drawer.** On Fresh Launches, Enter on a row's "why" button opens
  the drawer, named "Why this score" plus the token, with focus inside.
  12 Tabs stayed inside, and so did focus after 4 Shift+Tabs. Escape
  closed it and focus returned to the same "why" button.
- **Row link.** Focusing a row's "Open" link makes it visible (opacity 1),
  and Enter opens that token's page.
- **Screener.** Added a suggested contract, searched, and opened a result's
  wallet drawer with Enter. Tabs stayed inside, and Escape closed it,
  returning focus to that row's "Open". In the bubbles view, Enter on a
  bubble opens the same drawer.
- **Narrow screen (390 px).** Enter on the menu button opens the
  navigation with focus inside. 20 Tabs stayed inside. Escape closed it
  and focus returned to the menu button.

## What this does not prove

- **No screen reader was used.** Names, roles and states were checked by
  axe and by reading the code, not by listening with NVDA, JAWS or
  VoiceOver. Live announcements (the "just scored" toasts, the sample
  banners) were not heard.
- **Automated rules catch only part of WCAG.** A pass here means that axe
  found nothing, not that the product conforms to WCAG 2.1 AA.
- **Text axe could not measure.** axe left many contrast checks as "needs
  review": thousands of elements per run. Most are text below the fold,
  clipped by the scrolling `main`; the rest is text over images, the
  landing illustration and charts. Those elements were not measured. The
  colour fixes change the shared tokens, so they apply below the fold too,
  but no tool confirmed it there.
- **Mouse-only highlights.** Some charts and lists show details only on
  mouse hover:
  - on the case studies: the on-chain area chart, the buy/sell columns,
    the GitHub heatmap, the holder-size list and the overview's parameter
    list;
  - on the landing page: the dimension wheel.

  These were not made keyboard-operable. The risk spectrum already was.
- **Not tested:**
  - non-text contrast (WCAG 1.4.11, 3:1 for borders, chart lines and
    focus rings), which axe does not test; the hairline borders were kept;
  - reflow at 400 % zoom, text spacing, and target size;
  - motion beyond the existing `prefers-reduced-motion` rule;
  - any browser other than Chromium.
- **CI's own data state.** CI's state (API up, freshly migrated empty
  store) was not reproduced on this machine. It was emulated by emptying
  the lists in live responses. The first real run of that state is the CI
  e2e job.

## Run it

```sh
npm run build
npx playwright test e2e/a11y.spec.ts
```

The first block uses whatever API answers on 127.0.0.1:8000. The second
block cuts the API off, so it needs none.
