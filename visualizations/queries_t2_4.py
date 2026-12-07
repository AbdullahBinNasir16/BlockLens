"""Read-only data for Tiers 2 to 4. Writes visualizations/data/tier2_4.json.

    cd backend && python ../visualizations/queries_t2_4.py

Sources, by figure:
- 6  importance: no query; results/manifest.json (permutation_importance_top20).
- 7, 9 feature separation and concentration: the labelled live record as used by
  buyer-loss-live-1 (backend/scripts/phase12b_live_model.rows), launches before
  the test window, template (FAMILY_SQL) excluded.
- 8  same-block buying: token transfers inside swap transactions for one live launch,
  classified as token_features.py does (SAME_BLOCK_SQL); checked against t_same_block_buyers.
- 11 cluster graph: graph_edge + transfer + swap for the cluster in
  reports/cluster_cases.md / report Figure 10 (CLUSTER_SQL).
- 12 cluster sizes: wallet.cluster_id (CLUSTER_SIZE_SQL).
- 13 co-movement: backend/reports/cluster_validation.json.
- 14, 15, 17 lift, PR curves, score separation: the registered C2 test window.
  Frozen v1's stored scores; buyer-loss-live-1's scores are recomputed in memory
  with the committed fit (phase12b_live_model.fit, same seeds) and checked
  against reports/live_model_c2.json before use. Nothing is saved or served.
- 16 calibration: backend/reports/live_model_c4.json.
- 18 temporal split: TIMELINE_SQL (hourly logged and outage-missed launches).
- 19 cadence: backend/reports/decay_cadence.json.
- 20 Track D: backend/reports/track_d.json.
"""
from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BACKEND = ROOT.parent / "backend"
sys.path.insert(0, str(BACKEND))

import numpy as np  # noqa: E402
from sklearn.metrics import average_precision_score, precision_recall_curve  # noqa: E402
from sqlalchemy import text  # noqa: E402

from blocklens.store.db import session_factory  # noqa: E402
from scripts import phase12b_live_model as c2  # noqa: E402
from scripts.phase12_track_d import matrix  # noqa: E402

DATA = ROOT / "data"
REP = BACKEND / "reports"
SEP_FEATURES = ["t_unique_buyers", "t_first_buy_delay_s", "t_top_buyer_share", "t_same_block_buyers",
                "g_prior_tokens_mean"]

SAME_BLOCK_TOKEN = "0x4bcbde417f"   # prefix; resolved to the full address below
SAME_BLOCK_SQL = """
-- Figure 8: token transfers in the launch's first 5 minutes, and which transactions are swaps on its pool.
-- Buys and sells are classified exactly as backend/blocklens/model/token_features.py does (a transfer inside a
-- swap transaction from the pool, another pool or infrastructure to a wallet is a buy; the reverse a sell), and
-- the count of buyers within 2 s is asserted to equal the stored t_same_block_buyers.
select block_number, tx_hash, from_address, to_address from transfer
where chain = 'base' and token_address = :tok and block_number between :lo and :hi
order by block_number, log_index
"""
SAME_BLOCK_SWAP_TX_SQL = """
select distinct tx_hash from swap where chain = 'base' and pair_address = :p and block_number between :lo and :hi
"""
CLUSTER_FUNDER = "0x46876d5bde89e716663973c5750959f2a5050520"
CLUSTER_TOKENS = ["0x778711d426fdc19eb8b70767488d2b4b580251d6", "0xa397e19528b45e97bd19cc4781155cadeb8ad303"]
CLUSTER_SQL = """
-- Figure 11: wallets the funder seeded, and which of them received each token in a swap transaction.
select dst, ts, token_address from graph_edge where kind = 'funding' and src = :f order by dst
"""
CLUSTER_BUY_SQL = """
select t.to_address, t.tx_hash, t.block_ts from transfer t
where t.chain = 'base' and t.token_address = :t and t.to_address = any(:w)
  and exists (select 1 from swap w where w.tx_hash = t.tx_hash)
"""
CLUSTER_SIZE_SQL = """
-- Figure 12: wallets per funding cluster.
select cluster_id, count(*) from wallet where cluster_id is not null group by 1
"""
TIMELINE_SQL = """
-- Figure 18: logged launches per hour, and those missed during outages.
select date_trunc('hour', launch_ts) as h, count(*),
       count(*) filter (where status = 'not scored: missed during an outage (past its 6-hour mark)')
from live_prediction where chain = 'base' and launch_ts <= cast(:cutoff as timestamptz)
group by 1 order by 1
"""
CUTOFF = "2026-12-06 04:38:21+05"


