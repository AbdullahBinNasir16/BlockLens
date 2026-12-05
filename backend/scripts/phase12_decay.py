"""Phase 12, post hoc (2026-12-05): how stale can the training data be?

    python -m scripts.phase12_decay   # -> reports/decay_cadence.json,
                                      #    report/figures/generated/fig13_cadence.{pdf,svg}

Two designs on the live record. Each holds one axis fixed.

A. **Fixed test window, varying training recency.** This is the cadence
   question.
   - Test: launches from 20 Nov 00:00 to 24 Nov 00:00 UTC, without the
     Phase 11 family.
   - Train: four-day windows ending 0, 14, 18, 22 and 26 days before the
     test. Windows ending inside the hole (6 to 16 Nov) are unusable.
   - Every window is subsampled to the smallest window's size, so recency is
     not confused with training-set size.
   - The subsample is drawn `DRAWS` times; predictions are averaged over the
     draws.
   - Because the test set is fixed, raw AP and lift rank the points the
     same way.
B. **Fixed training window, varying test recency.** This is the frozen-decay
   question.
   - Train once on 21 to 25 Oct.
   - Test on each later four-day window, without the family.
   - Lift is over each window's own base rate, which moves.

Shared settings:
- Learner and features: `phase5_model.boosting()` on the 23 v1 features as
  logged.
- Training uses every launch in its window, the family included, as the
  Phase 12 refit did. Design A is also run with the family removed from
  training (`design_a_family_excluded_from_training`). The family appears
  from 3 Nov, so only the two recent windows contain it; removing it leaves
  every window with a similar number of losses.
- The family is excluded from every evaluated window.
- Rows: valid, timely, resolved by `LIVE_RESOLVED_BY`.
- Intervals: bootstrap 95% over the evaluated launches, 2,000 resamples,
  seed `SEEDS.phase12`.

The hole: launches from 6 to 16 Nov fail `resolver.VALID_SQL`. Over those
days the scorer was mistiming blocks (DECISIONS.md, 2026-11-16).
"""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np
from sklearn.metrics import average_precision_score

from blocklens.config import SEEDS
from scripts import make_figures as mf
from scripts.phase5_model import boosting, matrix
from scripts.phase12_dominance import live_rows

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "reports" / "decay_cadence.json"
DAY = timedelta(days=1)
WIN = 4 * DAY
TEST_A = (datetime(2026, 11, 20, tzinfo=timezone.utc), datetime(2026, 11, 24, tzinfo=timezone.utc))
STALE_DAYS = [0, 14, 18, 22, 26]
# A second fixed test window, inside the earlier stretch of clean data:
# does staleness cost anything when no market change falls in between?
TEST_A2 = (datetime(2026, 11, 2, tzinfo=timezone.utc), datetime(2026, 11, 6, tzinfo=timezone.utc))
HOLE = (datetime(2026, 11, 6, tzinfo=timezone.utc), datetime(2026, 11, 16, 6, 30, tzinfo=timezone.utc))
TRAIN_B = (datetime(2026, 10, 21, tzinfo=timezone.utc), datetime(2026, 10, 25, tzinfo=timezone.utc))
TESTS_B = [datetime(2026, 10, 25, tzinfo=timezone.utc), datetime(2026, 10, 29, tzinfo=timezone.utc),
           datetime(2026, 11, 2, tzinfo=timezone.utc), datetime(2026, 11, 16, 6, 30, tzinfo=timezone.utc),
           datetime(2026, 11, 20, tzinfo=timezone.utc)]
DRAWS = 20
BOOT = 2000


def window(rows, lo, hi, family=None):
    return [r for r in rows if lo <= r["launch"] < hi and (family is None or r["family"] == family)]


def boot_ci(y, p, rng) -> list[float]:
    n, vals = len(y), []
    for _ in range(BOOT):
        i = rng.integers(0, n, n)
        if 0 < y[i].sum() < n:
            vals.append(average_precision_score(y[i], p[i]))
    return [round(float(np.percentile(vals, 2.5)), 4), round(float(np.percentile(vals, 97.5)), 4)]


def point(ap, ci, base) -> dict:
    return {"ap": round(ap, 4), "ap_ci": ci, "base_rate": round(base, 4),
            "lift": round(ap / base, 2), "lift_ci": [round(ci[0] / base, 2), round(ci[1] / base, 2)]}


