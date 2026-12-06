"""Phase 12b: downstream figures re-run with the mechanism family definition (sensitivity).

    python -m scripts.phase12b_family_v2   # -> reports/family_v2.json

`FAMILY_V2_SQL` (DECISIONS, registered 2026-12-06 11:45 UTC): a v4 pool seeded
with exactly 2.0e27 raw units. Every "template excluded" figure is re-run with
that definition, beside the registered band tag. Everything is reported in
lift with its n, losses and base rate. The lift interval is a bootstrap of
PR-AUC divided by the full-sample base rate.

1. **C2 window** (20 to 24 Nov): frozen v1 against `buyer-loss-live-1`.
2. **Phase 12 dominance window** (16 to 23 Nov): frozen v1 (the reported
   5.7x) and the dominance refit (the reported 19.9x).
3. **C4 calibration,** without the template, on the C2 window.
4. **Counts by hour block** on the C2 window, for the day-and-night
   paragraph.
"""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np
from sklearn.metrics import average_precision_score
from sqlalchemy import text

from blocklens.config import SEEDS
from blocklens.store.db import session_factory
from scripts import phase12_dominance as dm
from scripts.phase11_posthoc import FAMILY_V2_SQL
from scripts.phase12_track_d import matrix
from scripts.phase12b_calibrate import SLICE, Iso, Platt, summary
from scripts.phase12b_live_model import BOOT, BOUNDARY, PKT, TEST_END, fit, paired_ci, rows

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "reports" / "family_v2.json"


def v2_tokens() -> set[str]:
    with session_factory()() as s:
        return set(s.execute(text(f"select token_address from live_prediction where chain = 'base' "
                                  f"and features is not null and {FAMILY_V2_SQL}")).scalars().all())


def lift(y, p) -> dict:
    base = float(y.mean())
    a = float(average_precision_score(y, p))
    rng, v = np.random.default_rng(SEEDS.phase12), []
    for _ in range(BOOT):
        i = rng.integers(0, len(y), len(y))
        if 0 < y[i].sum() < len(y):
            v.append(average_precision_score(y[i], p[i]) / base)
    return {"pr_auc": round(a, 4), "lift": round(a / base, 2),
            "lift_ci": [round(float(np.percentile(v, 2.5)), 1), round(float(np.percentile(v, 97.5)), 1)]}


def window(sel, scores: dict) -> dict:
    y = np.array([r["t2"] for r in sel])
    return {"launches": len(sel), "losses": int(y.sum()), "base_rate": round(float(y.mean()), 4),
            **{k: lift(y, f(sel)) for k, f in scores.items()}}


def main() -> None:
    fam2 = v2_tokens()
    doc: dict = {"generated_at": datetime.now(timezone.utc).isoformat(), "definition": FAMILY_V2_SQL,
                 "v2_tokens_in_live_record": len(fam2)}

    # 1. C2 window
    rs = rows()
    names = sorted(k for k in rs[0] if k.startswith(("t_", "g_", "r_")))
    train = [r for r in rs if r["launch"] < BOUNDARY]
    test = [r for r in rs if BOUNDARY <= r["launch"] < TEST_END]
    m = fit(train, names)
    v1 = lambda s: np.array([r["risk"] for r in s])
    l1 = lambda s: m.predict_proba(matrix(s, names))[:, 1]
    band = [r for r in test if not r["family"]]
    mech = [r for r in test if r["token"] not in fam2]
    doc["c2_window"] = {"registered_band": window(band, {"frozen_v1": v1, "live_1": l1}),
                        "mechanism_v2": window(mech, {"frozen_v1": v1, "live_1": l1})}
    y = np.array([r["t2"] for r in mech])
    doc["c2_window"]["mechanism_v2"]["diff_ci_live_minus_v1"] = paired_ci(
        y, l1(mech), v1(mech), np.random.default_rng(SEEDS.phase12))
    doc["c2_window"]["band_rows_not_v2"] = sum(1 for r in test if r["family"] and r["token"] not in fam2)
    doc["c2_window"]["v2_rows_not_band"] = sum(1 for r in test if not r["family"] and r["token"] in fam2)

    # 4. counts by hour block (mechanism definition)
    blocks = {"00-06": (0, 6), "06-12": (6, 12), "12-18": (12, 18), "18-24": (18, 24)}
    doc["c2_hour_blocks_mechanism_v2"] = {
        k: {"launches": sum(1 for r in mech if a <= r["launch"].astimezone(PKT).hour < b),
            "losses": sum(r["t2"] for r in mech if a <= r["launch"].astimezone(PKT).hour < b)}
        for k, (a, b) in blocks.items()}

    # 3. C4 calibration without the template
    cut = max(r["launch"] for r in train) - SLICE
    fit_set = [r for r in train if r["launch"] < cut]
    cal = [r for r in train if r["launch"] >= cut]
    mc = fit(fit_set, names)
    pc, yc = mc.predict_proba(matrix(cal, names))[:, 1], np.array([r["t2"] for r in cal])
    calib = Iso().fit(pc, yc)                    # the registered choice from C4
    c4 = {}
    for k, sel in (("registered_band", band), ("mechanism_v2", mech)):
        yy = np.array([r["t2"] for r in sel])
        raw = mc.predict_proba(matrix(sel, names))[:, 1]
        c4[k] = {s: {x: v[x] for x in ("n", "losses", "brier", "brier_constant", "mean_predicted", "observed",
                                       "ece", "pr_auc")}
                 for s, v in (("raw", summary(raw, yy)), ("calibrated", summary(calib.predict(raw), yy)),
                              ("frozen_v1", summary(v1(sel), yy)))}
        for s in c4[k].values():
            s["lift"] = round(s["pr_auc"] / s["observed"], 2)
    doc["c4_without_template"] = c4

    # 2. Phase 12 dominance window
    lr = dm.live_rows()
    dtrain = [r for r in lr if r["launch"] < dm.rv.FIX_DEPLOYED_AT]
    dtest = [r for r in lr if r["launch"] >= dm.rv.FIX_DEPLOYED_AT]
    dnames = sorted(k for k in lr[0] if k.startswith(("t_", "g_", "r_")))
    dm_model = dm.fit(dtrain, dnames)
    refit = lambda s: dm_model.predict_proba(matrix(s, dnames))[:, 1]
    doc["dominance_window"] = {
        "registered_band": window([r for r in dtest if not r["family"]], {"frozen_v1": v1, "refit": refit}),
        "mechanism_v2": window([r for r in dtest if r["token"] not in fam2], {"frozen_v1": v1, "refit": refit}),
        "reported": {"frozen_v1_lift": 5.7, "refit_lift": 19.9}}

    OUT.write_text(json.dumps(doc, indent=1), encoding="utf8")
    print(json.dumps(doc, indent=1))


if __name__ == "__main__":
    main()