def boot_ci(y, s, rng, n=2000):
    vals = []
    for _ in range(n):
        i = rng.integers(0, len(y), len(y))
        if 0 < y[i].sum() < len(y):
            vals.append(average_precision_score(y[i], s[i]))
    return [round(float(np.percentile(vals, 2.5)), 4), round(float(np.percentile(vals, 97.5)), 4)]


def pr(y, s, k=200):
    p, r, _ = precision_recall_curve(y, s)
    idx = np.unique(np.linspace(0, len(p) - 1, min(k, len(p))).astype(int))
    return {"precision": [round(float(p[i]), 4) for i in idx], "recall": [round(float(r[i]), 4) for i in idx]}


def model_side() -> dict:
    rs = c2.rows()
    names = sorted(k for k in rs[0] if k.startswith(("t_", "g_", "r_")))
    train = [r for r in rs if r["launch"] < c2.BOUNDARY]
    test = [r for r in rs if c2.BOUNDARY <= r["launch"] < c2.TEST_END]
    prim = [r for r in test if not r["family"]]
    y = np.array([r["t2"] for r in prim])
    base = float(y.mean())
    v1 = np.array([r["risk"] for r in prim])
    m = c2.fit(train, names)
    live = m.predict_proba(matrix(prim, names))[:, 1]
    # launch type alone: self-deployed (liquidity withdrawable) scores 1, launchpad 0
    lt = np.array([0.0 if r["r_mint_in_window"] else 1.0 for r in prim])
    ap = {k: float(average_precision_score(y, s)) for k, s in (("v1", v1), ("live1", live), ("launch_type", lt))}
    ref = json.loads((REP / "live_model_c2.json").read_text(encoding="utf8"))
    assert abs(ap["live1"] - ref["models"]["primary_all_data_unweighted"]["primary"]["pr_auc"]) < 1e-3, ap
    assert abs(ap["v1"] - ref["frozen_v1"]["primary"]["pr_auc"]) < 1e-3, ap
    rng = np.random.default_rng(20261207)
    sw = json.loads((REP / "same_window.json").read_text(encoding="utf8"))["same_window"]["primary"]
    lift = {
        "random": {"pr_auc": base, "lift": 1.0, "ci_lift": None},
        "launch_type": {"pr_auc": ap["launch_type"], "lift": ap["launch_type"] / base,
                        "ci_lift": [c / base for c in boot_ci(y, lt, rng)]},
        "v1": {"pr_auc": ap["v1"], "lift": ap["v1"] / base, "ci_lift": [c / base for c in sw["frozen_v1"]["ci"]]},
        "live1": {"pr_auc": ap["live1"], "lift": ap["live1"] / base, "ci_lift": [c / base for c in sw["live_1"]["ci"]]},
    }
    # feature distributions: training-period labelled launches, template excluded
    tr = [r for r in train if not r["family"]]
    sep = {f: {"loss": [round(float(r[f]), 5) for r in tr if r["t2"]],
               "no_loss": [round(float(r[f]), 5) for r in tr if not r["t2"]]} for f in SEP_FEATURES}
    return {
        "window": {"from": min(r["launch"] for r in prim).isoformat(), "to": max(r["launch"] for r in prim).isoformat(),
                   "n": len(prim), "losses": int(y.sum()), "base_rate": base},
        "lift": lift,
        "pr": {"v1": pr(y, v1), "live1": pr(y, live), "launch_type": pr(y, lt)},
        "scores": {"v1": {"loss": v1[y == 1].round(5).tolist(), "no_loss": v1[y == 0].round(5).tolist()},
                   "live1": {"loss": live[y == 1].round(5).tolist(), "no_loss": live[y == 0].round(5).tolist()}},
        "separation": {"n": len(tr), "losses": sum(r["t2"] for r in tr),
                       "from": min(r["launch"] for r in tr).isoformat(), "to": max(r["launch"] for r in tr).isoformat(),
                       "features": sep},
        "train_split": {"train": len(train), "test_full": len(test), "test_primary": len(prim),
                        "boundary": c2.BOUNDARY.isoformat(), "test_end": c2.TEST_END.isoformat(),
                        "train_from": min(r["launch"] for r in train).isoformat()},
    }


