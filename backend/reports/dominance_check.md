# Phase 12, Block 1: dominance check (2026-12-05)

**Question:** how much of the model does launch type alone carry?

**Numbers:** `reports/dominance_check.json`, from
`python -m scripts.phase12_dominance`.
- Learner: `phase5_model.boosting()`, the same as v1.
- Target: buyer loss, i.e. a buy at minute 5 is worth half or less six hours
  later.
- Metric: PR-AUC.
- Launch type is the v1 feature `r_mint_in_window`: launchpad = 1,
  self-deployed = 0. The live scorer sets `launch_type` from the same
  feature.

## 1. Research data, out of time: the split behind the 0.80

- **Train:** research launches before 1 Mar 2026, 375 tokens, 139 losses.
- **Test:** the random cohort from 1 Mar to 17 Apr 2026, with training
  families excluded. 57 tokens, 20 losses, base rate 0.351.

| Model | PR-AUC |
|---|---:|
| All 23 features | **0.796** |
| Launch type alone | **0.351** |
| 22 features without launch type | 0.796 |

The test set has 56 launchpad tokens and 1 self-deployed token. That one
token is not a loss.

## 2. Live record

- **Train:** valid, timely, resolved live launches before the block-time fix
  (16 Nov 06:30 UTC). 9,641 launches, 359 losses.
- **Test:** the same from the fix on, resolved by 5 Dec 15:00 UTC.
  4,371 launches, 1,273 losses, base rate 0.291.
- **Features:** the 23 v1 features as logged at minute 5.
- **Models:** refitted on the live training set. The frozen v1 risk is shown
  for reference.

| Model | PR-AUC |
|---|---:|
| Frozen v1 risk | 0.771 |
| Refit, all 23 features | **0.952** |
| Refit, launch type alone | **0.444** |
| Refit, 22 features without launch type | 0.939 |

**Test set by launch type:**

| Launch type | Launches | Losses |
|---|---:|---:|
| Launchpad | 2,854 | 1,269 |
| Self-deployed | 1,517 | 4 |

### Post hoc: by the Phase 11 scam family

The family is tagged by the rule in `phase11_posthoc.FAMILY_SQL`. It has
155 launches in the training set.

| Part of test set | Launches | Losses | Base rate | Frozen v1 | Refit 23 | Launch type alone | Refit 22 without launch type |
|---|---:|---:|---:|---:|---:|---:|---:|
| The family | 1,317 | 1,195 | 0.907 | 0.986 | 0.975 | 0.907 | 0.974 |
| Without the family | 3,054 | 78 | 0.026 | 0.145 | **0.509** | **0.047** | 0.456 |
