"""Phase 12b, Part C2: `buyer-loss-live-1`, v1's exact features trained on the live record.

    python -m scripts.phase12b_live_model     # -> reports/live_model_c2.json

The gate was pre-registered (DECISIONS.md, Phase 12b, Part C,
2026-12-05 18:56 UTC). One variable changes against frozen v1: the amount
and the source of the training data. The features stay the same.
- **Test:** valid, timely, scored live launches from 20 Nov 10:00 PKT to
  24 Nov 12:00 PKT, resolved by the registration time, exact labels.
  Primary: without the scam template.
- **Gate:** lift at least +2.0 over frozen v1 on the same launches, and the
  paired bootstrap 95% interval of the PR-AUC difference above zero.

The variants (post-break, class weights) are reported, not gated. The
recovered-rows variant runs in `phase12b_recovered_gate.py` once the
recovery is in.
"""
from __future__ import annotations

import json
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np
from sklearn.metrics import average_precision_score
from sklearn.utils.class_weight import compute_sample_weight
from sqlalchemy import text

from blocklens.config import SEEDS
from blocklens.live import resolver as rv
from blocklens.store.db import session_factory
from scripts.phase5_model import boosting
from scripts.phase11_posthoc import FAMILY_SQL
from scripts.phase12_track_d import matrix

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "reports" / "live_model_c2.json"
PKT = timezone(timedelta(hours=5))
# Registered at 10:00 PKT, which the leak audit found inside a scorer outage
# (20 Nov 06:50:46 to 20:18:50 PKT). Moved to just before the outage begins, so
# the boundary sits outside it. No timely launch falls between the two, and the
# re-run is checked to give an identical split (reports/leak_audit.json, check 5).
REGISTERED_BOUNDARY = datetime(2026, 11, 20, 10, 0, tzinfo=PKT)
BOUNDARY = datetime(2026, 11, 20, 6, 50, tzinfo=PKT)
TEST_END = datetime(2026, 11, 24, 12, 0, tzinfo=PKT)
RESOLVED_BY = "2026-12-05T18:56:00+00:00"
BREAK = datetime(2026, 11, 2, tzinfo=timezone.utc)
GATE_LIFT = 2.0
AUDIT_LIFT, AUDIT_GAIN = 30.0, 20.0
BOOT = 2000


def rows() -> list[dict]:
    with session_factory()() as s:
        q = s.execute(text(f"""
            select token_address, launch_ts, risk, buyer_loss, features, coalesce({FAMILY_SQL}, false)
            from live_prediction
            where chain = 'base' and status = 'scored' and buyer_loss is not null and features is not null
              and scored_at <= launch_ts + interval '6 hours' and {rv.VALID_SQL}
              and resolved_6h_at <= cast(:a as timestamptz) and launch_ts < :end
            order by launch_ts, token_address, pool_key
        """), {"a": RESOLVED_BY, "end": TEST_END, **rv.VALID_PARAMS}).all()
    out = []
    for tok, lt, risk, y, f, fam in q:
        f = f if isinstance(f, dict) else json.loads(f)
        out.append({"token": tok, "launch": lt, "risk": float(risk), "t2": int(bool(y)), "family": bool(fam), **f})
    return out