def design_a(rows, names, rng, train_family: bool = True, test_win=TEST_A, stale=STALE_DAYS) -> dict:
    test = window(rows, *test_win, family=False)
    y = np.array([r["t2"] for r in test])
    base = float(y.mean())
    wins = []
    for d in stale:
        hi = test_win[0] - d * DAY
        lo = max(hi - WIN, HOLE[1]) if hi > HOLE[1] else hi - WIN   # never reach into the hole
        wins.append((d, lo, hi, window(rows, lo, hi, family=None if train_family else False)))
    size = min(len(w[3]) for w in wins)
    pts = []
    for d, lo, hi, tr in wins:
        draw_rng = np.random.default_rng(SEEDS.phase12 + d)
        preds = []
        for _ in range(DRAWS):
            sub = [tr[i] for i in sorted(draw_rng.choice(len(tr), size, replace=False))]
            m = boosting().fit(matrix(sub, names), np.array([r["t2"] for r in sub]))
            preds.append(m.predict_proba(matrix(test, names))[:, 1])
        p = np.mean(preds, axis=0)
        ap = float(average_precision_score(y, p))
        pts.append({"days_stale": d, "train": {"from": lo.isoformat(), "to": hi.isoformat(), "launches": len(tr),
                    "losses": int(sum(r["t2"] for r in tr)), "subsampled_to": size,
                    "family_launches": sum(r["family"] for r in tr)}, **point(ap, boot_ci(y, p, rng), base)})
    return {"test": {"from": test_win[0].isoformat(), "to": test_win[1].isoformat(), "launches": len(test),
                     "losses": int(y.sum()), "base_rate": round(base, 4)}, "points": pts}


def design_b(rows, names, rng) -> dict:
    tr = window(rows, *TRAIN_B)
    m = boosting().fit(matrix(tr, names), np.array([r["t2"] for r in tr]))
    pts = []
    for lo in TESTS_B:
        hi = lo + WIN if lo.hour == 0 else datetime(2026, 11, 20, tzinfo=timezone.utc)
        te = window(rows, lo, hi, family=False)
        y = np.array([r["t2"] for r in te])
        p = m.predict_proba(matrix(te, names))[:, 1]
        base = float(y.mean())
        pts.append({"test": {"from": lo.isoformat(), "to": hi.isoformat(), "launches": len(te), "losses": int(y.sum())},
                    "days_after_train": round((lo - TRAIN_B[1]) / DAY, 1),
                    **point(float(average_precision_score(y, p)), boot_ci(y, p, rng), base)})
    return {"train": {"from": TRAIN_B[0].isoformat(), "to": TRAIN_B[1].isoformat(), "launches": len(tr),
                      "losses": int(sum(r["t2"] for r in tr))}, "points": pts}


def _points(ax, xs, pts, i, label, dx=0.0):
    s = mf.SERIES[i]
    x = [v + dx for v in xs]
    ax.errorbar(x, [p["lift"] for p in pts],
                yerr=[[p["lift"] - p["lift_ci"][0] for p in pts], [p["lift_ci"][1] - p["lift"] for p in pts]],
                color=s["color"], marker=s["marker"], linestyle="none", capsize=2.5, elinewidth=0.9,
                markersize=5, label=label)


def _hole(ax, lo, hi, text, y=0.55):
    ax.axvspan(lo, hi, color="#eeeeee", zorder=0)
    ax.text((lo + hi) / 2, ax.get_ylim()[1] * y, text, ha="center", va="center", fontsize=6.3, color=mf.INK)


