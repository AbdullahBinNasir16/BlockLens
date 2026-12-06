# Two models, two claims (Phase 12b, Part D; 2026-12-07)

**What this covers:** BlockLens has two buyer-loss models. They answer
different questions, and neither replaces the other.

**Serving:** `buyer-loss-v1` is what the live service serves, and it stays
served. Replacing it with `buyer-loss-live-1` is a separate decision, not
part of Phase 12b.

**Numbers:**
- `reports/same_window.json` (`python -m scripts.phase12b_same_window`);
- `reports/family_v2.json` (`python -m scripts.phase12b_family_v2`);
- `reports/live_model_c2.json`;
- `reports/leak_audit.md` (audit: no leak).

**How figures are given:** every figure is lift (PR-AUC divided by the
evaluated window's own base rate), with n, losses and window. The interval
is a 95% bootstrap.

## The two claims

| | **Frozen v1** (`buyer-loss-v1`) | **The full-dataset model** (`buyer-loss-live-1`) |
|---|---|---|
| Trained on | Research sample, Jan to Jul 2026: 593 tokens, 176 losses | The live record, 19 Oct to 20 Nov 2026: 11,770 launches, 821 losses |
| Frozen | 19 Oct 2026, never retrained | 5 Dec 2026, gate registered before the fit |
| Features, learner, label | 23 minute-5 features; `boosting()`; buyer loss at 6 h | The same, unchanged |
| **Its claim** | **The approach generalises forward in time.** A model fitted months earlier, on a different population, still ranks unseen live launches well above random. | **What the approach can do with enough data.** Trained on the real population at its real loss rate, it is tested on thousands of launches. |
| Evidence | 7.7× on the registered window (below); 5.7× on the Phase 12 window, disclosed as 4.1× under the mechanism definition (below) | 22.5× on the registered window, gate passed; 21.7× in the sensitivity analysis |

The two models differ in one thing only: the training data. The features,
learner and label are the same. So the gap between them measures the
training data, not a model change.

## Both on the one registered window

**Window:** the C2 test window, 20 Nov 14:58 to 24 Nov 11:53 PKT.
- **The boundary** was moved to 06:50 PKT on 20 Nov, before the outage,
  after the leak audit. The split is identical (`leak_audit.md` §5).
- **The primary window** excludes the registered template band.
- **The sensitivity window** excludes the mechanism family instead. That
  definition was registered on 2026-12-06 at 11:45 UTC, after the primary
  result was seen, so it is labelled post hoc.

The two windows are always shown together.

| Window | Launches | Losses | Base rate | Frozen v1 | `buyer-loss-live-1` |
|---|---:|---:|---:|---:|---:|
| **Primary:** registered band excluded | 1,601 | 57 | 3.56% | **7.7×** [5.4, 11.0] | **22.5×** [19.7, 24.9] |
| **Sensitivity:** mechanism family excluded (post hoc) | 1,568 | **24** | 1.53% | **3.1×** [1.3, 9.1] | **21.7×** [11.0, 33.6] |

**How to read it:**
- **The comparison is the headline.** On the same launches,
  `buyer-loss-live-1`'s lift does not move between the two windows (22.5×
  to 21.7×). Frozen v1's lift falls by more than half (7.7× to 3.1×).
- **Why v1 falls:** v1 was partly ranking a variant of the template that
  the registered band missed. The new model was not.
- **Caveat:** the sensitivity window has 24 losses, so its intervals are
  wide.
- **The difference holds in both windows.** The paired bootstrap of the
  PR-AUC difference (live-1 minus v1) is +0.430 to +0.594 on the primary
  window, and +0.134 to +0.431 on the sensitivity window.

**PR-AUC is never quoted without its base rate and n:**

| Window | Base rate (n) | Frozen v1 PR-AUC | `buyer-loss-live-1` PR-AUC |
|---|---|---:|---:|
| Primary | 3.56% (1,601) | 0.273 | 0.801 |
| Sensitivity | 1.53% (1,568) | 0.047 | 0.333 |

**The full window, template included** (2,556 launches, 984 losses, base
rate 38.5%):
- `buyer-loss-live-1` scores PR-AUC 0.994 (2.6×), and frozen v1 0.868 (2.3×).
- **These figures are template-dominated.** The template is 955 of those
  2,556 launches and nearly all of their losses, and ranking it is easy.
- They are reported for completeness and never lead.

## Frozen v1 on two windows

**Frozen v1 scores 5.7× on the Phase 12 window and 7.7× on the C2
window.** The same frozen model scores differently on different windows
because the base rate and the mix of launches differ. That is why every
figure carries its window and n.

| Window | Launches | Losses | Base rate | Frozen v1, registered band excluded | Frozen v1, mechanism family excluded |
|---|---:|---:|---:|---:|---:|
| Phase 12 (16 to 23 Nov) | 3,054 | 78 | 2.55% | 5.7× [3.6, 8.6] | 4.1× [1.3, 8.1] (3,027; 51) |
| C2 (20 to 24 Nov) | 1,601 | 57 | 3.56% | 7.7× [5.4, 11.0] | 3.1× [1.3, 9.1] (1,568; 24) |

## Disclosures: corrections to submitted figures

| Date | Figure, as first reported | Where | Corrected | Why |
|---|---|---|---|---|
| Reported 2026-12-05; corrected 2026-12-06 | Frozen v1, **5.7×** [3.6, 8.6] (3,054; 78) | Defence pack row 3, headline claim | **4.1×** [1.3, 8.1] (3,027; 51) | A variant of the template, seeded the same way but with a reserve just under the registered band, was found in the leak audit (2026-12-06). Excluding the template by its mechanism removes it. |
| Reported 2026-12-05; corrected 2026-12-06 | Refit on live data, **19.9×** [15.5, 24.3] (3,054; 78) | Defence pack rows 4 and 12, §5 | **12.7×** [7.4, 20.8] (3,027; 51) | The same variant. That refit was trained before 16 Nov, when the variant barely existed. |
| Reported 2026-12-05; corrected 2026-12-07 | "A market break that cost **about 4×** in lift" | Defence pack §4, §5, §6 | The break depended on 4-day training windows (about 1,600 launches). Two weeks of pre-break live data score about 20× on the same test (C2, post hoc). | `live_model_c2.md`, "Was v1 limited by data or by features?" |

**Where the original figures remain:** they stay in the defence pack's
history (commit `2ef8f94`) and in `dominance_check.json`. The corrected
values are in `family_v2.json`.

> **[Ours to write]** How we present the two models to the examiners, and
> which question each one answers for them.
