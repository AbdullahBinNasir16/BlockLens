"""Phase 12, post hoc (2026-12-05): does Track D help when fitted *in* the test period?

    python -m scripts.phase12_posthoc_d    # -> reports/track_d_in_period.json

Written after Track D failed its gate. The gate result stands; this is a
separate diagnostic. It asks whether the features carry signal at all in
the test period (pointing to non-stationarity), or carry nothing.

Two designs, both inside the test period (launched 16 to 23 Nov), each with
and without Track D:
1. Time split: fit on launches before 20 Nov 00:00 UTC; evaluate on the
   later launches without the Phase 11 family.
2. Five-fold cross-validation over the whole test period, stratified, with
   a fixed seed; the pooled out-of-fold predictions are evaluated without
   the family. Random folds mix time, so this is the weaker design.

Features: the 23 v1 features plus the per-launch Track D features from
`reports/track_d_features.csv.gz` (the corrected run, with as-of history).
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import average_precision_score
from sklearn.model_selection import StratifiedKFold

from blocklens.config import SEEDS
from blocklens.live import resolver as rv
from blocklens.model import wallet_quality as wq
from scripts.phase5_model import boosting
from scripts.phase12_dominance import live_rows
from scripts.phase12_track_d import FEATS_OUT, matrix, paired_ci

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "reports" / "track_d_in_period.json"
SPLIT = datetime(2026, 11, 20, tzinfo=timezone.utc)


def main() -> None:
    f = pd.read_csv(FEATS_OUT).set_index("token")[wq.FEATURES].to_dict("index")
    rows = [r for r in live_rows() if r["launch"] >= rv.FIX_DEPLOYED_AT]
    for r in rows:
        r.update({k: (None if pd.isna(v) else v) for k, v in f[r["token"]].items()})
    v1 = sorted(k for k in rows[0] if k.startswith(("t_", "g_", "r_")))
    sets = {"v1_23": v1, "v1_23_plus_track_d": v1 + wq.FEATURES}
    y_all = np.array([r["t2"] for r in rows])
    rng = np.random.default_rng(SEEDS.phase12)
    out: dict = {"generated_at": datetime.now(timezone.utc).isoformat(), "post_hoc": True}

    # 1. time split
    tr = [r for r in rows if r["launch"] < SPLIT]
    te = [r for r in rows if r["launch"] >= SPLIT and not r["family"]]
    yte = np.array([r["t2"] for r in te])
    p = {k: boosting().fit(matrix(tr, n), np.array([r["t2"] for r in tr])).predict_proba(matrix(te, n))[:, 1]
         for k, n in sets.items()}
    out["time_split"] = {
        "train": {"launches": len(tr), "losses": int(sum(r["t2"] for r in tr))},
        "eval_without_family": {"launches": len(te), "losses": int(yte.sum()), "base_rate": round(float(yte.mean()), 4)},
        "pr_auc": {k: round(float(average_precision_score(yte, v)), 4) for k, v in p.items()},
        "gain_ci": paired_ci(yte, p["v1_23_plus_track_d"], p["v1_23"], rng)}
    out["time_split"]["gain"] = round(out["time_split"]["pr_auc"]["v1_23_plus_track_d"] - out["time_split"]["pr_auc"]["v1_23"], 4)

    # 2. five-fold CV over the test period
    oof = {k: np.zeros(len(rows)) for k in sets}
    for tri, tei in StratifiedKFold(5, shuffle=True, random_state=SEEDS.phase12).split(np.zeros(len(rows)), y_all):
        a = [rows[i] for i in tri]
        b = [rows[i] for i in tei]
        for k, n in sets.items():
            oof[k][tei] = boosting().fit(matrix(a, n), y_all[tri]).predict_proba(matrix(b, n))[:, 1]
    keep = np.array([not r["family"] for r in rows])
    yk = y_all[keep]
    out["cv5"] = {
        "launches": len(rows), "eval_without_family": {"launches": int(keep.sum()), "losses": int(yk.sum())},
        "pr_auc": {k: round(float(average_precision_score(yk, v[keep])), 4) for k, v in oof.items()},
        "gain_ci": paired_ci(yk, oof["v1_23_plus_track_d"][keep], oof["v1_23"][keep], rng)}
    out["cv5"]["gain"] = round(out["cv5"]["pr_auc"]["v1_23_plus_track_d"] - out["cv5"]["pr_auc"]["v1_23"], 4)
    OUT.write_text(json.dumps(out, indent=1), encoding="utf8")
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
