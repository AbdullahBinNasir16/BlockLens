# Overnight run, 6 to 7 Dec 2026: morning summary

**Status:** partial. Item 2 is waiting for the name fetch to finish. This
file is updated when it completes.

## Read first: before presenting

1. **The live API is down, and the live log has stopped.**
   - The API on port 8000 refuses connections (checked about 19:50 UTC,
     6 Dec).
   - The last logged launch in `live_prediction` is 6 Dec 04:38 PKT (5 Dec
     23:38 UTC).
   - So the app will show its sample-mode banners, not live data.
   - I did not start it, per the standing rule. **Restart the API and the
     scorer before the presentation.** Every hour it is down is also an hour
     of missed launches.

## Completed

| Item | Commit | What |
|---|---|---|
| Disguise figure wording | `453b82f` | The figure now says, in those words, "A marker of the operation, not an independent risk signal". The 94.0% against 91.8% comparison is prominent. The deliberate-evasion line and the right-to-left override example are in the caption. 6.6× kept; 40× appears nowhere. |
| 3. Part D | `f1cea05` | `reports/two_models.md`: both models with their own claims on the registered window, in lift (7.7× against 22.5×); the sensitivity beside it (3.1× against 21.7×, 24 losses); dated disclosures. `live_model_c2.md`'s stale 10:00 boundary text corrected. |
| 4. Part E | `8d6c560` | See below. |

**Part E covered:**
- **Defence pack disclosures,** dated, at the top: 5.7× to 4.1×, 19.9× to
  12.7×, and "about 4×" withdrawn. Rows 15 to 18 add both models on the C2
  window. The headline is now the two claims.
- **The template's description** corrected to its 2.0e27 seed.
- **The research-set caveat** rewritten as historical validation.
- **Night trigger** with its date, added to the pack and the dataset card.
- **The Launches page** now shows the C2 figures with n and window, plus the
  dated correction.
- **The dataset section** (`honest_results.md` §3) states where we landed:
  14,326 live launches labelled against 5,000 proposed, on a 6-hour label.
- **Promise-audit cells** given a dated update. Their status labels were
  left for you.
- **The defence-prep answer** to "why only this many tokens" updated.

## Skipped, and why

- **The LaTeX FYP-1 report (`report/chapters/*.tex`) was not edited.** No
  LaTeX toolchain is installed, so I could not check that the PDF still
  builds. The pack and the markdown report sections carry the changes.
- **The promise-audit statuses** ("partially delivered" for the 5,000
  launches) are unchanged. Whether 14,326 launches on a 6-hour label count
  as delivered is a judgement.

## Tests and build at the last commit

- Backend: 202 passed.
- Frontend: 40 passed; `tsc --noEmit` clean; `npm run build` succeeds.
