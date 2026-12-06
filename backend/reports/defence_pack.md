# BlockLens defence pack (FYP-1 evaluation, drafted 2026-12-05; corrections dated 2026-12-06 and 2026-12-07 below)

**Spine:** we built a working system, and we tested our own claims hard
enough to disprove two of them:
- that one feature carries the model;
- that a new feature family would improve it.

The discipline is the result.

Sources for every number are in the last column of each table. All live
numbers use the frozen test set: rows resolved by 5 Dec 2026 15:00 UTC.

## Corrections since this pack was drafted (disclosures)

These change figures we submitted. They are stated here first, with their
dates, rather than edited in quietly. Full detail: `two_models.md`.

| Corrected on | Figure as drafted (2026-12-05) | Now | Why |
|---|---|---|---|
| 2026-12-06 | Frozen v1, **5.7×** [3.6, 8.6] on the Phase 12 primary set (3,054; 78). Row 3 and the headline. | **4.1×** [1.3, 8.1] (3,027; 51) | The leak audit (2026-12-06) found a variant of the scam template, seeded the same way, with a reserve just under the band we used to tag it. Excluding the template by its seed (2.0e27 tokens, registered 2026-12-06 11:45 UTC) removes it. |
| 2026-12-06 | Refit on live data, **19.9×** [15.5, 24.3] (3,054; 78). Rows 4 and 12, and §5. | **12.7×** [7.4, 20.8] (3,027; 51) | The same variant. This refit was trained before 16 Nov, when the variant barely existed, and it leaned on it. |
| 2026-12-07 | "A market break that cost **about 4×** in lift" (§4, §5, §6) | Withdrawn. The break depended on 4-day training windows. | Two weeks of live data from before the break score about 20× on the same test, against about 5× for the 4-day windows (`live_model_c2.md`, post hoc). |

The table and sections below keep the drafted figures where they were
reported, each marked with its correction.

**Since drafting, both models have been compared on one registered window**
(C2, 20 to 24 Nov):

| Window | Launches | Losses | Base rate | Frozen v1 | `buyer-loss-live-1` |
|---|---:|---:|---:|---:|---:|
| Primary: registered template band excluded | 1,601 | 57 | 3.56% | **7.7×** [5.4, 11.0] | **22.5×** [19.7, 24.9] |
| Sensitivity: template excluded by its seed (post hoc) | 1,568 | 24 | 1.53% | 3.1× [1.3, 9.1] | 21.7× [11.0, 33.6] |

- On the same launches, `buyer-loss-live-1` holds its lift and frozen v1's
  falls by more than half.
- The sensitivity window has only 24 losses, so its intervals are wide.
- **Frozen v1 on two windows:** it scores 5.7× on the Phase 12 window and
  7.7× on the C2 window. The same frozen model scores differently on
  different windows because the base rate and the mix of launches differ.
  That is why every figure carries its window and n.

---

## 1. The number table

**The live test set:**
- Base Uniswap V3 and V4 launches, scored at minute 5.
- Valid and timely.
- Launched 16 to 23 Nov 2026, after the block-time fix.
- Outcome: **buyer loss**, i.e. a buy at minute 5 is worth half or less
  after six hours.

**The primary set** is the live test set without the scam family (§3,
caveat 2).

