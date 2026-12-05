# Examiner walk (2026-12-05)

**Method:** `e2e/examiner_walk.mjs`, run against the production build
(`vite preview`) with the live API.
- Every screen was visited twice. First with the API up; then, mid-session,
  with every `/api` request blocked in the browser, which simulates the API
  going down. The API process itself was left running.
- Typed an address the system has never seen into New Investigation, and
  opened an invalid address.
- Read each screen's text and screenshots, looking for sample data
  presented as live and for metrics shown without an n.
- Output: `test-results/examiner_walk/`. No page errors were logged.

**Severity:**
- **High:** an examiner would be misled about real results.
- **Medium:** a visible contradiction about whether data is real.
- **Low:** understated, unclear or inconsistent, but not false.
- **Cosmetic.**

## Fixed

| # | Severity | Finding | Fix |
|---|---|---|---|
| 1 | High | The Launches page showed "Forward PR-AUC 0.51" with no set or n. It is the frozen model on the whole live record, with the scam template included. Its value sits next to the refit's 0.509, and the pack's headline 0.145 appeared nowhere. | Relabelled "Frozen model, live PR-AUC". It now shows n = 14,165 launches and 1,696 losses, the set (all since 19 Oct, template included), the 12% base rate and 4.2× random. A line beneath gives the fixed evaluation: 0.145 on n = 3,054 launches with 78 losses, 5.7× random, with its source. The pack lists the app figure as row 14. |
| 2 | Medium | The model card's 0.83 and 0.80 were not marked as research-sample figures, and the 57-token set was not flagged as small. | Marked "Before going live, research sample (small sets; the live record below is the real test)". Each figure shows its n, and the n = 57 line says "too few to claim much". |
| 3 | Medium | In sample mode, the Launches, Paper Agent and Model Health eyebrows still read "· Live", contradicting the amber SAMPLE DATA badge beneath them. | The eyebrow reads "Sample snapshot, not live" whenever the page shows the snapshot. |
| 4 | Medium | The landing footer said "Prototype · Front-end only · Data is illustrative". The same page shows live scorer figures from the API. | Now reads: "Live figures come from the BlockLens API; the illustrations on this page are not data." |
| 5 | Low | The Paper Agent's agent-minus-control interval had no n. | Adds "n = 6,261 agent vs 14,180 control trades". |
| 6 | Low | The explanation panel's "base X%" did not say which base rate. | Now "from the training base rate X%". |

## Checked and holding

- **An unseen contract address,** typed or opened by URL, gives "Not
  researched".
  - No sample section is shown under its name.
  - Market data says "no trading pair found on Base".
  - The model risk is marked "outside the model's scope" rather than
    inventing a score.
- **An invalid address** gives "That is not a contract address".
- **With the API down mid-session:**
  - Launches, Trending, Paper Agent and Model Health fall back to the
    3 Nov snapshot. Each shows the amber SAMPLE DATA badge, a banner
    saying nothing is live, and "API unreachable".
  - Token pages show "No data, the API is not reachable" and never a
    sample score.
  - Watchlist and History say the API is not answering.
  - No screen goes blank.
- **The Sibyl research profile** marks every hand-built section SAMPLE
  DATA, "illustrative, not findings".

## Listed, not fixed

| # | Severity | Finding |
|---|---|---|
| 7 | Low | "Logged" differs between pages: 100,923 on Model Health, 85,649 on Launches. Launches leaves out 14,516 block-time predictions, but says so in a note lower on the page, not beside the number. |
| 8 | Low | With the API down, Watchlist shows "0 tokens" above "The BlockLens API is not answering". It cannot know the count. |
| 9 | Low | The sidebar's Recent and History lists hold addresses left by earlier test runs (0x1111…1111, 0x4444…4444). This walk added entries for 0x9e1a…e2f1 and "not-an-address" to the API's history store. Deleting them is the team's call. |
| 10 | Low | The Screener legend says "sample values in this build" while the page is live. In live mode the unsupported filters are disabled instead, so the note understates rather than overstates. |
| 11 | Cosmetic | The same address can appear twice in Recent. |
| 12 | Cosmetic | The invalid-address page still prints "Everything below is live, fetched just now" above the validation message. |

## Not covered

- Stopping the real API process; the outage was simulated in the browser.
- Phone widths.
- The server-sent event stream beyond page loads.
- Whether third-party figures (DexScreener, GoPlus) are accurate.
