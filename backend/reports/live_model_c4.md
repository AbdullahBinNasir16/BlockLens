# Phase 12b, C4: calibration of `buyer-loss-live-1` (2026-12-06)

**Protocol:** as registered (`DECISIONS.md`, Phase 12b, Part C,
2026-12-05 18:56 UTC).

**Numbers:** `reports/live_model_c4.json`, from
`python -m scripts.phase12b_calibrate`.

**Figure:** `report/figures/generated/fig14_reliability.{pdf,svg}`; preview
in `reports/live_model_c4.png`.

## Method

1. **Fit:** the primary model (v1's 23 features, `boosting()`), trained on
   the training set without its last 72 hours. That is 9,929 launches with
   396 losses, up to 17 Nov 06:21 PKT.
2. **Calibration slice:** those last 72 hours, 1,841 launches with 425
   losses.
3. **Choice:** Platt against isotonic scaling, by 2-fold time-ordered
   cross-validation inside the slice, on Brier score.
   - Platt: 0.0434.
   - **Isotonic: 0.0410**, chosen.

   The isotonic map was then fitted on the whole slice.
4. **Judged** on the untouched test window, with exact labels.

## Result

| Test window | Version | Brier | Constant Brier | Mean predicted | Observed | ECE | PR-AUC |
|---|---|---:|---:|---:|---:|---:|---:|
| **Full** (2,556 launches; 984 losses) | Raw | 0.042 | 0.237 | 30.3% | 38.5% | 0.094 | 0.988 |
| | **Calibrated** | **0.024** | 0.237 | 36.1% | 38.5% | **0.033** | 0.986 |
| | Frozen v1 | 0.187 | 0.237 | 17.8% | 38.5% | 0.222 | 0.868 |
| **Without the template** (1,601; 57) | **Raw** | **0.0145** | 0.0343 | 4.5% | 3.6% | **0.016** | **0.748** |
| | Calibrated | 0.0153 | 0.0343 | 5.5% | 3.6% | 0.019 | 0.723 |
| | Frozen v1 | 0.0363 | 0.0343 | 8.4% | 3.6% | 0.061 | 0.273 |

### On the full window, calibration helps a great deal

- The raw model under-predicts its high-risk launches. Nearly everything it
  scores above about 0.4 is a loss. Those launches are mostly the
  template.
- Isotonic scaling cuts the Brier score from 0.042 to 0.024 and the ECE
  from 0.094 to 0.033. It costs almost no ranking (0.988 to 0.986).

### Without the template, the raw model is already calibrated

- Its mean is 4.5% against 3.6% observed, with an ECE of 0.016.
- Isotonic scaling makes it slightly worse: ECE 0.019, Brier 0.0153
  against 0.0145.
- Isotonic's flat steps also cost ranking: PR-AUC 0.748 to 0.723.

### Frozen v1 is worse than a constant here

Its Brier score (0.036) is above always predicting the base rate (0.034).
It is a usable ranking but not a probability. That matches what the
Launches page already says about it.

### The cost of holding out a calibration slice

The raw model here is trained without the last 72 hours, and scores PR-AUC
0.748 on the primary window, against 0.801 for C2's model trained on all of
it. The most recent three days are worth about 0.05 PR-AUC.

## What this means for the product

- **The UI shows probabilities on every scored launch,** template included.
  On that population, the calibrated model's probabilities are about right
  (ECE 0.033), and frozen v1's are not (0.222).
- **On the non-template launches the calibrator gives back a little.**
  Whether to calibrate depends on which population the displayed number has
  to be honest for.

> **[Decision needed]** If `buyer-loss-live-1` is ever served: calibrated
> (better on the whole feed) or raw (better on non-template launches and
> on ranking). Not part of this phase.

## Recovered rows: interim, final run pending

- **The interim run used 1,979 recovered rows** launched before the
  boundary: 1,976 with the pool-price label and 3 exact.
- **They lower PR-AUC on the primary window by 0.035,** with an interval of
  −0.065 to −0.010. So, by the registered rule, they are dropped
  (`reports/recovered_gate.json`).
- **They raise the night share of training** (00:00 to 06:00 PKT) from 6.4%
  to 15.5%.
- **The test window is itself 94% daytime,** so it cannot reward better
  night coverage. It measures only whether the extra rows, and their
  noisier labels, help on mostly daytime launches.
- **The final run follows** when the recovery (about 4,100 launches left)
  and the exact resolution of 200 recovered rows finish. The exact rows
  measure the proxy's noise directly.
