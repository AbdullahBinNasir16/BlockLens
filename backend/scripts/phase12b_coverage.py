"""Phase 12b, Part A1: are the scored launches representative of the missed ones?

    python -m scripts.phase12b_coverage [--missed 300] [--scored 150]
        -> reports/coverage_replay.json

53,783 of the live log's 100,980 launches were missed during scorer outages.
Their rows store nothing but time, pool and DEX. This replays a random sample
of them from archive RPC, and a random sample of scored, resolved launches by
the *same* method, so the two groups are measured identically.

Per launch, read-only; nothing is written to the database:
- **Pool and quote:** `design.discover` on the creation block.
- **Swaps by minute 5:** the same log filters as the scorer's `_screen`.
  This gives whether it traded, the swap count and the time to first trade.
- **Token transfers by minute 5:** whether the token was minted in the
  window (launch type, as `r_mint_in_window`), and the early buyers by v1's
  own buy rule (`token_features`).
- **Pool state** (`label.sample.Sampler`) at minute 5 and hour 6: price and
  token reserve.
  - *Outcome proxy:* buyer loss = price at hour 6 / price at minute 5 <= 0.5.
  - *Pulled:* reserve at hour 6 <= 10% of the larger of the two readings.

The resolver's buyer loss uses the last priced swap rather than pool state.
The scored sample, whose true `buyer_loss` is stored, measures how well the
proxy agrees with it.

Both samples are drawn from launches that are valid, at least a day old, and
outside the block-time hole (6 to 16 Nov).
"""
from __future__ import annotations

import argparse
import json
import math
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np
from sqlalchemy import text

from blocklens import chain_time
from blocklens.config import SEEDS
from blocklens.ingest.budget import Budget
from blocklens.ingest.evm import TRANSFER, UNISWAP_V4_POOL_MANAGER, V3_SWAP, V4_SWAP, ZERO_ADDRESS
from blocklens.ingest.sources import PooledRpcSource
from blocklens.label import extraction as ex
from blocklens.label.sample import Sampler
from blocklens.live import resolver as rv
from blocklens.model import token_features as tf
from blocklens.sampling import design as d
from blocklens.store.db import session_factory

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "reports" / "coverage_replay.json"
HOLE = (datetime(2026, 11, 6, tzinfo=timezone.utc), datetime(2026, 11, 16, 6, 30, tzinfo=timezone.utc))
FAMILY_SEED = (1.49e9, 1.50e9)      # tokens at minute 5, 18 decimals (phase11_posthoc.FAMILY_SQL)


def sample(s, kind: str, n: int, rng) -> list[dict]:
    status = "status like '%outage%'" if kind == "missed" else \
        f"status = 'scored' and buyer_loss is not null and scored_at <= launch_ts + interval '6 hours' and {rv.VALID_SQL}"
    rows = s.execute(text(f"""
        select token_address, pool_key, dex, created_block, launch_ts, buyer_loss, launch_type,
               features->>'t_unique_buyers', price_6h_vs_cutoff, reserve_cutoff, reserve_6h
        from live_prediction
        where chain = 'base' and {status}
          and launch_ts < now() - interval '1 day'
          and not (launch_ts >= :h0 and launch_ts < :h1)
        order by token_address
    """), {"h0": HOLE[0], "h1": HOLE[1], **rv.VALID_PARAMS}).all()
    pick = sorted(rng.choice(len(rows), min(n, len(rows)), replace=False))
    keys = ("token", "pool", "dex", "created", "launch_ts", "buyer_loss", "launch_type", "buyers_logged",
            "ratio_logged", "reserve_cutoff_logged", "reserve_6h_logged")
    return [dict(zip(keys, rows[i])) | {"group": kind} for i in pick]


def logs_in(rpc, lo: int, hi: int, **kw) -> list[dict]:
    out, b = [], lo
    while b <= hi:
        top = min(b + rpc.log_span - 1, hi)
        out += rpc.get_logs(from_block=b, to_block=top, **kw)
        b = top + 1
    return out


