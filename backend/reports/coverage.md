# Phase 12b, Part A: is the live record a sound dataset? (2026-12-05)

**Verdict:** the scored launches differ from the missed ones in *when* they
happened, not in how they turned out.
- Within the same period and hours, missed launches' loss rates are
  indistinguishable from the scored launches'.
- The missingness is close to benign. The power is limited: 72 replayed
  launches in the comparable period.
- The live record is a sound dataset, but an uneven one over time, so
  training and evaluation must be split by time.

**Numbers:**
- `reports/coverage_replay.json`, from `python -m scripts.phase12b_coverage`.
- `reports/coverage_by_hour.json`, from
  `python -m scripts.phase12b_coverage_hours`.
- Post hoc, read-only. 4,112 RPC calls.

## 1. Where the launches went

Of the 100,980 logged launches, as of 5 Dec:

| Status | Launches | Share | Cause |
|---|---:|---:|---|
| Scored at minute 5 | 23,672 | 23.4% | |
| Missed during an outage (past its 6-hour mark when the scorer got to it) | 53,783 | 53.3% | **Operational:** the host was asleep or stopped |
| No trades in the first 5 minutes | 20,861 | 20.7% | Structural: nothing to score |
| Liquidity already pulled by minute 5 | 1,880 | 1.9% | Structural: the outcome is already known |
| Trades settled without token transfers | 662 | 0.7% | Structural for v1's features (hook accounting) |
| Could not read the first 5 minutes | 63 | 0.1% | Read failures, all before 1 Nov |
| A new pool for an existing token | 59 | 0.1% | Not a launch |

### The coverage gap is operational, not a modelling or code fault

- **58 outages hold 99.3% of the missed launches.** An outage here is a run
  of 50 or more consecutive missed launches. Together they total 559
  hours, so the scorer was down about half the time since 19 Oct.
- **They are mostly nightly,** roughly 00:00 to 06:00 PKT.
  - There were also several 10 to 17-hour daytime outages in late
    November.
  - The largest was 2 Dec 00:36 to 5 Dec 12:22 PKT: 84 hours, 16,209
    launches.
- **The host sleeping is the cause.** The scorer marks a launch missed, by
  design, once it is past its 6-hour mark: a score made after the outcome
  exists cannot count as a forward prediction.
- **The fix on `develop` (commit 043ca4f)** scores the newest launches first
  after a wake, in logged chunks. It speeds the catch-up, but cannot
  recover launches already past their 6-hour mark.
- **The remaining fix is operational:** an always-on host.

## 2. Scored against missed: time first

On fields every row stores:

| | Scored | Missed in an outage | No trades |
|---|---:|---:|---:|
| Launches | 23,673 | 53,783 | 20,862 |
| Launched 18 to 24 UTC (23:00 to 05:00 PKT) | 9% | **45%** | 7% |
| Launched 6 to 18 UTC | 71% | 31% | 69% |
| At weekends | 24.1% | 20.8% | 26.5% |
| Uniswap V4 | 96.2% | 98.5% | 99.1% |

The missed launches are concentrated overnight, as an asleep host
predicts.

## 3. Scored against missed: everything else, by replay

**Method:**
- A random sample of 300 missed launches (298 read) and 150 scored,
  resolved launches.
- Both were replayed from archive RPC by the same method: swaps and token
  transfers by minute 5, then pool price and reserve at minute 5 and
  hour 6.
- Both are outside the block-time hole and at least a day old.

**The outcome proxy.** Buyer loss = pool price at hour 6 / price at
minute 5 ≤ 0.5. On the 150 scored launches, it agrees with the resolver's
`buyer_loss` on **97.3%**:
- it catches 11 of 15 losses, with no false alarms;
- so it **undercounts** losses, and its rates are lower bounds.

Launch type and early-buyer counts matched the logged values on every
scored launch.

### All missed launches against scored

- Only **53.0%** of missed launches traded by minute 5. The rest would
  have been "no trades": unscoreable by definition.
- So the comparison that matters is among launches that traded.

### Traded missed launches against scored, on observables

