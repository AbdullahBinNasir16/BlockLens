# Phase 12b: the template family by mechanism, and what it moves (2026-12-06)

**Definition:** registered in `DECISIONS.md` at 2026-12-06 11:45 UTC, before
any of these runs. A Uniswap v4 launch whose pool was seeded with exactly
2.0e27 raw token units, within 0.1%. Code: `FAMILY_V2_SQL`.

**Numbers:** `reports/family_v2.json`, from
`python -m scripts.phase12b_family_v2`.

**Lift:** every figure is lift (PR-AUC divided by the window's base rate),
with its n and losses. The interval is a 95% bootstrap.

## What the definition catches

| Group (scored live launches) | Count | Caught |
|---|---:|---:|
| Registered reserve band | 5,187 | 5,184 |
| Variant (reserve 1.48e27 to 1.49e27) | 81 | 80 |
| Others | | 63 |

- **143 launches the band missed** (66 resolved, 56 losses).
- **84.5% of the resolved launches it catches are losses,** against 2.2%
  for everything else.

## 1. C2's comparison: primary and sensitivity

The registered window stays primary. The mechanism definition is the
sensitivity analysis. They are always reported together.

| Window (20 to 24 Nov) | Launches | Losses | Base rate | Frozen v1 | `buyer-loss-live-1` |
|---|---:|---:|---:|---:|---:|
| **Primary:** registered band excluded | 1,601 | 57 | 3.56% | **7.7×** [5.4, 11.0] | **22.5×** [19.7, 24.9] |
| **Sensitivity:** mechanism family excluded (post hoc) | 1,568 | 24 | 1.53% | **3.1×** [1.3, 9.1] | **21.7×** [11.0, 33.6] |

**Reading:**
- Remove the variant that nobody had tagged, and `buyer-loss-live-1`'s lift
  barely moves (22.5× to 21.7×; the primary value sits inside the
  sensitivity interval).
- Frozen v1's lift falls by more than half (7.7× to 3.1×).
- So v1 was leaning on the variant, and the new model is not.
- **Caveat:** 24 losses make the sensitivity interval wide.

**PR-AUC is never quoted without its base rate and n.** The primary PR-AUC is
0.801 at a 3.56% base rate (n = 1,601). The sensitivity PR-AUC is about 0.33
at 1.53% (n = 1,568). In lift they are the same result.

## 2. The Phase 12 dominance window (16 to 23 Nov)

| Template excluded by | Launches | Losses | Base rate | Frozen v1 | Refit on live data |
|---|---:|---:|---:|---:|---:|
| The registered band (as reported) | 3,054 | 78 | 2.55% | **5.7×** [3.6, 8.6] | **19.9×** [15.5, 24.3] |
| The mechanism family | 3,027 | 51 | 1.68% | **4.1×** [1.3, 8.1] | **12.7×** [7.4, 20.8] |

- **Frozen v1's reported 5.7× becomes 4.1×.**
- **The dominance refit's 19.9× becomes 12.7×.** That refit was trained on
  live data before 16 Nov, when the variant barely existed. Unlike
  `buyer-loss-live-1`, it leans on the variant.
- **Both reported figures are in the submitted material.** They are
  disclosed here and in the defence pack.

## 3. C4 calibration without the template

| Excluded by | Version | Brier | ECE | Mean predicted | Observed | Lift |
|---|---|---:|---:|---:|---:|---:|
| Registered band | Raw | 0.0145 | 0.016 | 4.5% | 3.56% | 21.0× |
| | Calibrated | 0.0153 | 0.019 | 5.5% | 3.56% | 20.3× |
| Mechanism family | Raw | 0.0139 | 0.015 | 2.9% | 1.53% | 22.7× |
| | Calibrated | 0.0155 | 0.021 | 3.7% | 1.53% | 17.7× |

The C4 conclusion is unchanged. Without the template, the raw model is
already calibrated, and isotonic scaling makes it slightly worse.

## 4. Day against night: cannot be answered on current data

**With the mechanism family excluded,** the C2 test window has these losses:

| Hours (PKT) | Launches | Losses |
|---|---:|---:|
| 00 to 06 | 111 | 2 |
| 06 to 12 | 400 | 6 |
| 12 to 18 | 469 | 1 |
| 18 to 24 | 588 | 15 |

- **No comparison between blocks is meaningful** with 1 to 15 losses in
  each, so none is presented.
- **The test could not detect a night effect,** because the test window
  is 94% daytime. That is different from finding that night coverage does
  not help, which is not supported.

**When it becomes answerable** (estimate from the live record):
- About 3,000 launches a week fall in 00:00 to 06:00 PKT.
- About half are scoreable, and about 27% of those are the template.
- That leaves about 1,100 template-free night launches a week. At their 1.5%
  loss rate, that is about 17 losses a week.
- **Trigger: 50 exactly labelled, template-free night losses.** That is
  about the daytime count in C2's primary window. Reaching it takes **three
  weeks of stable overnight logging** on an always-on host, plus about five
  days for the resolver.
- The resolver must take the night launches first (about 1,100 a week).
  That is within its current pace of about 2,000 a week.
- **If the host is always on from 8 Dec 2026, the test is answerable from
  about 3 Jan 2027.**