def replay(rpc, sampler: Sampler, ctx: tf.Context, r: dict) -> dict:
    created, tok, pool, dex = r["created"], r["token"].lower(), r["pool"].lower(), r["dex"]
    cut = d.cutoff_block(created)
    end = ex.window_end(created)
    w = d.Window(id="replay", stratum="replay", round=0, week=-1,
                 start_ts=chain_time.dt_of(created), start_block=created)
    cand = next((c for c in d.discover(rpc, w, to_block=created) if c["token_address"].lower() == tok), None)
    quote = (cand or {}).get("quote_address", "") or ""
    quote = quote.lower()
    if dex == "uniswap-v4":
        swaps = logs_in(rpc, created, cut, addresses=[UNISWAP_V4_POOL_MANAGER], topics=[V4_SWAP, [pool]])
    else:
        swaps = logs_in(rpc, created, cut, addresses=[pool], topics=[V3_SWAP])
    swap_tx = {lg["transactionHash"] for lg in swaps}
    first = min((int(lg["blockNumber"], 16) for lg in swaps), default=None)
    trs = logs_in(rpc, created, cut, addresses=[tok], topics=[TRANSFER])
    holder = UNISWAP_V4_POOL_MANAGER.lower() if dex == "uniswap-v4" else pool
    market = ctx.pools | ctx.infra | {holder}
    minted, buyers = False, set()
    for lg in trs:
        t = lg.get("topics") or []
        if len(t) < 3:
            continue
        fr, to = "0x" + t[1][-40:], "0x" + t[2][-40:]
        if fr == ZERO_ADDRESS:
            minted = True
        if lg["transactionHash"] in swap_tx and fr in market and ctx.is_wallet(to):
            buyers.add(to)
    out = {"quote": quote, "swaps_by_cutoff": len(swaps), "traded": bool(swaps),
           "first_trade_s": None if first is None else round(chain_time.seconds_between(created, first), 1),
           "minted_in_window": minted, "early_buyers": len(buyers)}
    if not quote:
        out["error"] = "no quote"
        return out
    try:
        ts0 = int(chain_time.dt_of(cut).timestamp())
        pts = sampler.points([(cut, ts0), (end, ts0 + 6 * 3600)], token=tok, quote=quote, dex=dex,
                             pair_key=pool, token_decimals=18,
                             quote_decimals=6 if quote in rv.STABLES else 18,
                             token_is_zero=tok < quote)
        pc, pe = pts[0].price, pts[1].price
        rc, r6 = pts[0].token_reserve, pts[1].token_reserve
        out.update({"price_ratio": None if not (pc and pe) else pe / pc, "reserve_cutoff": rc, "reserve_6h": r6})
        out["loss_proxy"] = None if out["price_ratio"] is None else out["price_ratio"] <= 0.5
        ref = max(rc or 0.0, r6 or 0.0)
        out["pulled"] = None if r6 is None or ref <= 0 else r6 <= rv.PULLED_AT * ref
        out["family"] = rc is not None and dex == "uniswap-v4" and FAMILY_SEED[0] <= rc <= FAMILY_SEED[1]
    except Exception as e:  # noqa: BLE001 - recorded per launch, not swallowed
        out["error"] = f"{type(e).__name__}: {str(e)[:100]}"
    return out


def prop(xs) -> dict:
    v = [bool(x) for x in xs if x is not None]
    n = len(v)
    p = sum(v) / n if n else float("nan")
    se = math.sqrt(p * (1 - p) / n) if n else float("nan")
    return {"n": n, "rate": round(p, 4), "ci": [round(max(0, p - 1.96 * se), 4), round(min(1, p + 1.96 * se), 4)]}


def diff_prop(a, b) -> dict:
    """a minus b: difference with a normal-approximation 95% interval, and Cohen's h."""
    pa, pb = prop(a), prop(b)
    if not pa["n"] or not pb["n"]:
        return {}
    d_ = pa["rate"] - pb["rate"]
    se = math.sqrt(pa["rate"] * (1 - pa["rate"]) / pa["n"] + pb["rate"] * (1 - pb["rate"]) / pb["n"])
    h = 2 * math.asin(math.sqrt(pa["rate"])) - 2 * math.asin(math.sqrt(pb["rate"]))
    return {"missed": pa, "scored": pb, "difference": round(d_, 4),
            "ci": [round(d_ - 1.96 * se, 4), round(d_ + 1.96 * se, 4)], "cohens_h": round(h, 3)}


def diff_median(a, b, rng) -> dict:
    a = np.array([x for x in a if x is not None], float)
    b = np.array([x for x in b if x is not None], float)
    if not len(a) or not len(b):
        return {}
    boots = [np.median(rng.choice(a, len(a))) - np.median(rng.choice(b, len(b))) for _ in range(2000)]
    return {"missed": {"n": len(a), "median": round(float(np.median(a)), 3)},
            "scored": {"n": len(b), "median": round(float(np.median(b)), 3)},
            "difference": round(float(np.median(a) - np.median(b)), 3),
            "ci": [round(float(np.percentile(boots, 2.5)), 3), round(float(np.percentile(boots, 97.5)), 3)]}