| # | What | Test set (n launches; n losses) | Trained on | PR-AUC | vs random | Source |
|---|---|---|---|---:|---:|---|
| 1 | Random ranking (= base rate) | Primary (3,054; 78) | n/a | 0.026 | 1× | `dominance_check.json` |
| 2 | Launch type alone, refit | Primary (3,054; 78) | Live, 19 Oct to 16 Nov (9,641; 359) | 0.047 | 1.8× | same |
| 3 | **Frozen v1, as served since 19 Oct** | Primary (3,054; 78) | Research sample, Jan to Jul (593; 176), historical validation | **0.145** | **5.7×**; disclosed 2026-12-06 as **4.1×** (3,027; 51) | same; `family_v2.json` |
| 4 | Same 23 features, refit | Primary (3,054; 78) | Live, 19 Oct to 16 Nov (9,641; 359) | 0.509 | 19.9×; disclosed 2026-12-06 as **12.7×** (3,027; 51) | same; `family_v2.json` |
| 5 | Refit without launch type (22 features) | Primary (3,054; 78) | same as 4 | 0.456 | 17.9× | same |
| 6 | Frozen v1 | Full live test (4,371; 1,273) | Research sample (593; 176) | 0.771 | 2.6× (base 0.291) | same |
| 7 | Refit, 23 features | Full live test (4,371; 1,273) | Live (9,641; 359) | 0.952 | 3.3× | same |
| 8 | Frozen v1 | The family only (1,317; 1,195) | Research sample | 0.986 | 1.09× (base 0.907) | same |
| 9 | v1 refit, research split | Research, 1 Mar to 17 Apr (**57; 20**) | Research before 1 Mar (375; 139) | 0.796 | 2.3× (base 0.351) | same |
| 10 | Launch type alone, research split | Research (**57; 20**) | same as 9 | 0.351 | 1.0× | same |
| 11 | Refit + Track D (gate) | Primary (3,054; 78) | Live (9,641; 359) | 0.377 | 14.8× | `track_d.json` |
| 12 | v1 features, fitted 16 to 19 Nov (post hoc) | Primary, 20 to 23 Nov (1,478; 45) | Live (2,074; 462) | 0.744 | 24.5× (base 0.030) | `track_d_in_period.json` |
| 13 | Paper agent against buy-everything (Phase 9, pre-registered) | Live, timely, resolved, on 5 Dec (6,261 agent trades; 14,180 control trades) | n/a | mean +59.0% against −17.6% after costs; difference +0.70 to +0.84 (95%); agent median −3%, hit rate 10%, 397 trades at the +1000% cap | n/a | `/api/forward`, `paper_agent` |
| 14 | Frozen v1, as shown in the app (Launches page, "Frozen model, live PR-AUC") | Whole live record since 19 Oct, scam template included (14,165; 1,696, on 5 Dec) | Research sample | 0.507 | 4.2× (base 0.120) | `/api/forward` |
| 15 | **Frozen v1, C2 registered window** | C2 primary, 20 to 24 Nov (1,601; 57) | Research sample (593; 176), historical validation | 0.273 | **7.7×** (base 0.0356) | `same_window.json` |
| 16 | **`buyer-loss-live-1`, C2 registered window** (gate passed) | C2 primary (1,601; 57) | Live, 19 Oct to 20 Nov (11,770; 821) | 0.801 | **22.5×** (base 0.0356) | `same_window.json` |
| 17 | Frozen v1, C2 sensitivity (post hoc) | Template excluded by its seed (1,568; 24) | Research sample | 0.047 | 3.1× (base 0.0153) | `family_v2.json` |
| 18 | `buyer-loss-live-1`, C2 sensitivity (post hoc) | same (1,568; 24) | Live (11,770; 821) | 0.333 | 21.7× (base 0.0153) | `family_v2.json` |

**Row 14 is not the refit.** It is a coincidence that 0.507 sits next to
row 4's 0.509. The app labels it as the frozen model with its n and its
set. Since 2026-12-07 it states rows 15 to 18 beside it, plus the dated
correction of row 3.

**The headline is two claims, on one registered window (rows 15 and 16):**
- **Frozen v1:** the model served since 19 October, never retrained, ranks
  unseen live launches at **7.7× random**. That is PR-AUC 0.273 on 1,601
  launches with 57 losses, base rate 3.56%. This is the evidence that the
  approach generalises forward in time.
- **`buyer-loss-live-1`:** the same features and learner, trained on 11,770
  live launches, reach **22.5×** on the same launches (PR-AUC 0.801). This
  is the evidence of what the approach can do with enough data. It passed a
  gate registered before the fit.
- **Sensitivity** (rows 17 and 18, post hoc, 24 losses): 3.1× against 21.7×.

**Row 3 as drafted** said 5.7× (0.145 on 3,054 launches, 78 losses). It is
disclosed above as 4.1× under the seed definition of the template.

