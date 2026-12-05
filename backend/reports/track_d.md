# Phase 12, Track D: wallet quality. Result: fails the gate (2026-12-05)

**Gate:** pre-registered 2026-12-05 15:37 UTC (`DECISIONS.md`, Phase 12).
The track must add at least +0.03 PR-AUC on the primary set, with the
paired bootstrap 95% interval above zero.

**Numbers:** `reports/track_d.json`, from `python -m scripts.phase12_track_d`.
Per-launch features, each with its `as_of_ts`: `reports/track_d_features.csv.gz`.
Code: `blocklens/model/wallet_quality.py`. Leakage tests:
`tests/test_wallet_quality.py`, 7 tests.

## What the track is

- **Early buyers:** wallets that received the token from a pool or router
  inside a swap transaction, from the launch block to launch + 5 minutes.
  This is v1's own buy rule. The swap log has no wallet column, so buyers
  come from token transfers.
- **Track record:** each buyer's earlier early-buyer positions, counting
  only launches whose 6-hour window ended before this launch. This is exact
  per launch, not the single-cutoff approximation the plan allowed.
- **Shrinkage:** rates are shrunk toward the population's as-of rate, K = 5.
- **Features (7):**
  - availability flag;
  - share of buyers with no history;
  - mean and max shrunk loss rate;
  - share of buyers whose shrunk loss rate is above 0.5;
  - mean shrunk return;
  - log mean number of prior positions.
- **Data:** 201,103 early-buyer positions, 62,411 wallets, 14,549 resolved
  outcomes.

## Result

| Model (fitted on 9,641 launches, 359 losses) | Primary set (3,054 launches; 78 losses) | Full test set (4,371; 1,273) |
|---|---:|---:|
| Baseline: the 23 v1 features | 0.509 | 0.952 |
| **+ Track D (registered)** | **0.377** | 0.943 |
| Track D alone | 0.073 | 0.610 |
| + no-history share and mean loss only (the plan's cut-rule variant; not gated) | 0.501 | 0.965 |

- **Gain on the primary set:** −0.132.
- **Paired bootstrap 95% interval:** −0.201 to −0.063.
- **Gate: fail.** Track D is kept out of `buyer-loss-v2`.

## Run 1 had a bug, corrected before this result

- **The bug:** run 1's window started at `launch_ts`. Since 16 Nov,
  `launch_ts` has sub-second precision, while stored block times are whole
  seconds. So the launch block's own trades fell outside the window.
- **The effect:**
  - 271 primary-set launches had no early buyers, against 36 in training;
  - the gain was −0.053, with an interval of −0.117 to +0.007.
- **The fix:** the window now starts at the launch block number, as v1
  does.
- **Record:** run 1 is kept in `reports/track_d_run1_window_bug.json`.
- **Gate result:** fail in both runs.

## Post hoc, descriptive only

### The features shift between periods

Mean of each feature:

| Feature | Training | Primary set |
|---|---:|---:|
| Share of buyers with no history | 0.245 | 0.127 |
| Log mean prior positions | 4.29 | 5.11 |

The live record starts on 19 Oct, so launches in the training period had
less history available. This is partly mechanical.

### The no-history relationship differs between periods

Buyer-loss rate, by the share of early buyers with no history:

| Share of buyers with no history | Training: launches | Training: loss rate | Primary set: launches | Primary set: loss rate |
|---|---:|---:|---:|---:|
| 0 to 0.25 | 6,564 | 1.7% | 2,471 | 0.9% |
| 0.25 to 0.5 | 510 | 29.6% | 172 | 2.9% |
| 0.5 to 0.75 | 547 | 10.2% | 185 | 9.2% |
| 0.75 to 1 | 1,984 | 2.0% | 217 | 15.2% |

- **Primary set:** the loss rate rises steadily with the share of buyers
  with no history.
- **Training set:** it peaks in the 0.25 to 0.5 band. The training set
  still contains the Phase 11 family (155 launches).
- This table was made after the result was seen. It is not a test.

## Post hoc: does Track D help when fitted inside the test period?

`reports/track_d_in_period.json`, from `python -m scripts.phase12_posthoc_d`.
Written after the gate failed. The gate result stands; this is a separate
diagnostic.

| Design (inside the test period, 16 to 23 Nov) | Evaluated on, without the family | v1's 23 features | + Track D | Gain (paired 95% interval) |
|---|---|---:|---:|---:|
| Time split: fit before 20 Nov (2,074 launches, 462 losses) | 1,478 launches, 45 losses | 0.744 | 0.707 | −0.038 (−0.094 to +0.010) |
| Five-fold cross-validation, stratified, seeded | 3,054 launches, 78 losses | 0.608 | 0.580 | −0.028 (−0.064 to +0.006) |

**Track D adds nothing over the v1 features, even when fitted inside the
period.** The no-history pattern in the table above is real within the
period, but the 23 v1 features already carry it. The v1 feature
`g_prior_tokens_mean` (the buyers' mean number of earlier tokens) is the
closest. That this feature is the reason was not tested.

So the failure is **redundancy**, not only a shift between periods.

**Ablation** (`reports/track_d_ablation.json`, from
`python -m scripts.phase12_ablation`): `g_prior_tokens_mean` was dropped
from v1, then Track D was added to the remaining 22 features.

| Design | Cost of dropping it | Track D gain over the 22 | 95% interval |
|---|---:|---:|---:|
| Gate split (3,054; 78) | −0.004 | −0.077 | −0.142 to −0.013 |
| In-period time split (1,478; 45) | −0.019 | −0.028 | −0.083 to +0.020 |
| In-period five-fold (3,054; 78) | −0.026 | −0.000 | −0.030 to +0.032 |

Track D still adds nothing. The redundancy is spread across several v1
features, not held by `g_prior_tokens_mean` alone. Which features carry it
was not identified.

## Approximations taken for time, and the proper version

- **Return:** the position's return is the token's price ratio from
  minute 5 to hour 6, capped at +1000%. It is not the wallet's own entry
  and exit. Proper version: use per-wallet fills.
- **Dropped:**
  - holding time;
  - the profitability trend;
  - the funding cluster (deployer-side history belongs to Track A).
- **History starts on 19 Oct.** Research-period swaps (Jan to Jul) carry no
  comparable outcome, so they were not used.

> **[Ours to write]** What the negative result means for wallet-quality
> signals.
