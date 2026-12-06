# Phase 12b: leak audit of the C2 result (2026-12-06)

**Why:** the registered rule audits any gain above +0.15 PR-AUC before it is
reported. C2's gain on the primary window is **+0.528**.

**Numbers:** `reports/leak_audit.json`, from
`python -m scripts.phase12b_leak_audit`. The sensitivity numbers are in
`reports/same_window.json`, from `python -m scripts.phase12b_same_window`.

**Rows audited:** exactly C2's: 11,770 training, 2,556 test, of which 1,601
are in the primary window.

## Verdict

**No train/test leak.** All six checks pass.

**But the audit found something else.** The primary window, registered as
"template excluded", is not template-free.
- 32 of its 57 losses are a drifted variant of the template, which the
  registered tag misses.
- **In lift, the new model is unaffected and frozen v1 is not.**
  - Without the variant, `buyer-loss-live-1` goes from 22.5× to 23.2×,
    and frozen v1 from 7.7× to 4.0×.
  - On the registered mechanism definition, 21.7× against 3.1×.
- The PR-AUC falls only because the base rate falls by more than half.

See §7, and the mechanism definition and its sensitivity analysis in
`family_v2.md`.

## 1. No overlap: pass

- No shared tokens and no shared pools.
- The creation blocks do not overlap: the last training launch is at
  block 59,736,717, and the first test launch at 59,891,802.

## 2. Features from minute 5 or earlier: pass

- **Structural guarantee.** Features are written once, at scoring time:
  `resolver.record` inserts with `on conflict do nothing`, and the resolver
  never touches them.
  - All 2,556 test rows were recorded before their label was resolved.
  - 45 rows were inserted up to 37 minutes after scoring, still within the
    6-hour rule on `scored_at` and still before the label.
- **Window assertion re-run on test rows.** Features for 150 seeded test
  launches were recomputed now, through the same `token_row`, which bounds
  every query by the token's own cutoff block.
- **Trade counts differ for 9 of the 150,** and graph features for more.
  The store has grown since scoring, mostly through later backfills of
  earlier blocks. That changes which addresses count as infrastructure, and
  the history of other wallets.
- **This is not a read past the cutoff:**
  - 4 of the 9 tokens have no swap after their cutoff anywhere in the
    store, yet still differ. There was nothing later to read.
  - For 4 of the 9, treating as wallets the addresses that are
    infrastructure only now reproduces the logged values exactly.
- **A known property, not a leak.** The scorer's address context (the
  infrastructure list) is built from the store at scoring time. That store
  can include other tokens' transfers from after this token's cutoff. The
  context carries no label information, applies equally to training and
  test, and is how the product behaves when serving.

**The reproducibility defect, and its fix** (`reports/recompute_check.json`,
`REPRODUCE.md`):
- The current store cannot reproduce the logged features exactly. The
  scorer's hourly context was never versioned, and graph history has grown
  since.

  | Context | Own-window feature differs | Any feature differs |
  |---|---:|---:|
  | Today's store | 9 of 150 | 84 of 150 |
  | Rebuilt as of each scoring hour | 2 of 150 | 136 of 150 |

  `g_prior_tokens_mean` differs on 84 of the 150 in both.
- **Every model result reads the logged features,** so all of them
  reproduce exactly from `live_prediction.features` or the export.
- **The infrastructure list is now versioned and can be pinned**
  (`write_infra_snapshot`, and `Context(infra_snapshot=...)`). Today's
  version, `04de672a5fc8`, is pinned for any Phase 12b recomputation.
- **Recording the version on each live row** would change the live scorer,
  and is left as a decision.

## 3. No recovered rows: pass

- No training or test token is in `recovered_launch` (10,329 rows).
- The training count is C2's 11,770, read from `live_prediction` only.

## 4. Labels from the resolver only: pass

- Every test label has `resolved_6h_at` and `price_6h_vs_cutoff` set.
- Every `buyer_loss` equals ratio ≤ 0.5.
- None were resolved after the registered cutoff.
- No feature name refers to an outcome, and frozen v1's score is not a
  feature.