**Row 4 is a different claim from row 3.** It shows the same features can
be relearnt from live data. It is not evidence that the October model
generalises. Row 4 is disclosed as 12.7×.

---

## 2. What the case rests on

### Point 1: a frozen model works on unseen live launches

The model served since 19 October, never retrained, scores **7.7× random**
on the C2 registered window: PR-AUC 0.273 on 1,601 launches with 57
losses (row 15).
- Its training data, the research sample from January to July, ends months
  before these launches.
- **Phase 12 window, as drafted:** 5.7× (row 3). Disclosed 2026-12-06 as
  4.1× (3,027; 51) under the seed definition of the template.
- **C2 sensitivity:** 3.1× (1,568; 24).
- **In every window,** the frozen model is above random. How far above
  depends on which window, which is why each figure carries its own.

### Point 2: the model is not one feature

On the primary set:
- launch type alone scores 0.047, which is 1.8× random (row 2);
- the 23 features score 0.509 refit (row 4);
- removing launch type costs little: 0.456 (row 5).

On the research split, launch type alone scores exactly the base rate,
0.351 (row 10). That set has 1 self-deployed token in 57, so launch type
hardly varies there.

### Point 3: Track D failed a gate registered in advance

**The registration.** `DECISIONS.md` entry "Phase 12: gates,
pre-registered", at 2026-12-05 15:37 UTC, before any track was built. The
rule: add at least +0.03 PR-AUC on the primary set, with the paired
bootstrap interval above zero.

**Track D** is the track record of early-buyer wallets, computed per launch
with an as-of rule and 7 leakage tests.

**Result:** 0.509 → 0.377. Gain −0.132, interval −0.201 to −0.063.
**Fail.** It is kept out of the model.

### Point 4: the failure is redundancy, which speaks well of v1

These tests were run after the gate failed, and are labelled post hoc
(`track_d.md`).

**Fitted inside the test period, Track D still adds nothing:**

| Design | Gain | 95% interval |
|---|---:|---:|
| Time split | −0.038 | −0.094 to +0.010 |
| Five-fold cross-validation | −0.028 | −0.064 to +0.006 |

**Yet the wallet-quality signal is real.**
- Within the test period, 15.2% of launches lose when most early buyers
  are new wallets (217 launches), against 0.9% when few are (2,471).
- Track D on its own scores 0.073, which is 2.9× random.

**So v1's 23 features already carry the buyer-wallet quality** that
Track D measures directly.

**Ablation: which feature carries it?** (`track_d_ablation.json`). The
closest v1 feature is `g_prior_tokens_mean`, the early buyers' mean number
of earlier tokens. We dropped it and asked whether Track D then adds
signal.

| Design | Cost of dropping it | Track D gain over the other 22 | 95% interval |
|---|---:|---:|---:|
| Gate split (3,054; 78) | −0.004 | −0.077 | −0.142 to −0.013 |
| In-period time split (1,478; 45) | −0.019 | −0.028 | −0.083 to +0.020 |
| In-period five-fold (3,054; 78) | −0.026 | −0.000 | −0.030 to +0.032 |

**Result:** it does not.
- The redundancy is spread across v1's features, not tied to one.
- Which features carry it was not identified.
- Track D's failure is not evidence that the model decays over time, and
  we do not claim that it is.

### Point 5: a bug found, fixed and reported

See caveat 3 (§3). The gate failed both before and after the fix.

### Point 6: a live system, not a notebook

- **The live log:** 100,667 launches since 19 Oct, 16,139 with an outcome
  (5 Dec).
- **The paper agent** (Phase 9, pre-registered), on 5 Dec: +59.0% mean
  return after costs over 6,261 trades, against −17.6% for buying
  everything (14,180 trades; row 13).
  - The mean rests on a few large winners: the agent's median trade is
    −3%, its hit rate is 10%, and 397 trades hit the +1000% cap.
- **The rest of the product:**
  - a ten-screen web app, with an automated WCAG 2.1 AA audit;
  - a raw-chain reproduction spot check: 38 tokens, 0 differing readings.

### What we can and cannot say about change over time

