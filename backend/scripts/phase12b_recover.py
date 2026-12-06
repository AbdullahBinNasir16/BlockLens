"""Phase 12b: recover launches missed during outages, for training only.

    python -m scripts.phase12b_recover --plan          # print the sample plan
    python -m scripts.phase12b_recover --limit 40      # recover up to 40 (resumable)
    python -m scripts.phase12b_recover --exact 300     # exact-resolve 300 recovered rows

The sample is chosen for **representativeness, not volume**. The training
pool is daytime-heavy: 6.4% of its launches fall 00:00 to 06:00 PKT,
against about 29.5% of the scoreable population. So the draw concentrates on
the hours the training set lacks, plus the 2 to 5 Dec outage (84 h, when
the scam template was about a third of launches). Strata are worked in
interleaved random order, so a partial run is still balanced.

Per launch, the scorer's own path (`Scorer._screen` and `Scorer._score`),
with the launch's real minute-5 block as the cutoff:
- swaps by minute 5;
- the old-token check;
- ingest of the first 5 minutes through the write gate (`backfill_token`);
- `token_features.token_row`, giving v1's 23 features;
- the scorer's exclusions: settled without transfers, pulled by minute 5.

**Label:** pool price at hour 6 / at minute 5 <= 0.5, with
`label_source='pool_price_proxy'`. `--exact` adds the resolver's own
outcome, `label_source='resolver_exact'`, to a random subset, so the
proxy's noise is measured on recovered rows.

Rows go to `recovered_launch`, never `live_prediction`. They are training
only: the schema keeps them out of every forward evaluation.
"""
from __future__ import annotations

import argparse
import json
from collections import Counter
from datetime import datetime, timedelta, timezone

import numpy as np
from sqlalchemy import text

from blocklens import chain_time
from blocklens.config import SEEDS
from blocklens.ingest import chain as chain_ingest
from blocklens.ingest import dexscreener as ds_ingest
from blocklens.ingest.budget import Budget
from blocklens.ingest.sources import PooledRpcSource
from blocklens.label import extraction as ex
from blocklens.label.sample import Sampler
from blocklens.live import resolver as rv
from blocklens.live.scorer import STABLES
from blocklens.model import token_features as tf
from blocklens.sampling import design as d
from blocklens.store.db import session_factory
from scripts.phase12b_coverage import logs_in
from blocklens.ingest.evm import UNISWAP_V4_POOL_MANAGER, V3_SWAP, V4_SWAP

PKT = timezone(timedelta(hours=5))
OUTAGE = (datetime(2026, 12, 2, 0, 36, tzinfo=PKT), datetime(2026, 12, 5, 12, 22, tzinfo=PKT))
# Draws per stratum (launches screened; about 45 to 60% trade by minute 5).
PLAN = {"night_00_06": 5000, "evening_18_24": 1500, "morning_06_12": 1200, "outage_dec2_5": 1500}
FEATURES = None  # filled from the frozen model's list