def hours(rs) -> dict:
    c = Counter(r["launch"].astimezone(PKT).hour // 6 for r in rs)
    n = len(rs)
    return {f"{h * 6:02d}-{h * 6 + 6:02d} PKT": round(c[h] / n, 3) for h in range(4)} | {"n": n}


def side(rs) -> dict:
    y = [r["t2"] for r in rs]
    return {"launches": len(rs), "losses": int(sum(y)), "base_rate": round(float(np.mean(y)), 4),
            "from": min(r["launch"] for r in rs).isoformat(), "to": max(r["launch"] for r in rs).isoformat(),
            "template_launches": sum(r["family"] for r in rs)}


def paired_ci(y, a, b, rng) -> list[float]:
    n, d = len(y), []
    for _ in range(BOOT):
        i = rng.integers(0, n, n)
        if 0 < y[i].sum() < n:
            d.append(average_precision_score(y[i], a[i]) - average_precision_score(y[i], b[i]))
    return [round(float(np.percentile(d, 2.5)), 4), round(float(np.percentile(d, 97.5)), 4)]


def fit(train, names, weighted=False):
    y = np.array([r["t2"] for r in train])
    m = boosting()
    m.fit(matrix(train, names), y, sample_weight=compute_sample_weight("balanced", y) if weighted else None)
    return m


def main() -> None:
    rs = rows()
    names = sorted(k for k in rs[0] if k.startswith(("t_", "g_", "r_")))
    assert len(names) == 23, names
    train = [r for r in rs if r["launch"] < BOUNDARY]
    test = [r for r in rs if BOUNDARY <= r["launch"] < TEST_END]
    prim = [r for r in test if not r["family"]]
    yp = np.array([r["t2"] for r in prim])
    yf = np.array([r["t2"] for r in test])
    base_p, base_f = float(yp.mean()), float(yf.mean())
    rng = np.random.default_rng(SEEDS.phase12)

    v1_p = np.array([r["risk"] for r in prim])
    v1_f = np.array([r["risk"] for r in test])
    models = {
        "primary_all_data_unweighted": (train, False),
        "post_break_only": ([r for r in train if r["launch"] >= BREAK], False),
        "class_weighted": (train, True),
    }
    res = {}
    for k, (tr, w) in models.items():
        m = fit(tr, names, w)
        pp, pf = m.predict_proba(matrix(prim, names))[:, 1], m.predict_proba(matrix(test, names))[:, 1]
        ap_p, ap_f = float(average_precision_score(yp, pp)), float(average_precision_score(yf, pf))
        res[k] = {"train": side(tr), "train_hours": hours(tr),
                  "primary": {"pr_auc": round(ap_p, 4), "lift": round(ap_p / base_p, 2)},
                  "full": {"pr_auc": round(ap_f, 4), "lift": round(ap_f / base_f, 2)},
                  "vs_frozen_v1_primary_ci": paired_ci(yp, pp, v1_p, rng)}
    v1ap_p, v1ap_f = float(average_precision_score(yp, v1_p)), float(average_precision_score(yf, v1_f))
    prim_res = res["primary_all_data_unweighted"]
    gain = prim_res["primary"]["lift"] - round(v1ap_p / base_p, 2)
    ci = prim_res["vs_frozen_v1_primary_ci"]
    doc = {
        "generated_at": datetime.now(timezone.utc).isoformat(), "model": "buyer-loss-live-1",
        "registered": "DECISIONS.md, Phase 12b, Part C, 2026-12-05 18:56 UTC",
        "boundary": BOUNDARY.isoformat(), "test_end": TEST_END.isoformat(), "resolved_by": RESOLVED_BY,
        "test_primary": side(prim), "test_full": side(test), "test_hours": hours(test),
        "frozen_v1": {"primary": {"pr_auc": round(v1ap_p, 4), "lift": round(v1ap_p / base_p, 2)},
                      "full": {"pr_auc": round(v1ap_f, 4), "lift": round(v1ap_f / base_f, 2)}},
        "models": res,
        "gate": {"lift_gain": round(gain, 2), "min_lift_gain": GATE_LIFT, "pr_auc_diff_ci": ci,
                 "passes": bool(gain >= GATE_LIFT and ci[0] > 0),
                 "leak_audit_required": bool(prim_res["primary"]["lift"] > AUDIT_LIFT or gain > AUDIT_GAIN)},
    }
    OUT.write_text(json.dumps(doc, indent=1), encoding="utf8")
    print(json.dumps(doc, indent=1))


if __name__ == "__main__":
    main()
