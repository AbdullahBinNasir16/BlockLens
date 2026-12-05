# BlockLens defence pack (FYP-1 evaluation, drafted 2026-12-05)

**Spine:** we built a working system, and we tested our own claims hard
enough to disprove two of them:
- that one feature carries the model;
- that a new feature family would improve it.

The discipline is the result.

Sources for every number are in the last column of each table. All live
numbers use the frozen test set: rows resolved by 5 Dec 2026 15:00 UTC.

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
| 3 | **Frozen v1, as served since 19 Oct** | Primary (3,054; 78) | Research sample, Jan to Jul (593; 176) | **0.145** | **5.7×** | same |
| 4 | Same 23 features, refit | Primary (3,054; 78) | Live, 19 Oct to 16 Nov (9,641; 359) | 0.509 | 19.9× | same |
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

**Row 14 is not the refit.** It is a coincidence that 0.507 sits next to
row 4's 0.509. The app labels it as the frozen model with its n and its
set, and states row 3 beside it.

**Headline claim (row 3).** The model served since 19 October, never
retrained, ranks unseen live launches at **5.7× random**: PR-AUC 0.145 on
3,054 launches with 78 losses.

**Row 4 is a different claim.** It shows the same features can be relearnt
from live data. It is not evidence that the October model generalises.

---

## 2. What the case rests on

### Point 1: a frozen model works on unseen live launches

The model served since 19 October, never retrained, scores PR-AUC
**0.145** on 3,054 live launches with 78 losses. That is **5.7× random**
(row 3). Its training data, the research sample from January to July,
ends months before these launches.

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

- **On the same 3,054 launches,** frozen v1 scores 0.145 and the refit
  scores 0.509 (rows 3 and 4).
- **The two models differ in two ways at once:**
  - *when* they were trained: January to July, against October to November;
  - *what* they were trained on: a stratified research sample of 593
    tokens, against the full live feed of 9,641 launches.

  So the gap cannot be read as decay.
- **Within the live record (post hoc).** A refit on the four days before
  20 Nov scores 0.744 on 20 to 23 Nov: base rate 3.0%, **24.5× random**
  (row 12). A refit on the month before 16 Nov scores 0.509 on 16 to 23 Nov:
  base rate 2.6%, **19.9×** (row 4). The evaluation sets differ, so this
  points one way, but it is not a measurement.
- **The market moved.** The full-set buyer-loss base rate went from 3.7%
  in training (359 / 9,641) to 29.1% in the test period (1,273 / 4,371),
  most of it the scam family.
  - PR-AUC scales with the base rate, so raw PR-AUC is not compared across
    periods here.
  - Every comparison uses lift over the evaluated set's own base rate.

---

## 3. Caveats we raise first

### 1. The research test set is 57 tokens

The 0.796 out-of-time figure (row 9) rests on 57 tokens with 20 losses, and
56 of them are launchpad tokens. It is reported, but nothing is claimed
from it. The live record (rows 1 to 8) is the evaluation.

### 2. One scam template accounts for 94% of the test-period losses

**What it is.** A Uniswap V4 pool seeded with 1.5 billion tokens, about two
hours of trading, then a sale of 500 million tokens into the pool. It was
first recorded on 3 Nov. It is tagged by its seed: a minute-5 token
reserve between 1.49e27 and 1.50e27 base units.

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

- **v2 from the live record.** The same 23 features, refitted on live data,
  reach 19.9× random against the frozen model's 5.7× (rows 3 and 4).
  - Before it replaces v1, a v2 has to pass a gate on a later held-out
    week, as Phase 12 did.
- **Retraining triggered by change, with a backstop.**
  - The decay figure does not support a fixed weekly clock: training data
    14 days old did as well as fresh.
  - It does show one market break that cost about 4× in lift, for models
    trained before it.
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

1. **How much of the 0.145 to 0.509 gap is time, and how much is the change
   of training population** (research sample against live feed)?
   - The decay figure shows that a market break alone can cost about 4×
     in lift within the live record.
   - That is the size of the 3.5× gap, but the two were not measured on
     comparable terms.
   - The population part is untested.
2. **Is the scam family one operator?** We have not fetched deployers.
   Creator addresses are stored for 447 tokens.
3. **Do the scored launches represent all launches?** About half are scored
   at minute 5, and whether the missed half differs in loss rate is not
   measured.
4. **Which v1 features carry the wallet-quality signal?** Dropping
   `g_prior_tokens_mean` alone does not free Track D. A group ablation
   would answer it.
5. **What changed around 2 Nov?** Training data from before it ranks the
   20 to 23 Nov launches about 4× worse, with or without the family in
   training. The break is measured but not explained.
