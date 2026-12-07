# Overnight run, 6 to 7 Dec 2026: morning summary

**Status:** all five items completed. Nothing reverted. The branch
`docs/bundle-evidence` is pushed and green. The export files are still
uncommitted. `buyer-loss-v1` is untouched.

## Read first: before presenting

1. **The live API is down, and the live log has stopped.**
   - Port 8000 refuses connections: checked about 19:50 UTC on 6 Dec, and
     again at the end of the run.
   - The last logged launch is 6 Dec 04:38 PKT (5 Dec 23:38 UTC).
   - So the app will show sample-mode banners, not live data.
   - I did not start it, per the standing rule. **Restart the API and the
     scorer before the presentation.**

2. **The RWA finding survives only in part** (item 2, re-tested on all
   101,634 logged launches).
   - **From about 25 Nov,** RWA's high share (about 20% of launches) is the
     template. Removing template-named launches drops it to about 7%.
   - **But from 13 to 25 Nov, RWA rose without the template too,** from
     about 8% to 16%.
     - Of the 471 of those launches that were scored, none are template.
     - They are fund and stock lookalikes ("National Oil Truts Fund", "Seal
       Fund", "United States Energy Fund").
   - **So "the RWA wave is one operation" is too strong.** A real RWA
     narrative rose first, and the template then made up most of it.
   - The resolved-only panel's flat template-free line came from its
     coverage weighting.
   - **On a slide, use `category_rwa_test_full_record`,** not the
     resolved-only panel.

3. **A quantum wave in December,** visible only on the full record.
   - Quantum names went from about 0.2% to 1.8% of launches in the first
     week of December: 478 launches, such as "Post-Quantum BIPS" and
     "Quantum Resistant Ledger".
   - 24 of the 45 that were scored are template launches.
   - Most are unresolved, so their loss rate is unknown. Do not pair it
     with the "Quantum 0 of 36" figure.

4. **Meme's and Majors' trends differ on the full record.**
   - Meme falls even without template names (about 10% to 5%). The
     resolved-only "dilution" reading is superseded.
   - Majors is uneven rather than a steady fall.

## Completed

| # | Item | Commit | What |
|---|---|---|---|
| | Disguise figure wording | `453b82f` | The figure says "A marker of the operation, not an independent risk signal". The 94.0% (n = 464) against 91.8% (n = 1,396) comparison is prominent. The deliberate-evasion line and the TDSU/USDT override are in the caption. 6.6× kept; 40× appears nowhere. |
| 1 | Names for all launches | data in `token_metadata`; reported in `3df8a64` | 101,634 logged launches, 101,525 complete, 70 partial, 39 failed. The fetch took 48 min. |
| 2 | Hype on the full record | `3df8a64` | `category_hype_full_record` and `category_rwa_test_full_record` (vector, greyscale proofs, n and captions on the figure). The resolved-only version is kept and labelled. `category_landscape.md` §4 says which is which. |
| 3 | Part D | `f1cea05` | `reports/two_models.md`: both models with their own claims on the registered window (7.7× against 22.5×, 1,601 launches, 57 losses). The sensitivity is beside it (3.1× against 21.7×, 24 losses, wide intervals). The 0.994 is labelled template-dominated. There is one sentence on v1's 5.7× and 7.7×, and dated disclosures. The stale boundary text in `live_model_c2.md` was corrected. |
| 4 | Part E | `8d6c560` | Detail below. |
| 5 | This summary | this commit | |

**Part E detail:**
- **Defence pack:**
  - a dated disclosure table at the top: 5.7× to 4.1× and 19.9× to 12.7×
    (corrected 2026-12-06); "about 4×" withdrawn (2026-12-07);
  - rows 15 to 18 added, both models on the C2 window;
  - the headline rewritten as the two claims;
  - the template description corrected to its 2.0e27 seed;
  - the research set is now "historical validation" rather than an
    apology;
  - coverage and night items, with the trigger (about 3 Jan 2027 if the
    host is always on from 8 Dec).
- **UI (Launches page):** the C2 figures with n, window and base rate, and
  the dated correction of the old 5.7× line.
- **Dataset section** (`honest_results.md` §3): 14,326 labelled live
  launches against 5,000 proposed, on a 6-hour label rather than 90-day,
  with the research set's 1,058 as historical validation. A dated update was
  added to the three matching promise-audit rows.
- **Dataset card:** the recovered-rows line was already there. The night
  trigger now carries its date.
- **Defence prep:** "why only this many tokens" updated.

## Skipped, and why

- **The LaTeX FYP-1 report (`report/chapters/*.tex`) was not edited.**
  - No LaTeX toolchain is installed, so I could not verify that the PDF
    builds, and editing it unverified risked breaking it.
  - The pack, the UI and the markdown report sections carry every change.
  - Needed in LaTeX: the night sentence with its trigger, the two-model
    claims, and the dataset numbers.
- **The promise-audit status labels:** decided 7 Dec. The three dataset
  rows are now "delivered with a changed definition", with the reason
  stated in each row, and the new status is defined in the legend.
- **LaTeX stays as it is for now** (decided 7 Dec). The list above of what
  it needs is kept for when the toolchain is installed.
- **The historical records** (DECISIONS, earlier model cards, the Phase 6
  card's "593 tokens") were not rewritten. "Trained on 593 tokens" is still
  true of v1. Those statements are now labelled historical validation where
  they appear in the pack.

## Tests and build at the end

- **Backend:** 202 passed, after every commit.
- **Frontend:** 40 passed; `tsc --noEmit` clean; `npm run build` succeeds.
- **Working tree:** clean except the two export files, which are left
  uncommitted as instructed.
