# BlockLens dataset card: the live record (Phase 12b, Part B; counts as of 2026-12-05 23:54 PKT)

The research set's own card, from Phase 4, is `dataset_card.md`.

**Population:** new Base Uniswap V3 and V4 pools, judged at launch + 5
minutes.

**Label:** buyer loss. A buy at the minute-5 price is worth half or less at
hour 6.

All counts come from the database by the queries in
`scripts/phase12b_coverage.py` and this card's history (`DECISIONS.md`,
Phase 12b, Part B).

## 1. The live record (from 19 Oct 2026): the main dataset from now on

| | Launches |
|---|---:|
| Logged by the live feed (19 Oct 07:32 to 5 Dec 23:47 PKT) | **101,114** |
| Scored at minute 5 | 23,750 |
| Valid: outside the block-time fault (`resolver.VALID_SQL`) | 22,151 |
| Timely: scored by launch + 6 h | 21,450 |
| **Resolved, valid and timely: the labelled set** | **14,326** |
| Awaiting resolution (valid, timely, launched from 24 Nov 12:06 PKT) | 6,849 |
| Excluded: scored during the block-time fault (5 to 16 Nov) | 1,599 |
| Excluded: scored after their 6-hour mark | 701 |

**The labelled set:**
- Launches from 19 Oct 07:32 to 24 Nov 11:53 PKT.
- None from 6 to 16 Nov (the block-time fault).

| | Launches | Buyer losses | Base rate |
|---|---:|---:|---:|
| All | 14,326 | 1,805 | 12.6% |
| Phase 11 scam template | 1,633 | 1,497 | 91.7% |
| **Without the template** | **12,693** | **308** | **2.43%** |
| Launchpad | 8,057 | 1,789 | 22.2% |
| Self-deployed | 6,269 | 16 | 0.26% |

**By launch week:**

| Week of | Launches | Losses |
|---|---:|---:|
| 19 Oct | 3,755 | 67 |
| 26 Oct | 3,617 | 93 |
| 2 Nov | 2,256 | 190 |
| 16 Nov | 3,766 | 1,086 |
| 23 Nov (partial) | 932 | 369 |

The template's share rose from 1 launch in the week of 19 Oct to about a
third by late November. The template-included base rate moves with it, and
the template-excluded rate stays near 2 to 3%.

**Coverage:**
- The labelled set is conditional on being scored, and the scorer missed
  53% of launches to host outages.
- Part A (`coverage.md`) found the missed launches differ in when they
  happened, not in how they turned out.
- The scoreable population is defined in `coverage.md` §4: about 52,000
  launches, of which about 45% were scored.

## 2. Recovered launches: training only

Missed during outages, scored after the fact from their first five minutes
(`scripts/phase12b_recover.py`, table `recovered_launch`).
- **Drawn by hour,** to correct the training pool's daytime skew, plus the
  2 to 5 Dec outage.
- **Labels:** the pool-price proxy, with an exact subsample (below).
- **Never used for testing,** and never part of a forward metric.

**Counts** (run completed 6 Dec; 10,329 launches attempted):

| Stratum | Recovered | Proxy losses |
|---|---:|---:|
| Night, 00:00 to 06:00 PKT | 2,753 | 515 |
| Morning, 06:00 to 12:00 PKT | 575 | 159 |
| Evening, 18:00 to 24:00 PKT | 646 | 76 |
| The 2 to 5 Dec outage | 1,370 | 609 |
| **Total** | **5,344** | **1,359** |

- **Not scoreable, 4,985:** no trades in the first five minutes 4,507;
  liquidity already pulled by minute 5, 342; a new pool for an older token,
  112; first five minutes unreadable, 24. These are the scorer's own
  exclusions.
- **Before the C2 boundary** (usable for the gate): 2,942 rows, 203 losses.
  The 2 to 5 Dec rows fall after the test window and are kept for later
  training.

**Proxy noise, measured on the recovered rows themselves** (200 resolved
exactly):
- Agreement 96.0% (192 of 200).
- Loss recall 85.7% (48 of 56 exact losses).
- No false losses (0).
- The proxy errs in one direction only: about one real loss in seven is
  labelled safe.

**Status:** stored, flagged training only, currently unused. Adding the
2,942 before the boundary changed PR-AUC by −0.009 (interval −0.037 to
+0.020), so they failed the gate (`live_model_c4.md`). They get used only if
they pass the same gate on a test window with enough night launches. The
trigger is 50 exactly labelled, template-free night losses. That is about
three weeks of always-on logging plus about five days for resolution: about
3 Jan 2027 if the host is always on from 8 Dec 2026 (`family_v2.md` §4).

## 3. The research set: historical validation only

- **593 tokens** (176 losses, 29.7%), January to July 2026.
- A stratified, case-control style sample, built for the labelling phases.
- It trained frozen v1.
- **It is not concatenated with live data.** Its base rate (29.7%) and its
  sampling design differ from the live record's (2.4% without the
  template). Mixing them gives a training distribution that matches
  neither.
- It stays as a historical validation set. Its out-of-time test (57
  tokens) is reported with its n.

## 4. Growth

**Resolution is the bottleneck, not logging:**
- Median resolution lag is 18 h; the 90th percentile is 118 h.
- Each exact outcome costs about 220 log requests.

**Resolved per week (by resolution date):**

| Week of | Resolved |
|---|---:|
| 19 Oct | 3,532 |
| 26 Oct | 3,588 |
| 2 Nov | 2,508 |
| 16 Nov | 1,724 |
| 23 Nov | 2,214 |
| 30 Nov (to 5 Dec) | 760 |

The scorer adds 3,500 to 4,300 scored launches a week while running about
half the time, so the backlog grows.

**Projection for late January 2027** (seven weeks from 5 Dec):

| Assumption | Labelled set by about 23 Jan |
|---|---:|
| As now: host up about half the time; the resolver at about 2,000 a week | about **28,000** (template excluded: about 300 losses a week at most at 2.4%, so about 650 losses) |
| Always-on host; scoreable launches about 7,800 a week; the resolver keeping pace and clearing the 6,849 backlog | about **75,000** (template excluded: about 1,600 losses) |

- The second row needs the resolver to run about 4× faster than now. Each
  outcome is about 220 requests, so that is about 1.7 million requests a
  week.
- Without that, the labelled set grows at the resolver's pace whatever the
  host does.
- The FYP 2 plan should name the resolver's throughput as the constraint.