- **On the same 3,054 launches** (base rate 2.55%, 78 losses), frozen v1
  scores 0.145 (5.7×) and the refit scores 0.509 (19.9×) (rows 3 and 4).
  These are disclosed as 4.1× and 12.7× on 3,027 launches with 51 losses.
- **The two models differ in two ways at once:**
  - *when* they were trained: January to July, against October to November;
  - *what* they were trained on: a stratified research sample of 593
    tokens, against the full live feed of 9,641 launches.

  So the gap cannot be read as decay.
- **Since answered, by the population (C2, post hoc).** On the C2 window,
  live training data from *before* the 2 Nov break and before the template
  takes v1's features from 7.7× to about 20× (19.9×, 7,524 launches,
  19 Oct to 1 Nov). So the gap is mostly the change of training population,
  from a 593-token research sample to the live feed. It is not recency
  (`live_model_c2.md`).
- **Within the live record (post hoc).** A refit on the four days before
  20 Nov scores 0.744 on 20 to 23 Nov: base rate 3.0%, **24.5× random**
  (row 12). A refit on the month before 16 Nov scores 0.509 on 16 to 23 Nov:
  base rate 2.6%, **19.9×** (row 4; disclosed as 12.7×). The evaluation sets differ, so this
  points one way, but it is not a measurement.
- **The market moved.** The full-set buyer-loss base rate went from 3.7%
  in training (359 / 9,641) to 29.1% in the test period (1,273 / 4,371),
  most of it the scam family.
  - PR-AUC scales with the base rate, so raw PR-AUC is not compared across
    periods here.
  - Every comparison uses lift over the evaluated set's own base rate.

---

## 3. Caveats we raise first

### 1. The research set is historical validation; the live record is the evaluation

**The early work used a small sample.** The research set has 593 tokens,
January to July. Its out-of-time test is 57 tokens with 20 losses, 56 of
them launchpad tokens, and gives 0.796 (row 9).

**The full evaluation now uses the live record:**
- **The C2 test set:** 2,556 launches with 984 losses, or 1,601 launches
  with 57 losses with the template excluded (rows 15 to 18).
- **The labelled live set** behind it: 14,326 launches (dataset card, as of
  5 Dec).

**What the research set is for:** it is kept as historical validation.
- It is the data frozen v1 was trained on.
- It is the evidence that the features were chosen before the live record
  existed.

### 2. One scam template accounts for 94% of the test-period losses

**What it is.** A Uniswap V4 pool, about two hours of trading, then a sale
of 500 million tokens into the pool. It was first recorded on 3 Nov. In
this pack it is tagged by a minute-5 token reserve between 1.49e27 and
1.50e27 base units.

**Corrected 2026-12-06:** the pool is seeded with 2.0e27 base units (2.0
billion tokens). About 1.5 billion are left at minute 5.
- The leak audit found a variant with a reserve of 1.4845 to 1.4869e27. It
  is the same seed with more bought in the first block, and it falls just
  outside the band.
- The template is now defined by its seed (`FAMILY_V2_SQL`, registered
  2026-12-06 11:45 UTC). That definition gives the disclosed figures at the
  top of this pack.

**How big:**
- 1,317 of 4,371 test launches;
- 1,195 of 1,273 test losses;
- 155 of 9,641 training launches.

**Why the primary set excludes it:**
- On the full set every model looks excellent (rows 6 and 7). Ranking the
  family is easy: the frozen model scores 0.986 on it (row 8).
- Without it, the test measures the hard cases: 78 losses in 3,054.

**Why including it is not cheating:**
- The family is real launches that really lost buyers' money.
- The system catching it is the product working.
- Both numbers are reported, labelled.

**What we have not shown:** that it is *one operator*. It is one template.
Who deploys it was not checked.

### 3. A bug of ours, found and fixed

**The bug:** Track D's first run used a time window starting at
`launch_ts`. Since 16 Nov, `launch_ts` has sub-second precision, while
stored trade times are whole seconds. The launch block's own trades fell
outside the window.

**How it showed:** 271 test launches had no early buyers, against 36 in
training. The jump started exactly on 16 Nov.