- **One flag:** price drift by minute 5 alone scores PR-AUC 0.536 on the
  primary window. Before the test window it was much weaker: 2.5× lift in
  October, 7.7× in the week of 16 Nov. Tracing that led to §7.

## 5. Boundary and outages: pass

- **The registered boundary** (20 Nov 10:00 PKT) sat inside a 13.5-hour
  scorer outage, from 06:50 to 20:18 PKT. My earlier write-up called this
  "a backlog". That was wrong: it was an outage.
- **The fix:** the boundary was moved to 06:50 PKT, before the outage
  begins, and C2 was re-run.
  - The split is identical, row for row.
  - Every C2 number is identical (`live_model_c2.json`).
- **The check now tests the moved boundary directly:** it is not inside any
  scorer gap, and its split equals the registered one.
- **One downstream change:** 5 recovered rows that fall inside the outage
  no longer count as before the boundary. The recovered-rows result is
  −0.009 (interval −0.037 to +0.020), still not used.

## 6. Nothing written after the test began: pass

- The last training feature row was recorded at 06:52 PKT.
- The last training label's 6-hour window closed at 12:22 PKT.
- The first test launch is at 14:59 PKT.
- Training labels were looked up later. Each is a fact about a window that
  had already closed.
- The hyperparameters are v1's; nothing was tuned on the test window.

## 7. The finding: a template variant in the "template-excluded" window

- **The registered tag** is Uniswap v4 with a reserve at minute 5 of 1.49e27
  to 1.50e27.
- **Variant:** 32 primary-window launches have reserves of 1.4845e27 to
  1.4869e27, just under the band.
  - **All 32 are losses.**
  - None of the 1,544 safe primary launches has a reserve anywhere in
    1.47e27 to 1.51e27.
  - They share the template's signature: about 12,000× price drift by
    minute 5, three buyers, and a 6-hour price near zero.
- **When it appears:** 19 in the week of 16 Nov and 57 in the week of
  23 Nov. Before that, 5 in all.

**Sensitivity:** the same window without the variant (post hoc), with
`buyer-loss-live-1` as fitted in C2:

| Primary window | Launches | Losses | Base rate | Frozen v1 | `buyer-loss-live-1` | Difference (95% interval) |
|---|---:|---:|---:|---:|---:|---:|
| As registered | 1,601 | 57 | 3.56% | 0.273 (7.7×) | 0.801 (22.5×) | +0.528 [+0.430, +0.594] |
| Without the variant | 1,569 | 25 | 1.59% | 0.064 (4.0×) | 0.370 (23.2×) | +0.306 [+0.149, +0.445] |

**Reading, in lift (the project's rule for different base rates):**
- `buyer-loss-live-1` is unchanged: 22.5× against 23.2×. The registered
  value sits inside the cleaned window's lift interval of 12.3× to 34.8×.
- Frozen v1 roughly halves, 7.7× to 4.0×. It was leaning on the variant;
  the new model is not.
- The PR-AUC falls (0.801 to 0.370) because the base rate falls by more
  than half, from 3.56% to 1.59%. Neither PR-AUC is quoted without its base
  rate and n.
- **Caveat:** 25 losses make the cleaned interval wide.
- **The gate still passes** on the cleaned window. The PR-AUC difference
  (+0.306) is still above the +0.15 audit threshold, so this audit covers
  it too.
- **The mechanism definition** (registered later, `family_v2.md`) gives the
  same picture: 21.7× against 3.1×, on 1,568 launches and 24 losses.

**Other figures it reaches:**
- **Phase 12 dominance window** (16 to 23 Nov, template excluded): 26 of 78
  losses are the variant. On the mechanism definition, frozen v1's 5.7×
  becomes 4.1×, and the refit's 19.9× becomes 12.7× (`family_v2.md` §2).
- **The day-and-night table:** 2 of the 4 night losses, and 8 of the 9
  losses in 12:00 to 18:00, are the variant. With it removed, no block
  has enough losses for a comparison (`family_v2.md` §4).
- **C4's "without the template" calibration numbers** used the same tag.
  On the mechanism definition, the conclusion is unchanged
  (`family_v2.md` §3).
