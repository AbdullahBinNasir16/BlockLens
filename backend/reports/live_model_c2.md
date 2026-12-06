# Phase 12b, C2: `buyer-loss-live-1`, v1's features on the live record (2026-12-05)

**Gate:** pre-registered 2026-12-05 18:56 UTC (`DECISIONS.md`, Phase 12b,
Part C), before any fit.

**Numbers:** `reports/live_model_c2.json`, from
`python -m scripts.phase12b_live_model`.

**What changes against frozen v1:** only the training data. The features
are the same 23, logged at minute 5; the learner is the same
(`phase5_model.boosting()`); the label is the same.

## Headline: the test set is now thousands of launches, not 57 tokens

| | Frozen v1's research test | `buyer-loss-live-1`'s test |
|---|---:|---:|
| Launches | 57 | **2,556** (1,601 without the template) |
| Buyer losses | 20 | **984** (57 without the template) |
| Labels | Research extraction | The resolver's exact `buyer_loss` |
| Window | 1 Mar to 17 Apr 2026 | 20 Nov 14:58 to 24 Nov 11:53 PKT (boundary 06:50 PKT; see "The boundary sits in a gap") |

**Primary window:** without the scam template, 1,601 launches, 57 losses,
base rate 3.56%.

## Result: the gate passes

| Model (all on the same 1,601 launches) | Trained on | PR-AUC | Lift |
|---|---|---:|---:|
| Frozen v1 | Research sample, Jan to Jul (593 tokens, 176 losses) | 0.273 | **7.7×** |
| **`buyer-loss-live-1`, the primary model** | Live, 19 Oct to 20 Nov (11,770 launches, 821 losses) | **0.801** | **22.5×** |
| Post-break only | Live, 2 to 20 Nov (4,246; 658) | 0.796 | 22.4× |
| Class-weighted (balanced) | as the primary model | 0.782 | 22.0× |

- **Gain over frozen v1:** +14.8× lift.
- **Paired bootstrap 95% interval of the PR-AUC difference:** +0.430 to
  +0.594.
- **Gate (≥ +2.0×, interval above zero): pass.**
- **Leak audit** (lift above 30× or gain above 20×): not triggered.

**On the full window** (2,556 launches, 984 losses, base rate 38.5%):
frozen v1 scores 0.868 (2.3×) and `buyer-loss-live-1` scores 0.994 (2.6×).
These figures are template-dominated and never lead.

**Sensitivity** (post hoc; mechanism family excluded; 1,568 launches, 24
losses, base rate 1.53%):
- frozen v1 3.1× [1.3, 9.1];
- `buyer-loss-live-1` 21.7× [11.0, 33.6].

Both models side by side, with their separate claims: `two_models.md`.

**Class weights do not help.** They score 22.0× against 22.5×.
Calibration is measured separately, in C4.

## Was v1 limited by data or by features?

**By data.** On the same launches, with the same features and learner, live
training data takes lift from 7.7× to 22.5×.

**Post hoc** (run after the result, not registered), splitting the live
training data at 2 Nov:

| Trained on | Launches | Losses | Lift on the primary window |
|---|---:|---:|---:|
| Pre-break only, 19 Oct to 1 Nov | 7,524 | 163 | 19.9× |
| Pre-break, subsampled to the post-break size | 4,246 | 92 | 21.1× |
| Post-break only, 2 to 20 Nov | 4,246 | 658 | 22.4× |

**What this shows:**
- Even live data from before the 2 Nov break and before the template takes
  v1 from 7.7× to about 20×.
- So the gain is mostly the change of source, from a 593-token curated
  research sample to the full live population. It is not recency.
- **It qualifies the Phase 12 decay figure.** There, 4-day training windows
  (about 1,600 launches) from before 2 Nov scored about 5× on 20 to
  23 Nov. Two weeks of pre-break data score about 20×. The "break" in that
  figure depended on the small windows; it is not a property of the
  pre-break data as a whole. The defence pack is corrected in Part E.

## The split

| | Train | Test (full) |
|---|---|---|
| Launches | 11,770 | 2,556 |
| Losses | 821 | 984 |
| Base rate | 7.0% | 38.5% |
| Template launches | 678 | 955 |
| Dates | 19 Oct 07:32 to 20 Nov 06:21 PKT | 20 Nov 14:58 to 24 Nov 11:53 PKT |
| Hours, 00 to 06 PKT | 6.4% | 6.1% |
| Hours, 06 to 12 PKT | 25.9% | 30.1% |
| Hours, 12 to 18 PKT | 31.0% | 29.4% |
| Hours, 18 to 24 PKT | 36.7% | 34.4% |

- **Train and test have the same hour mix,** so hour is not a confound
  between them.
- **Both are daytime-heavy** against the scoreable population (00 to 06 PKT
  is about 29.5% there; `coverage.md`).
- So the result describes the scored, mostly daytime launches. The test
  cannot use recovered night-time launches, because test labels must be
  exact.

## The boundary sits in a gap

- **Registered boundary:** 20 Nov 10:00 PKT. It was chosen inside an
  unbroken run of the scorer by the missed-launch log (08:01 to 13:56).
- **But in that run the scorer was catching up a backlog.** It scored
  156 launches from 08:01 to 14:55 *after* their 6-hour mark. They are
  untimely, so excluded.
- **So training in effect ends at 06:21 and the test starts at 14:58,** an
  8.6-hour gap.
  - The test sits further from training than registered, which is
    conservative.
  - Every training label was knowable before the first test launch.
- **Superseded on 2026-12-06 (leak audit, check 5).** The 10:00 boundary
  sat inside the 13.5-hour outage (06:50:46 to 20:18:50 PKT), and the
  "backlog" wording above was wrong: it was an outage. The boundary was
  moved to 06:50 PKT, the outage start, and C2 was rerun. The split and
  every number are identical (`leak_audit.md` §5).

## Still to come before C4

- **The recovered-rows variant:** training only, launched before the
  boundary, gated by a with-and-without comparison on this window. It
  waits for the recovery run.
- **Calibration** (C4).