**What we did:**
- Fixed it: the window now starts at the launch block number, as v1 does.
- Kept the first run as a record: `track_d_run1_window_bug.json`.

**The gate failed both times:** −0.053 before the fix, −0.132 after.

### Also reported, not hidden

- **Coverage.** The live feed scores only about half of all launches at
  minute 5 (`honest_results.md` item 10). Every live number above is on
  scored launches.
- **The model card's figure.** Its out-of-time 0.758 could not be
  reproduced; the committed code gives 0.796 (item 9).
- **Phase 11.** Both pre-registered criteria passed. The post-hoc
  breakdown shows that score A's pass comes from the same scam family
  (`phase11_shadow.md`).
- **Coverage, since measured (Phase 12b, Part A).**
  - The gap is operational: the host slept. 53,783 launches were missed in
    58 outages, skewed overnight.
  - Within the same period, hour and launch type, scored and missed
    launches have matching outcomes (11.1% against 12.4%).
- **Night.** The test could not detect a night effect, because the test
  window is 94 percent daytime. That is not a finding that night coverage
  does not help.
  - **Trigger:** 50 exactly labelled, template-free night losses. That is
    about three weeks of always-on logging plus about five days for the
    resolver.
  - If the host is always on from 8 Dec 2026, the test can be answered from
    about 3 Jan 2027 (`family_v2.md` §4).

---

## 4. The decay figure

**Files:**
- Figure: `report/figures/generated/fig13_cadence.{pdf,svg}`; preview in
  `reports/decay_cadence.png`.
- Numbers: `reports/decay_cadence.json`, from
  `python -m scripts.phase12_decay`. Post hoc.

**How it was measured:**
- Lift is PR-AUC over the evaluated window's own base rate, with a
  bootstrap 95% interval.
- The scam family is excluded from every evaluated window.
- Training windows are four days long and subsampled to equal size.
- Launches from 6 to 16 Nov are unusable (block-time bug), and the hole is
  marked on the chart.

**(a) Fixed test window, 20 to 23 Nov** (1,478 launches, 45 losses, base
3.0%). How old can the training data be?

| Training window | Age (days) | Lift, family in training | Lift, family excluded from training | Training losses (incl. / excl.) |
|---|---:|---:|---:|---:|
| 16 to 19 Nov | 0 | 24.7× (20.8 to 28.2) | 22.3× (17.9 to 26.2) | 462 / 33 |
| 2 to 5 Nov | 14 | 24.5× (20.2 to 28.2) | 19.3× (14.6 to 23.8) | 187 / 62 |
| 29 Oct to 1 Nov | 18 | 5.6× (3.6 to 9.1) | 5.7× (3.2 to 9.3) | 39 / 32 |
| 25 to 28 Oct | 22 | 4.7× (3.0 to 6.9) | 4.8× (3.2 to 6.9) | 66 / 66 |
| 21 to 24 Oct | 26 | 6.1× (4.3 to 8.8) | 5.3× (3.7 to 8.5) | 46 / 46 |

**(b) Fixed test window, 2 to 5 Nov** (1,972 launches, 62 losses, base
3.1%), family excluded from training:

| Age (days) | Lift |
|---:|---:|
| 0 | 8.1× (5.2 to 11.8) |
| 4 | 9.4× (6.1 to 13.0) |
| 8 | 9.4× (6.1 to 13.1) |

**(c) Fixed training window, 21 to 24 Oct (2,870 launches, 46 losses),
then frozen:**

| Test window | Launches / losses | Base rate | Lift |
|---|---:|---:|---:|
| 25 to 28 Oct | 2,435 / 66 | 2.7% | 11.0× (7.3 to 15.6) |
| 29 Oct to 1 Nov | 1,579 / 32 | 2.0% | 13.3× (6.9 to 21.4) |
| 2 to 5 Nov | 1,972 / 62 | 3.1% | 8.3× (5.2 to 11.8) |
| 16 to 19 Nov | 1,576 / 33 | 2.1% | 9.8× (4.5 to 17.6) |
| 20 to 23 Nov | 1,478 / 45 | 3.0% | 5.4× (3.9 to 7.7) |