def same_block_trades(s, tok) -> list[dict]:
    from blocklens import chain_time
    from blocklens.model.token_features import PM, Context
    from blocklens.sampling.design import cutoff_block
    pool, dex, created = s.execute(text("select pool_key, dex, created_block from live_prediction "
                                        "where token_address = :t and status = 'scored'"), {"t": tok}).one()
    holder = PM if dex == "uniswap-v4" else pool
    cut = cutoff_block(created)
    ctx = Context(s, "base")
    swap_tx = set(s.execute(text(SAME_BLOCK_SWAP_TX_SQL), {"p": pool, "lo": created, "hi": cut}).scalars())
    out = []
    for blk, tx, fr, to in s.execute(text(SAME_BLOCK_SQL), {"tok": tok, "lo": created, "hi": cut}).all():
        if tx not in swap_tx:
            continue
        via = fr == holder or fr in ctx.pools or fr in ctx.infra
        back = to == holder or to in ctx.pools or to in ctx.infra
        if via and ctx.is_wallet(to):
            side, w = "buy", to
        elif back and ctx.is_wallet(fr):
            side, w = "sell", fr
        else:
            continue
        out.append({"block": blk, "t_s": chain_time.seconds_between(created, blk), "wallet": w, "side": side, "tx": tx})
    return out


def store_side() -> dict:
    with session_factory()() as s:
        tok = s.execute(text("select token_address from live_prediction where token_address like :p and status='scored'"),
                        {"p": SAME_BLOCK_TOKEN + "%"}).scalar_one()
        meta = s.execute(text("""select p.launch_ts, p.buyer_loss, p.price_6h_vs_cutoff, p.pool_key, p.dex,
                (p.features->>'t_same_block_buyers')::float, (p.features->>'t_unique_buyers')::float, m.name, m.symbol
                from live_prediction p left join token_metadata m using (chain, token_address)
                where p.token_address = :t and p.status = 'scored'"""), {"t": tok}).one()
        sw = same_block_trades(s, tok)
        seeded = s.execute(text(CLUSTER_SQL), {"f": CLUSTER_FUNDER}).all()
        wallets = [w for w, _, _ in seeded]
        buys = {t: [(a, h, ts.isoformat()) for a, h, ts in s.execute(text(CLUSTER_BUY_SQL), {"t": t, "w": wallets}).all()]
                for t in CLUSTER_TOKENS}
        sizes = [n for _, n in s.execute(text(CLUSTER_SIZE_SQL)).all()]
        tl = s.execute(text(TIMELINE_SQL), {"cutoff": CUTOFF}).all()
        funding = dict(s.execute(text("select funding_source, count(*) from wallet group by 1")).all())
    early = {r["wallet"] for r in sw if r["side"] == "buy" and r["t_s"] <= 2.0}
    assert len(early) == int(meta[5]), (len(early), meta[5])
    return {
        "same_block": {"token": tok, "launch": meta[0].isoformat(), "buyer_loss": meta[1],
                       "price_6h_vs_cutoff": meta[2], "pool": meta[3], "dex": meta[4],
                       "t_same_block_buyers": meta[5], "t_unique_buyers": meta[6], "name": meta[7], "symbol": meta[8],
                       "swaps": sw},
        "cluster": {"funder": CLUSTER_FUNDER, "seeded_at": seeded[0][1].isoformat(), "seed_token": seeded[0][2],
                    "wallets": wallets, "buys": buys},
        "cluster_sizes": sizes,
        "timeline": [{"h": h.isoformat(), "n": n, "missed": m} for h, n, m in tl],
        "wallet_funding_source_counts": funding,
    }


def main() -> None:
    DATA.mkdir(exist_ok=True)
    doc = {"generated_at": datetime.now(timezone.utc).isoformat(), **model_side(), **store_side()}
    (DATA / "tier2_4.json").write_text(json.dumps(doc, default=str), encoding="utf8")
    print({k: v for k, v in doc["lift"].items()}, doc["window"], doc["separation"]["n"], doc["separation"]["losses"])
    sb = doc["same_block"]
    print(sb["name"], sb["t_same_block_buyers"], len(sb["swaps"]), len(doc["cluster"]["wallets"]),
          {t: len({a for a, _, _ in v}) for t, v in doc["cluster"]["buys"].items()}, len(doc["cluster_sizes"]))


if __name__ == "__main__":
    main()
