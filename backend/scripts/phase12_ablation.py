"""Phase 12, post hoc (2026-12-05): is Track D redundant with `g_prior_tokens_mean`?

    python -m scripts.phase12_ablation    # -> reports/track_d_ablation.json

Written after Track D failed its gate and after the in-period diagnostic
(`phase12_posthoc_d`) found it redundant. The guess was that the redundancy
is with one v1 feature: `g_prior_tokens_mean`, the early buyers' mean number
of earlier tokens.

Test: drop that feature from v1, then ask whether Track D adds signal over
the remaining 22. The same three designs are used:
- the gate split, fitted before 16 Nov and evaluated on the primary set;
- the in-period time split;
- in-period five-fold cross-validation.
Each reports the gain with its paired bootstrap 95% interval.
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
from scripts.phase12_posthoc_d import SPLIT
from scripts.phase12_track_d import FEATS_OUT, matrix, paired_ci

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "reports" / "track_d_ablation.json"
DROP = "g_prior_tokens_mean"


def fit_predict(train, test, names):
    m = boosting().fit(matrix(train, names), np.array([r["t2"] for r in train]))
    return m.predict_proba(matrix(test, names))[:, 1]


def compare(y, preds: dict, rng) -> dict:
    ap = {k: round(float(average_precision_score(y, p)), 4) for k, p in preds.items()}
    return {"pr_auc": ap,
            "gain_track_d_over_v1": round(ap["v1_plus_d"] - ap["v1"], 4),
            "gain_track_d_over_v1_minus_g": round(ap["v1_minus_g_plus_d"] - ap["v1_minus_g"], 4),
            "ci_over_v1_minus_g": paired_ci(y, preds["v1_minus_g_plus_d"], preds["v1_minus_g"], rng),
            "cost_of_dropping_g": round(ap["v1_minus_g"] - ap["v1"], 4)}


def main() -> None:
    f = pd.read_csv(FEATS_OUT).set_index("token")[wq.FEATURES].to_dict("index")
    rows = live_rows()
    for r in rows:
        r.update({k: (None if pd.isna(v) else v) for k, v in f[r["token"]].items()})
    v1 = sorted(k for k in rows[0] if k.startswith(("t_", "g_", "r_")))
    assert DROP in v1
    v1g = [n for n in v1 if n != DROP]
    sets = {"v1": v1, "v1_plus_d": v1 + wq.FEATURES, "v1_minus_g": v1g, "v1_minus_g_plus_d": v1g + wq.FEATURES}
    rng = np.random.default_rng(SEEDS.phase12)
    out: dict = {"generated_at": datetime.now(timezone.utc).isoformat(), "post_hoc": True, "dropped": DROP}

    train = [r for r in rows if r["launch"] < rv.FIX_DEPLOYED_AT]
    test = [r for r in rows if r["launch"] >= rv.FIX_DEPLOYED_AT]
    prim = [r for r in test if not r["family"]]
    y = np.array([r["t2"] for r in prim])
    out["gate_split"] = {"eval": {"launches": len(prim), "losses": int(y.sum())},
                         **compare(y, {k: fit_predict(train, prim, n) for k, n in sets.items()}, rng)}

    tr = [r for r in test if r["launch"] < SPLIT]
    te = [r for r in test if r["launch"] >= SPLIT and not r["family"]]
    y = np.array([r["t2"] for r in te])
    out["in_period_time_split"] = {"eval": {"launches": len(te), "losses": int(y.sum())},
                                   **compare(y, {k: fit_predict(tr, te, n) for k, n in sets.items()}, rng)}

    y_all = np.array([r["t2"] for r in test])
    oof = {k: np.zeros(len(test)) for k in sets}
    for a, b in StratifiedKFold(5, shuffle=True, random_state=SEEDS.phase12).split(np.zeros(len(test)), y_all):
        ra, rb = [test[i] for i in a], [test[i] for i in b]
        for k, n in sets.items():
            oof[k][b] = fit_predict(ra, rb, n)
    keep = np.array([not r["family"] for r in test])
    out["in_period_cv5"] = {"eval": {"launches": int(keep.sum()), "losses": int(y_all[keep].sum())},
                            **compare(y_all[keep], {k: v[keep] for k, v in oof.items()}, rng)}
    OUT.write_text(json.dumps(out, indent=1), encoding="utf8")
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
