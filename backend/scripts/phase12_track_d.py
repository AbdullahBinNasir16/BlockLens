"""Phase 12, Track D: wallet quality, evaluated against the pre-registered gate.

    python -m scripts.phase12_track_d     # -> reports/track_d.json, reports/track_d_features.csv.gz

Gate (DECISIONS.md, Phase 12, 2026-12-05 15:37 UTC): with the track added to
the 23 v1 features, PR-AUC on the primary set (live test set without the
Phase 11 family) is at least +0.03 above the baseline, with the paired
bootstrap 95% interval above zero (2,000 resamples, SEEDS.phase12).

Early buyers: v1's own rule (`token_features.token_row`). Inside a swap
transaction in the launch's pool, a transfer of the token to a wallet from
the pool, a pool, or infrastructure (a router) is a buy. Pools and
infrastructure come from `token_features.Context`.
- Window: from the launch block to launch + 5 minutes. It starts at the
  block number, not at `launch_ts`: since the 16 Nov fix `launch_ts` has
  sub-second precision and stored block times are whole seconds, so a
  time bound dropped the launch block's own trades. That was run 1's bug
  (`reports/track_d_run1_window_bug.json`).
- The swap log has no wallet column, so buyers come from transfers.

History and as-of rule: `blocklens.model.wallet_quality`.
- Outcomes come from valid live launches resolved by `LIVE_RESOLVED_BY`,
  the same freeze as the test set.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import average_precision_score
from sqlalchemy import text

from blocklens.config import SEEDS
from blocklens.live import resolver as rv
from blocklens.model import token_features as tf
from blocklens.model import wallet_quality as wq
from blocklens.store.db import session_factory
from scripts.phase12_dominance import LIVE_RESOLVED_BY, live_rows

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "reports" / "track_d.json"
FEATS_OUT = ROOT / "reports" / "track_d_features.csv.gz"
GATE = 0.03
BOOT = 2000
LEAK_AUDIT = 0.15


def early_transfers(s) -> pd.DataFrame:
    """Token transfers inside swap transactions of the launch's pool, from
    launch to launch + 5 minutes."""
    q = s.execute(text("""
        select l.token_address, l.launch_ts, t.from_address, t.to_address
        from live_prediction l
        join transfer t on t.chain = l.chain and t.token_address = l.token_address
             and t.block_number >= l.created_block
             and t.block_ts <= l.launch_ts + interval '5 minutes'
        where l.chain = :c and l.launch_ts < cast(:a as timestamptz)
          and exists (select 1 from swap w where w.chain = l.chain and w.pair_address = l.pool_key
                      and w.tx_hash = t.tx_hash)
    """), {"c": rv.CHAIN, "a": LIVE_RESOLVED_BY}).all()
    return pd.DataFrame(q, columns=["token", "launch_ts", "fr", "to"])


def outcomes(s) -> pd.DataFrame:
    q = s.execute(text(f"""
        select token_address, launch_ts, buyer_loss, price_6h_vs_cutoff
        from live_prediction
        where chain = :c and buyer_loss is not null and {rv.VALID_SQL}
          and resolved_6h_at <= cast(:a as timestamptz)
        order by launch_ts, token_address, pool_key
    """), {"c": rv.CHAIN, "a": LIVE_RESOLVED_BY, **rv.VALID_PARAMS}).all()
    df = pd.DataFrame(q, columns=["token", "launch_ts", "loss", "ratio"])
    df["loss"] = df["loss"].astype(int)
    df["ret"] = [wq.outcome_return(None if r is None else float(r), bool(l)) for r, l in zip(df["ratio"], df["loss"])]
    return df.drop(columns="ratio")


def to_utc(col: pd.Series) -> pd.Series:
    return pd.to_datetime(col, utc=True)


def paired_ci(y, a, b, rng) -> list[float]:
    d = []
    n = len(y)
    for _ in range(BOOT):
        i = rng.integers(0, n, n)
        if 0 < y[i].sum() < n:
            d.append(average_precision_score(y[i], a[i]) - average_precision_score(y[i], b[i]))
    return [round(float(np.percentile(d, 2.5)), 4), round(float(np.percentile(d, 97.5)), 4)]


def matrix(rows: list[dict], names: list[str]) -> np.ndarray:
    """As `phase5_model.matrix`, but NaN stays NaN (missing is a state;
    the learner handles NaN natively)."""
    return np.array([[np.nan if r.get(n) is None else float(r[n]) for n in names] for r in rows], float)


def main() -> None:
    with session_factory()() as s:
        ctx = tf.Context(s, rv.CHAIN)
        tr = early_transfers(s)
        oc = outcomes(s)
    tr["launch_ts"] = to_utc(tr["launch_ts"])
    oc["launch_ts"] = to_utc(oc["launch_ts"])
    infra_or_pool = ctx.pools | ctx.infra
    is_buy = tr["fr"].isin(infra_or_pool) & tr["to"].map(ctx.is_wallet)
    positions = (tr.loc[is_buy, ["to", "token", "launch_ts"]].rename(columns={"to": "wallet"})
                 .drop_duplicates(["wallet", "token"]).reset_index(drop=True))

    rows = live_rows()
    targets = pd.DataFrame({"token": [r["token"] for r in rows], "launch_ts": to_utc(pd.Series([r["launch"] for r in rows]))})
    events = wq.history_events(positions, oc)
    hist = wq.buyer_history(positions, events, targets)
    feats = wq.token_features(hist, targets)
    feats.to_csv(FEATS_OUT, index=False, compression="gzip")
    fmap = feats.set_index("token")[wq.FEATURES].to_dict("index")
    for r in rows:
        r.update(fmap.get(r["token"], {k: (0.0 if k == "d_available" else None) for k in wq.FEATURES}))

    v1 = sorted(k for k in rows[0] if k.startswith(("t_", "g_", "r_")))
    train = [r for r in rows if r["launch"] < rv.FIX_DEPLOYED_AT]
    test = [r for r in rows if r["launch"] >= rv.FIX_DEPLOYED_AT]
    primary = [r for r in test if not r["family"]]

    def predict(names):
        m = fit_nan(train, names)
        return {k: m.predict_proba(matrix(rs, names))[:, 1] for k, rs in (("primary", primary), ("full", test))}

    def fit_nan(rs, names):
        from scripts.phase5_model import boosting
        return boosting().fit(matrix(rs, names), np.array([r["t2"] for r in rs]))

    sets = {"baseline_23": v1, "plus_track_d": v1 + wq.FEATURES,
            "plus_no_history_and_mean_loss_only": v1 + ["d_available", "d_no_history_share", "d_mean_loss_shrunk"],
            "track_d_alone": wq.FEATURES}
    preds = {k: predict(n) for k, n in sets.items()}
    yp = np.array([r["t2"] for r in primary])
    yf = np.array([r["t2"] for r in test])
    res = {k: {"primary": round(float(average_precision_score(yp, p["primary"])), 4),
               "full": round(float(average_precision_score(yf, p["full"])), 4)} for k, p in preds.items()}
    rng = np.random.default_rng(SEEDS.phase12)
    gain = res["plus_track_d"]["primary"] - res["baseline_23"]["primary"]
    ci = paired_ci(yp, preds["plus_track_d"]["primary"], preds["baseline_23"]["primary"], rng)

    def describe(rs):
        out = {}
        for lo, hi in ((0, 0.25), (0.25, 0.5), (0.5, 0.75), (0.75, 1.01)):
            sel = [r for r in rs if r["d_no_history_share"] is not None and lo <= r["d_no_history_share"] < hi]
            if sel:
                out[f"{lo}-{min(hi, 1.0)}"] = {"launches": len(sel), "loss_rate": round(float(np.mean([r["t2"] for r in sel])), 4)}
        out["unavailable"] = sum(1 for r in rs if not r["d_available"])
        return out

    doc = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "gate": {"min_gain": GATE, "ci": "paired bootstrap 95%, primary set", "resamples": BOOT, "seed": SEEDS.phase12},
        "sets": {"train": len(train), "test_full": len(test), "primary": len(primary),
                 "primary_losses": int(yp.sum()), "train_losses": int(sum(r["t2"] for r in train))},
        "early_buyer_positions": int(len(positions)), "wallets": int(positions["wallet"].nunique()),
        "resolved_outcomes_used": int(len(oc)),
        "pr_auc": res,
        "result": {"gain_primary": round(gain, 4), "ci": ci,
                   "passes": bool(gain >= GATE and ci[0] > 0),
                   "leak_audit_required": bool(gain > LEAK_AUDIT)},
        "descriptive_no_history_share": {"train": describe(train), "primary": describe(primary)},
        "feature_means": {k: {"train": round(float(np.nanmean([np.nan if r[k] is None else r[k] for r in train])), 4),
                              "primary": round(float(np.nanmean([np.nan if r[k] is None else r[k] for r in primary])), 4)}
                          for k in wq.FEATURES},
    }
    OUT.write_text(json.dumps(doc, indent=1), encoding="utf8")
    print(json.dumps(doc, indent=1))


if __name__ == "__main__":
    main()