**What it shows:**
- **No steady decay at the scale of one to two weeks.**
  - Training data 14 days old did as well as fresh data (a).
  - Data 8 days old cost nothing (b).
- **One break.** For the 20 to 23 Nov test, every model trained before
  about 2 Nov scores about 5×. Every model trained after it scores about
  20 to 25× (a).
  - The break holds with the family removed from training, when every
    window has a similar 32 to 66 losses. So it is not the family's
    training rows, and not the number of positives.
  - It falls next to the family's first appearance on 3 Nov. What changed
    in the rest of the market was not identified.
  - **Corrected 2026-12-07: the break depended on the 4-day windows.** Each
    window holds about 1,600 launches.
    - Two weeks of pre-break live data (7,524 launches, 19 Oct to 1 Nov)
      score 19.9× on the C2 primary window. The 4-day windows score about
      5× on the 20 to 23 Nov test.
    - So the break is not a property of the pre-break data as a whole, and
      "about 4×" is withdrawn as a measure of what the break costs
      (`live_model_c2.md`, post hoc).
- **The frozen model's lift drifts** from 11.0× to 5.4× over 26 days (c),
  but the intervals overlap. Steady frozen decay is **inconclusive** on
  this record.
- **Base rates are stable.** The evaluated windows' base rates stay
  between 2.0% and 3.1%, so lift is not being driven by prevalence here.

**What it would take to answer properly:**
- About **8 more clean weekly test windows**, two months of record without
  a scorer fault, to fit a decay rate against intervals this wide (each
  window has 30 to 65 losses).
- More than one break, to say how often breaks occur.

---

## 5. What we would do next

- **v2 from the live record: done as `buyer-loss-live-1`.**
  - It passed its registered gate (Phase 12b, C2): 22.5× against frozen
    v1's 7.7× on the same 1,601 launches (rows 15 and 16).
  - The drafted version of this line said 19.9× against 5.7×. Those are
    rows 3 and 4, disclosed as 12.7× and 4.1×.
  - Replacing v1 with it in the live service is a separate decision, not
    taken. v1 keeps serving.
- **Retraining triggered by change, with a backstop.**
  - The decay figure does not support a fixed weekly clock: training data
    14 days old did as well as fresh.
  - The drafted version said it showed one market break that cost about 4×
    in lift. That is withdrawn (§4): the break depended on 4-day training
    windows.
  - So the evidence supports retraining **when monitoring detects a
    change**, with a fixed backstop **no longer than 14 days**, the oldest
    training data we observed to be harmless.
- **Monitoring:**
  - The Model Health page already tracks weekly PR-AUC against the base
    rate.
  - Proposed rule: retrain early if a week's lift over random falls below
    half its value at the last fit, or if the base rate moves by more than
    a factor of two.
- **Every retrain is gated** like v2: on a later held-out week, against the
  model it would replace.

---

## 6. Questions we cannot answer yet

1. **How much of the gap between frozen v1 and a live refit is time, and
   how much is the change of training population?** Since answered, mostly
   (C2, post hoc).
   - Pre-break live data takes v1's features from 7.7× to about 20× on the
     same window. So it is mostly population.
   - The "about 4×" market-break estimate that this question first rested
     on is withdrawn (§4).
2. **Is the scam family one operator?** We have not fetched deployers.
   Creator addresses are stored for 447 tokens.
3. **Do the scored launches represent all launches?** Since measured
   (Phase 12b, Part A).
   - The misses are operational: the host slept.
   - Conditional on hour and launch type, scored and missed launches have
     matching outcomes.
   - Night is under-represented, which is why the night test waits for its
     trigger (§3).
4. **Which v1 features carry the wallet-quality signal?** Dropping
   `g_prior_tokens_mean` alone does not free Track D. A group ablation
   would answer it.
5. **What changed around 2 Nov?** In the decay figure, 4-day training
   windows from before it rank the 20 to 23 Nov launches about 4× worse.
   But two weeks of pre-break data do not (§4, corrected 2026-12-07). So
   whether anything changed at all is now open.