def compare(miss: list[dict], scor: list[dict], rng) -> dict:
    return {
        "traded_by_minute_5": diff_prop([m["traded"] for m in miss], [s_["traded"] for s_ in scor]),
        "launchpad_minted_in_window": diff_prop([m["minted_in_window"] for m in miss],
                                                [s_["minted_in_window"] for s_ in scor]),
        "buyer_loss_proxy": diff_prop([m.get("loss_proxy") for m in miss], [s_.get("loss_proxy") for s_ in scor]),
        "pulled_by_hour_6": diff_prop([m.get("pulled") for m in miss], [s_.get("pulled") for s_ in scor]),
        "scam_template": diff_prop([m.get("family") for m in miss], [s_.get("family") for s_ in scor]),
        "early_buyers": diff_median([m["early_buyers"] for m in miss], [s_["early_buyers"] for s_ in scor], rng),
        "swaps_by_minute_5": diff_median([m["swaps_by_cutoff"] for m in miss], [s_["swaps_by_cutoff"] for s_ in scor], rng),
        "first_trade_seconds": diff_median([m["first_trade_s"] for m in miss], [s_["first_trade_s"] for s_ in scor], rng),
        "log10_token_reserve_minute_5": diff_median(
            [math.log10(m["reserve_cutoff"]) for m in miss if m.get("reserve_cutoff")],
            [math.log10(s_["reserve_cutoff"]) for s_ in scor if s_.get("reserve_cutoff")], rng),
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--missed", type=int, default=300)
    ap.add_argument("--scored", type=int, default=150)
    args = ap.parse_args()
    rng = np.random.default_rng(SEEDS.coverage_sample)
    with session_factory()() as s:
        ctx = tf.Context(s, "base")
        picked = sample(s, "missed", args.missed, rng) + sample(s, "scored", args.scored, rng)
    budget = Budget(max_calls=30_000)
    rpc = PooledRpcSource(budget)
    sampler = Sampler(rpc, budget)
    rows = []
    for i, r in enumerate(picked):
        try:
            got = replay(rpc, sampler, ctx, r)
        except Exception as e:  # noqa: BLE001
            got = {"error": f"{type(e).__name__}: {str(e)[:100]}"}
        rows.append({k: (v.isoformat() if isinstance(v, datetime) else v) for k, v in r.items()} | got)
        if i % 25 == 0:
            print(f"{i}/{len(picked)} calls={30_000 - budget.remaining_calls()}", flush=True)
            OUT.write_text(json.dumps({"partial": True, "rows": rows}, indent=1, default=str), encoding="utf8")

    ok = [r for r in rows if "error" not in r]
    miss = [r for r in ok if r["group"] == "missed"]
    scor = [r for r in ok if r["group"] == "scored"]
    # proxy validation on the scored sample: proxy against the resolver's buyer_loss
    val = [r for r in scor if r.get("loss_proxy") is not None and r["buyer_loss"] is not None]
    agree = sum(r["loss_proxy"] == bool(r["buyer_loss"]) for r in val)
    tp = sum(r["loss_proxy"] and r["buyer_loss"] for r in val)
    validation = {
        "n": len(val), "agreement": round(agree / len(val), 4) if val else None,
        "true_losses": sum(bool(r["buyer_loss"]) for r in val), "proxy_losses": sum(r["loss_proxy"] for r in val),
        "both": tp,
        "launch_type_agreement": round(np.mean([r["minted_in_window"] == (r["launch_type"] == "launchpad")
                                                for r in scor]), 4) if scor else None,
        "buyers_corr_with_logged": round(float(np.corrcoef(
            [r["early_buyers"] for r in scor if r["buyers_logged"] is not None],
            [float(r["buyers_logged"]) for r in scor if r["buyers_logged"] is not None])[0, 1]), 3) if scor else None,
    }
    traded_m = [r for r in miss if r["traded"]]
    doc = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "samples": {"missed_drawn": args.missed, "scored_drawn": args.scored,
                    "missed_ok": len(miss), "scored_ok": len(scor), "errors": len(rows) - len(ok)},
        "proxy_validation_on_scored": validation,
        "all_missed_vs_scored": compare(miss, scor, rng),
        "traded_missed_vs_scored": compare(traded_m, scor, rng),
        "traded_missed_vs_scored_without_template": compare([r for r in traded_m if not r.get("family")],
                                                            [r for r in scor if not r.get("family")], rng),
        "budget_calls": 30_000 - budget.remaining_calls(),
        "rows": rows,
    }
    OUT.write_text(json.dumps(doc, indent=1, default=str), encoding="utf8")
    print(json.dumps({k: v for k, v in doc.items() if k != "rows"}, indent=1, default=str))


if __name__ == "__main__":
    main()