| Measure | Missed (n = 158) | Scored (n = 150) | Difference (95% CI) | Effect size |
|---|---:|---:|---:|---:|
| Launchpad (minted in the window) | 59.5% | 58.7% | +0.8 pts (−10.2 to +11.8) | h = 0.02 |
| Median early buyers | 3 | 4 | −1 (−1 to 0) | |
| Median swaps by minute 5 | 5 | 5 | 0 (−2 to +1) | |
| Median seconds to first trade | 2.9 | 4.0 | −1.1 (−4.8 to +4.0) | |
| Median log10 token reserve at minute 5 | 9.18 | 8.99 | +0.19 (0.00 to 0.20) | |
| Scam template | 24.7% | 7.3% | +17.4 pts (+9.4 to +25.3) | h = 0.49 |
| Buyer loss (proxy) | 28.5% | 7.3% | +21.2 pts (+13.0 to +29.3) | h = 0.58 |

### The outcome gap is a period effect

- **The missed sample spans 19 Oct to 4 Dec.** 67 of its 158 traded
  launches fall in 2 to 5 Dec, the 84-hour outage. In that week the
  template was about a third of launches, and no scored launch has an
  outcome yet (resolution lags).
- **The template's share grew over time.** Scored launches by week:
  - W43: 1 of 3,755;
  - W45: 136 of 2,256;
  - W47: 1,132 of 3,753;
  - W48: 300 of 868.

  The missed launches track the same curve in the weeks both cover:
  W47 5 of 15, W48 10 of 19.

### Holding period and hour fixed

**Method:**
- Only missed launches up to 24 Nov 10:32 PKT, the last scored launch with
  an outcome.
- The comparison uses the full scored population's real outcomes, valid
  and timely: 14,249 launches.
- The scored rates are standardised to the missed sample's mix of hour
  block and launch type.

| Traded by minute 5, same period | Missed (replay) | Scored, standardised to the missed mix | Difference |
|---|---:|---:|---:|
| Buyer loss, template included | 11.1% (8/72; CI 3.9 to 18.4) | 12.4% | −1.2 pts |
| Buyer loss, template excluded | 4.5% (3/67; CI 0 to 9.4) | 2.2% | +2.2 pts |
| Pulled by hour 6 (against the scored replay sample) | 30.6% (n = 72) | 38.0% (n = 150) | −7.4 pts (about −20 to +6) |
| Launchpad share | 59.7% | 58.7% | +1.0 pt |

**By hour block (PKT), template included:**

| Hours | Missed | Scored |
|---|---:|---:|
| 00 to 06 | 5 / 44 | 117 / 912 (12.8%) |
| 06 to 12 | 0 / 5 | 554 / 3,739 (14.8%) |
| 12 to 18 | 0 / 3 | 529 / 4,405 (12.0%) |
| 18 to 24 | 3 / 20 | 548 / 5,193 (10.6%) |

**Within the same period and hours, no outcome difference is detected.**

**Limits:**
- 72 launches, 3 losses without the template.
- The proxy undercounts losses: its 73% recall would put the missed
  template-excluded rate nearer 6%, still inside the interval.
- A difference of a few points would not be visible at this sample size.

## 4. The scoreable population, defined

A launch is **scoreable** if all of these hold:
- it is a Base Uniswap V3 or V4 pool for a token with no code a day
  earlier;
- it has at least one swap by launch + 5 minutes whose token transfers can
  be decoded;
- its pool's token reserve at minute 5 is above 10% of its running peak;
- its first 5 minutes can be read.

That is the population the model is built for. "No trades", "pulled by
minute 5", "settled without transfers" and "not a launch" are outside it.

**Estimated size, to 5 Dec:**
- 23,672 scored;
- plus about 53% of 53,783 missed, roughly 28,500 (±1,500) missed but
  scoreable;
- so **about 52,000 scoreable launches**. The scorer covered about 45% of
  them.

All live metrics are conditional on being scored, and on the scorer being
awake. This section shows that condition is about timing, not outcome.

## 5. Recovering the missed launches: possible, not done

The missed launches' minute-5 data is on chain and does not change, so
they can be scored after the fact for **training and evaluation**, though
never as forward predictions.

**Cost:**
- About 9 RPC calls per launch for the replay above: proxy outcome,
  launch type and buyer count.
- v1's full 23 features need the first 5 minutes ingested (`backfill_token`,
  about 5 to 10 calls) and write swaps and transfers into the store.
- Exact `buyer_loss` from the resolver needs about 220 log calls per launch.
- For roughly 28,500 launches, that is about 400,000 calls with the proxy
  outcome, or about 6 million with exact outcomes.

Recovered launches would be a separately labelled set ("retro-scored").
They would never be mixed silently into the forward record.

> **[Decision needed]** Whether to recover a sample or all of them for
> training. The full proxy route is days of RPC time on the public
> endpoints.