def figure(a: dict, a2: dict, a3: dict, b: dict) -> None:
    plt = mf.plt
    fig, (ax1, ax2, ax3) = plt.subplots(1, 3, figsize=(mf.WIDTH, 3.4), gridspec_kw={"width_ratios": [1.5, 0.8, 1.3]})
    # (a) fixed test 20-23 Nov
    xs = [p["days_stale"] for p in a["points"]]
    _points(ax1, xs, a["points"], 0, "incl. family", dx=-0.5)
    _points(ax1, xs, a2["points"], 1, "excl. family", dx=0.5)
    for x, p, q in zip(xs, a["points"], a2["points"]):
        ax1.annotate(f"{p['train']['losses']} | {q['train']['losses']}", (x, max(p["lift_ci"][1], q["lift_ci"][1])),
                     textcoords="offset points", xytext=(0, 3), ha="center", fontsize=6)
    t = a["test"]
    ax1.set_title(f"(a) fixed test 20-23 Nov\nn={t['launches']}, {t['losses']} losses, base {t['base_rate']:.1%}",
                  fontsize=7.5)
    ax1.set_xlabel("training data age (days before test)", fontsize=7.5)
    ax1.set_ylabel("lift = PR-AUC / base rate")
    ax1.set_ylim(0, 33)
    ax1.set_xlim(29, -3)
    _hole(ax1, 13, 1.5, "no usable\ntraining\nwindow:\nblock-time\nbug,\n6-16 Nov", y=0.62)
    ax1.legend(loc="lower center", bbox_to_anchor=(0.68, 0.03), fontsize=5.8, handletextpad=0.2,
               borderaxespad=0.2, title="training window\n(labels: training\nlosses, incl. | excl.)",
               title_fontsize=5.6)
    # (b) fixed test 2-5 Nov
    xs3 = [p["days_stale"] for p in a3["points"]]
    _points(ax2, xs3, a3["points"], 1, "training excl. family")
    for x, p in zip(xs3, a3["points"]):
        ax2.annotate(f"{p['train']['losses']}", (x, p["lift_ci"][1]), textcoords="offset points", xytext=(0, 3),
                     ha="center", fontsize=6)
    t = a3["test"]
    ax2.set_title(f"(b) fixed test 2-5 Nov\nn={t['launches']}, {t['losses']} losses\nbase {t['base_rate']:.1%}", fontsize=7.5)
    ax2.set_xlabel("training data age (days)", fontsize=7.5)
    ax2.set_ylim(0, 33)
    ax2.set_xlim(10, -2)
    # (c) fixed training window, later tests
    xb = [p["days_after_train"] for p in b["points"]]
    _points(ax3, xb, b["points"], 2, "frozen model")
    for x, p in zip(xb, b["points"]):
        ax3.annotate(f"{p['test']['launches']}/{p['test']['losses']}\n{p['base_rate']:.1%}",
                     (x, p["lift_ci"][1]), textcoords="offset points", xytext=(0, 3), ha="center", fontsize=5.8)
    ax3.set_title("(c) trained 21-24 Oct, then frozen\nn=2,870, 46 losses", fontsize=7.5)
    ax3.set_xlabel("days after training window", fontsize=7.5)
    ax3.set_ylim(0, 33)
    ax3.set_xlim(-3, 30)
    _hole(ax3, (HOLE[0] - TRAIN_B[1]) / DAY, (HOLE[1] - TRAIN_B[1]) / DAY, "no usable\ntest\nwindow:\nblock-\ntime\nbug", y=0.82)
    for ax in (ax1, ax2, ax3):
        ax.axhline(1, color=mf.GREY, linewidth=0.9, linestyle="--")
    ax3.text(29.5, 1.4, "random = 1", fontsize=6, color=mf.GREY, ha="right")
    fig.tight_layout(w_pad=0.6)
    fig.savefig(OUT.with_suffix(".png"), dpi=170)
    mf.save(fig, "fig13_cadence", "Training-data age and frozen decay on the live record",
            "Lift is PR-AUC over the evaluated window's own base rate, with a bootstrap 95% interval. The 3 Nov "
            "scam family is excluded from every evaluated window. (a) and (b) hold the test window fixed and vary "
            "the age of a four-day training window, subsampled to equal size; labels give training losses. (c) holds "
            "the training window fixed; labels give each test window's launches/losses and base rate. Launches from 6 to 16 Nov are unusable: the scorer mistimed blocks before the 16 Nov fix.")


def main() -> None:
    rows = live_rows()
    names = sorted(k for k in rows[0] if k.startswith(("t_", "g_", "r_")))
    rng = np.random.default_rng(SEEDS.phase12)
    a = design_a(rows, names, rng)
    a2 = design_a(rows, names, rng, train_family=False)
    a3 = design_a(rows, names, rng, train_family=False, test_win=TEST_A2, stale=[0, 4, 8])
    b = design_b(rows, names, rng)
    doc = {"generated_at": datetime.now(timezone.utc).isoformat(), "post_hoc": True,
           "hole": {"from": HOLE[0].isoformat(), "to": HOLE[1].isoformat(),
                    "reason": "launches fail resolver.VALID_SQL: block-time bug before the 16 Nov fix"},
           "design_a_fixed_test": a,
           "design_a_family_excluded_from_training": a2,
           "design_a_earlier_test_window": a3, "design_b_fixed_train": b}
    OUT.write_text(json.dumps(doc, indent=1), encoding="utf8")
    print(json.dumps(doc, indent=1))
    figure(a, a2, a3, b)


if __name__ == "__main__":
    main()
