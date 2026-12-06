"""Phase 12b: do recovered launches help `buyer-loss-live-1`? (registered rule, Part C)

    python -m scripts.phase12b_recovered_gate   # -> reports/recovered_gate.json

As registered (DECISIONS.md, Phase 12b, Part C, 2026-12-05 18:56 UTC):
- Recovered rows launched before the boundary are added to the primary
  model's training set.
- The comparison is on the same exactly labelled test window. Recovered
  rows are never tested on.
- They are kept only if the PR-AUC gain over the primary model is positive
  with its paired bootstrap 95% interval above zero. Otherwise they are
  reported and dropped.

**Labels:** a recovered row uses its exact label where one was resolved,
otherwise the pool-price proxy. The count of each is reported.

**Proxy noise:** measured on the exact-resolved recovered rows, as agreement
and loss recall against the exact label.
"""
from __future__ import annotations

import json
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
from sklearn.metrics import average_precision_score
from sqlalchemy import text

from blocklens.config import SEEDS
from blocklens.store.db import session_factory
from scripts.phase12_track_d import matrix
from scripts.phase12b_live_model import BOUNDARY, PKT, TEST_END, fit, hours, paired_ci, rows

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "reports" / "recovered_gate.json"


def recovered() -> tuple[list[dict], dict]:
    with session_factory()() as s:
        q = s.execute(text("""
            select token_address, launch_ts, features, buyer_loss_proxy, buyer_loss_exact, sample_stratum
            from recovered_launch
            where is_recovered and status = 'recovered' and features is not null
              and (buyer_loss_proxy is not null or buyer_loss_exact is not null)
              and launch_ts < :b and as_of_ts < :b
            order by launch_ts, token_address
        """), {"b": BOUNDARY}).all()
        noise = s.execute(text("""
            select count(*), sum((buyer_loss_exact = buyer_loss_proxy)::int),
                   sum(buyer_loss_exact::int), sum((buyer_loss_exact and buyer_loss_proxy)::int),
                   sum(buyer_loss_proxy::int), sum(((not buyer_loss_exact) and buyer_loss_proxy)::int)
            from recovered_launch
            where buyer_loss_exact is not null and buyer_loss_proxy is not null
        """)).one()
    out = []
    for tok, lt, f, yp, ye, st in q:
        f = f if isinstance(f, dict) else json.loads(f)
        out.append({"token": tok, "launch": lt, "t2": int(bool(ye if ye is not None else yp)),
                    "label_source": "resolver_exact" if ye is not None else "pool_price_proxy",
                    "stratum": st, "family": False, **f})
    n, agree, ex_loss, both, px_loss, false_pos = noise
    return out, {"n": n, "agreement": None if not n else round(agree / n, 4),
                 "exact_losses": ex_loss, "proxy_losses": px_loss, "both": both, "proxy_only": false_pos,
                 "loss_recall": None if not ex_loss else round(both / ex_loss, 4)}


def main() -> None:
    rs = rows()
    names = sorted(k for k in rs[0] if k.startswith(("t_", "g_", "r_")))
    train = [r for r in rs if r["launch"] < BOUNDARY]
    test = [r for r in rs if BOUNDARY <= r["launch"] < TEST_END]
    prim = [r for r in test if not r["family"]]
    y = np.array([r["t2"] for r in prim])
    base = float(y.mean())
    rec, noise = recovered()
    m0 = fit(train, names)
    m1 = fit(train + rec, names)
    p0 = m0.predict_proba(matrix(prim, names))[:, 1]
    p1 = m1.predict_proba(matrix(prim, names))[:, 1]
    ap0, ap1 = float(average_precision_score(y, p0)), float(average_precision_score(y, p1))
    ci = paired_ci(y, p1, p0, np.random.default_rng(SEEDS.phase12))
    yf = np.array([r["t2"] for r in test])
    apf0 = float(average_precision_score(yf, m0.predict_proba(matrix(test, names))[:, 1]))
    apf1 = float(average_precision_score(yf, m1.predict_proba(matrix(test, names))[:, 1]))
    doc = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "recovered_rows_used": len(rec), "recovered_losses": sum(r["t2"] for r in rec),
        "label_sources": dict(Counter(r["label_source"] for r in rec)),
        "strata": dict(Counter(r["stratum"] for r in rec)),
        "train_hours_without": hours(train), "train_hours_with": hours(train + rec),
        "test_primary": {"launches": len(prim), "losses": int(y.sum()), "base_rate": round(base, 4)},
        "primary": {"without_recovered": {"pr_auc": round(ap0, 4), "lift": round(ap0 / base, 2)},
                    "with_recovered": {"pr_auc": round(ap1, 4), "lift": round(ap1 / base, 2)},
                    "gain_pr_auc": round(ap1 - ap0, 4), "ci": ci},
        "full_window": {"without_recovered": round(apf0, 4), "with_recovered": round(apf1, 4)},
        "keep_recovered": bool(ap1 - ap0 > 0 and ci[0] > 0),
        "proxy_noise_on_recovered": noise,
    }
    OUT.write_text(json.dumps(doc, indent=1), encoding="utf8")
    print(json.dumps(doc, indent=1))


if __name__ == "__main__":
    main()
