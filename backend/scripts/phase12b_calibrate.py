"""Phase 12b, C4: calibrate `buyer-loss-live-1`, judged on the untouched test window.

    python -m scripts.phase12b_calibrate   # -> reports/live_model_c4.json,
                                           #    report/figures/generated/fig14_reliability.{pdf,svg}

As registered (DECISIONS.md, Phase 12b, Part C, 2026-12-05 18:56 UTC):
- **Fit:** the C2 primary model on the training set without its last
  72 hours.
- **Choose:** Platt against isotonic scaling, on those 72 hours. The choice
  is made by 2-fold time-ordered cross-validation inside the slice, on
  Brier score, so the slice is not used to both fit and choose. The winner
  is then fitted on the whole slice.
- **Report:** the test window (full, and without the template), before and
  after.
  - Brier score.
  - Mean predicted against observed.
  - Ten-bin reliability (equal width).
  - Expected calibration error (ECE).
  - PR-AUC, to show that calibration leaves the ranking as it was.

Frozen v1 is reported on the same launches for reference.
"""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np
from sklearn.isotonic import IsotonicRegression
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, brier_score_loss

from scripts import make_figures as mf
from scripts.phase12_track_d import matrix
from scripts.phase12b_live_model import BOUNDARY, TEST_END, fit, rows

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "reports" / "live_model_c4.json"
SLICE = timedelta(hours=72)


def logit(p):
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return np.log(p / (1 - p))


class Platt:
    def fit(self, p, y):
        self.m = LogisticRegression(C=1e6).fit(logit(p).reshape(-1, 1), y)
        return self

    def predict(self, p):
        return self.m.predict_proba(logit(p).reshape(-1, 1))[:, 1]


class Iso:
    def fit(self, p, y):
        self.m = IsotonicRegression(out_of_bounds="clip", y_min=0, y_max=1).fit(p, y)
        return self

    def predict(self, p):
        return self.m.predict(p)


def reliability(p, y, bins=10) -> dict:
    edges = np.linspace(0, 1, bins + 1)
    idx = np.clip(np.digitize(p, edges) - 1, 0, bins - 1)
    out, ece = [], 0.0
    for b in range(bins):
        m = idx == b
        if m.sum():
            out.append({"bin": f"{edges[b]:.1f}-{edges[b + 1]:.1f}", "n": int(m.sum()),
                        "mean_predicted": round(float(p[m].mean()), 4), "observed": round(float(y[m].mean()), 4)})
            ece += m.sum() / len(p) * abs(p[m].mean() - y[m].mean())
    return {"bins": out, "ece": round(float(ece), 4)}


def summary(p, y) -> dict:
    return {"n": int(len(y)), "losses": int(y.sum()), "brier": round(float(brier_score_loss(y, p)), 4),
            "brier_constant": round(float(brier_score_loss(y, np.full(len(y), y.mean()))), 4),
            "mean_predicted": round(float(p.mean()), 4), "observed": round(float(y.mean()), 4),
            "pr_auc": round(float(average_precision_score(y, p)), 4), **reliability(p, y)}


def main() -> None:
    rs = rows()
    names = sorted(k for k in rs[0] if k.startswith(("t_", "g_", "r_")))
    train = [r for r in rs if r["launch"] < BOUNDARY]
    cut = max(r["launch"] for r in train) - SLICE
    fit_set = [r for r in train if r["launch"] < cut]
    cal = [r for r in train if r["launch"] >= cut]
    test = [r for r in rs if BOUNDARY <= r["launch"] < TEST_END]
    m = fit(fit_set, names)
    pc = m.predict_proba(matrix(cal, names))[:, 1]
    yc = np.array([r["t2"] for r in cal])
    half = len(cal) // 2                      # time-ordered: rows() is sorted by launch
    choice = {}
    for name, C in (("platt", Platt), ("isotonic", Iso)):
        a = brier_score_loss(yc[half:], C().fit(pc[:half], yc[:half]).predict(pc[half:]))
        b = brier_score_loss(yc[:half], C().fit(pc[half:], yc[half:]).predict(pc[:half]))
        choice[name] = round(float((a + b) / 2), 5)
    best = min(choice, key=choice.get)
    calib = (Platt if best == "platt" else Iso)().fit(pc, yc)

    parts = {"full": test, "without_template": [r for r in test if not r["family"]]}
    res = {}
    for k, rs_ in parts.items():
        y = np.array([r["t2"] for r in rs_])
        raw = m.predict_proba(matrix(rs_, names))[:, 1]
        res[k] = {"raw": summary(raw, y), "calibrated": summary(calib.predict(raw), y),
                  "frozen_v1": summary(np.array([r["risk"] for r in rs_]), y)}
    doc = {"generated_at": datetime.now(timezone.utc).isoformat(), "model": "buyer-loss-live-1",
           "fit_set": {"launches": len(fit_set), "losses": int(sum(r["t2"] for r in fit_set)),
                       "to": cut.isoformat()},
           "calibration_slice": {"launches": len(cal), "losses": int(yc.sum()), "from": cut.isoformat()},
           "choice_cv_brier": choice, "chosen": best, "test": res}
    OUT.write_text(json.dumps(doc, indent=1), encoding="utf8")
    print(json.dumps({k: v for k, v in doc.items() if k != "test"}, indent=1))
    for k, v in res.items():
        print(k, {s: {x: v[s][x] for x in ("brier", "brier_constant", "mean_predicted", "observed", "ece", "pr_auc")}
                  for s in v})
    figure(res)


def figure(res) -> None:
    plt = mf.plt
    fig, axes = plt.subplots(1, 2, figsize=(mf.WIDTH, 3.0))
    for ax, (k, v) in zip(axes, res.items()):
        ax.plot([0, 1], [0, 1], color=mf.GREY, linestyle="--", linewidth=0.9)
        for i, (s, lab) in enumerate((("raw", "before"), ("calibrated", "after"), ("frozen_v1", "frozen v1"))):
            b = v[s]["bins"]
            mf.line(ax, [x["mean_predicted"] for x in b], [x["observed"] for x in b], i,
                    label=f"{lab} (ECE {v[s]['ece']:.3f})")
        n = v["raw"]["n"]
        ax.set_title(f"{'(a) full test window' if k == 'full' else '(b) without the scam template'}\n"
                     f"n={n}, {v['raw']['losses']} losses", fontsize=8)
        ax.set_xlabel("mean predicted", fontsize=8)
        ax.set_xlim(0, 1)
        ax.set_ylim(0, 1)
        ax.legend(fontsize=6.3, loc="lower right" if k == "full" else "upper left")
    axes[0].set_ylabel("observed buyer-loss rate")
    fig.tight_layout()
    fig.savefig(OUT.with_suffix(".png"), dpi=170)
    mf.save(fig, "fig14_reliability", "Calibration of buyer-loss-live-1 on the held-out window",
            "Ten equal-width bins of predicted probability against the observed buyer-loss rate, on the "
            "registered test window (20-24 Nov, exact labels). Before: the boosted model as fitted; after: the "
            "calibrator chosen on the last 72 hours of training data; frozen v1 for reference.")


if __name__ == "__main__":
    main()