def stratum(ts: datetime) -> str:
    if OUTAGE[0] <= ts <= OUTAGE[1]:
        return "outage_dec2_5"
    h = ts.astimezone(PKT).hour
    return {0: "night_00_06", 1: "morning_06_12", 2: "afternoon_12_18", 3: "evening_18_24"}[h // 6]


def plan(s) -> list[dict]:
    rows = s.execute(text("""
        select token_address, pool_key, dex, created_block, launch_ts from live_prediction
        where chain = 'base' and status like '%outage%' and launch_ts < now() - interval '1 day'
        order by token_address
    """)).all()
    done = {r[0] for r in s.execute(text("select token_address from recovered_launch")).all()}
    by: dict[str, list] = {}
    for tok, pool, dex, cb, ts in rows:
        by.setdefault(stratum(ts), []).append({"token": tok, "pool": pool, "dex": dex, "created": cb,
                                               "launch_ts": ts, "stratum": stratum(ts)})
    rng = np.random.default_rng(SEEDS.recover_sample)
    queues = {}
    for name, n in PLAN.items():
        g = by.get(name, [])
        idx = rng.permutation(len(g))[:n]
        queues[name] = [g[i] for i in idx if g[i]["token"] not in done]
    # interleave in proportion to each stratum's target
    order, pos = [], {k: 0 for k in queues}
    total = sum(len(q) for q in queues.values())
    while len(order) < total:
        for k, q in queues.items():
            share = max(1, round(PLAN[k] / min(PLAN.values())))
            for _ in range(share):
                if pos[k] < len(q):
                    order.append(q[pos[k]])
                    pos[k] += 1
    return order


def screen(rpc, r) -> tuple[int, str]:
    cut = d.cutoff_block(r["created"])
    pool = r["pool"].lower()
    if r["dex"] == "uniswap-v4":
        logs = logs_in(rpc, r["created"], cut, addresses=[UNISWAP_V4_POOL_MANAGER], topics=[V4_SWAP, [pool]])
    else:
        logs = logs_in(rpc, r["created"], cut, addresses=[pool], topics=[V3_SWAP])
    return len(logs), pool


def recover_one(s, rpc, sampler, ctx, r) -> dict:
    created, tok, dex = r["created"], r["token"].lower(), r["dex"]
    cut = d.cutoff_block(created)
    end = ex.window_end(created)
    out = {"token_address": r["token"], "chain": "base", "pool_key": r["pool"], "dex": dex,
           "created_block": created, "launch_ts": r["launch_ts"],
           "as_of_ts": chain_time.dt_of(cut), "sample_stratum": r["stratum"]}
    n_swaps, pool = screen(rpc, r)
    out["swaps_by_cutoff"] = n_swaps
    if not n_swaps:
        return out | {"status": "not scoreable: no trades in the first 5 minutes"}
    code = rpc.call("eth_getCode", [tok, hex(chain_time.block_after(created, -86_400))])
    if isinstance(code, str) and len(code) > 2:
        return out | {"status": "not scoreable: a new pool for a token that existed a day earlier"}
    w = d.Window(id="recover", stratum="recover", round=0, week=-1,
                 start_ts=chain_time.dt_of(created), start_block=created)
    cand = next((c for c in d.discover(rpc, w, to_block=created) if c["token_address"].lower() == tok), None)
    if cand is None:
        return out | {"status": "not scoreable: pool not rediscovered"}
    quote = (cand.get("quote_address") or "").lower()
    cand["created_ts"] = r["launch_ts"]
    ds_ingest.seed_tokens(s, [cand], chain="base", as_of_ts=datetime.now(timezone.utc))
    s.execute(text("""
        insert into token_sample (token_address, chain, sampling_stratum, pool_key, dex, created_block,
            launch_ts, screened, swaps_by_cutoff, excluded_reason, added_at)
        values (:t, 'base', 'recovered', :pk, :dex, :cb, :lt, true, :sb,
                'recovered: training only (Phase 12b)', :now)
        on conflict (token_address, chain) do nothing
    """), {"t": r["token"], "pk": r["pool"], "dex": dex, "cb": created, "lt": r["launch_ts"],
           "sb": n_swaps, "now": datetime.now(timezone.utc)})
    s.commit()
    try:
        chain_ingest.backfill_token(
            s, rpc, rpc.budget, chain="base", token_address=r["token"], quote_address=quote,
            start_block=created, pair_address=cand.get("pair_address"), pool_id=cand.get("pool_id"),
            quote_decimals=6 if quote in STABLES else 18, end_block=cut)
        s.commit()
    except Exception as e:  # noqa: BLE001
        s.rollback()
        return out | {"status": "not scoreable: could not read the first 5 minutes",
                      "notes": f"{type(e).__name__}: {str(e)[:120]}"}
    row = tf.token_row(s, ctx, token=r["token"])
    if row is None:
        return out | {"status": "not scoreable: no pool row"}
    if not row.get("t_swaps"):
        return out | {"status": "not scoreable: trades settled without token transfers"}
    feats = {n: float(row.get(n, 0.0) or 0.0) for n in FEATURES}
    out |= {"features": json.dumps(feats), "launch_type": "launchpad" if row["r_mint_in_window"] else "self-deployed"}
    if row["t_reserve_vs_peak"] <= d.RESERVE_FLOOR:
        return out | {"status": "not scoreable: liquidity already pulled by minute 5"}
    ts0 = int(chain_time.dt_of(cut).timestamp())
    pts = sampler.points([(cut, ts0), (end, ts0 + 6 * 3600)], token=tok, quote=quote, dex=dex, pair_key=pool,
                         token_decimals=18, quote_decimals=6 if quote in STABLES else 18, token_is_zero=tok < quote)
    pc, pe = pts[0].price, pts[1].price
    ratio = pe / pc if pc and pe else None
    return out | {"status": "recovered", "reserve_cutoff": pts[0].token_reserve, "reserve_6h": pts[1].token_reserve,
                  "price_ratio_proxy": ratio, "buyer_loss_proxy": None if ratio is None else ratio <= 0.5,
                  "label_source": None if ratio is None else "pool_price_proxy"}


def save(s, r: dict) -> None:
    cols = ["token_address", "chain", "pool_key", "dex", "created_block", "launch_ts", "as_of_ts", "sample_stratum",
            "status", "launch_type", "swaps_by_cutoff", "features", "reserve_cutoff", "reserve_6h", "label_source",
            "price_ratio_proxy", "buyer_loss_proxy", "notes"]
    v = {c: r.get(c) for c in cols} | {"now": datetime.now(timezone.utc)}
    # the write gate's rule: nothing describing a moment after as_of_ts
    if v["as_of_ts"] < v["launch_ts"]:
        raise RuntimeError(f"as_of_ts before launch for {v['token_address']}")
    s.execute(text(f"""
        insert into recovered_launch ({", ".join(cols)}, recovered_at)
        values ({", ".join(":" + c for c in cols)}, :now)
        on conflict (token_address, chain) do nothing
    """), v)
    s.commit()


def exact(s, rpc, ctx, n: int) -> None:
    """The resolver's own 6-hour outcome for a random subset of recovered rows."""
    rows = s.execute(text("""
        select token_address, pool_key, dex, created_block from recovered_launch
        where status = 'recovered' and buyer_loss_exact is null order by token_address
    """)).all()
    rng = np.random.default_rng(SEEDS.recover_sample + 1)
    for i in sorted(rng.choice(len(rows), min(n, len(rows)), replace=False)):
        tok, pool, dex, created = rows[i]
        q = s.execute(text("select quote_token from pair where token_address = :t and lower(address) = :p"),
                      {"t": tok, "p": pool}).scalar() or ""
        # As the resolver does: the minute-5 ingest left this token's
        # checkpoint marked done, and without the reset backfill_token skips
        # the 6-hour window and every ratio comes out 1.0 (the first run's bug).
        s.execute(text("update backfill_checkpoint set done = false where token_address = :t and chain = 'base'"),
                  {"t": tok})
        s.commit()
        try:
            chain_ingest.backfill_token(
                s, rpc, rpc.budget, chain="base", token_address=tok, quote_address=q.lower(), start_block=created,
                pair_address=None if dex == "uniswap-v4" else pool, pool_id=pool if dex == "uniswap-v4" else None,
                quote_decimals=6 if q.lower() in STABLES else 18, end_block=ex.window_end(created))
            s.commit()
            x = ex.measure(s, chain="base", token=tok, pools=ctx.pools, infra=ctx.infra)
            ratio = x.price_end_vs_cutoff
        except Exception as e:  # noqa: BLE001
            s.rollback()
            print("exact failed", tok, type(e).__name__)
            continue
        s.execute(text("""
            update recovered_launch set price_ratio_exact = :r, buyer_loss_exact = :bl, exact_resolved_at = :now
            where token_address = :t and chain = 'base'
        """), {"r": ratio, "bl": None if ratio is None else ratio <= 0.5, "now": datetime.now(timezone.utc), "t": tok})
        s.commit()


def main() -> None:
    global FEATURES
    import joblib
    FEATURES = joblib.load("data/models/buyer_loss_v1.joblib")["meta"]["features"]
    ap = argparse.ArgumentParser()
    ap.add_argument("--plan", action="store_true")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--exact", type=int, default=0)
    a = ap.parse_args()
    with session_factory()() as s:
        if a.plan:
            q = plan(s)
            print(len(q), Counter(r["stratum"] for r in q))
            return
        budget = Budget(max_calls=400_000)
        rpc = PooledRpcSource(budget)
        ctx = tf.Context(s, "base")
        if a.exact:
            exact(s, rpc, ctx, a.exact)
            return
        q = plan(s)[: a.limit or None]
        t0 = datetime.now(timezone.utc)
        for i, r in enumerate(q):
            try:
                res = recover_one(s, rpc, Sampler(rpc, budget), ctx, r)
            except Exception as e:  # noqa: BLE001
                s.rollback()
                res = {"token_address": r["token"], "chain": "base", "pool_key": r["pool"], "dex": r["dex"],
                       "created_block": r["created"], "launch_ts": r["launch_ts"],
                       "as_of_ts": chain_time.dt_of(d.cutoff_block(r["created"])), "sample_stratum": r["stratum"],
                       "status": "error", "notes": f"{type(e).__name__}: {str(e)[:150]}"}
            save(s, res)
            if i % 20 == 0:
                el = (datetime.now(timezone.utc) - t0).total_seconds()
                print(f"{i + 1}/{len(q)} {el:.0f}s calls={400_000 - budget.remaining_calls()}", flush=True)


if __name__ == "__main__":
    main()
