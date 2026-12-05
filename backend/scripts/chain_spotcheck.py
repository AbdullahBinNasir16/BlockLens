"""Raw-chain reproduction, spot check (REPRODUCE.md, Tier B).

    python -m scripts.chain_spotcheck [--per-label 8]   # -> reports/chain_spotcheck.json

A full re-run from the chain costs days of RPC calls. This re-reads a
seeded random sample of labelled research tokens, stratified by label:
every stored observation (token reserve, quote reserve and price at the
same block) is read again from the chain through the batched sampler.
The label is then recomputed from the fresh readings, with the same rules
and the store's non-RPC inputs (sibling pools, swap count, largest outflow).

Archive state at a past block cannot change, so any reading that differs
is a defect in the stored data or in the reader. Two comparisons are kept
apart:
* **control:** the label recomputed from the *stored* series. It shows
  that the classification path still gives the stored label.
* **fresh:** the label recomputed from the *re-read* series.
"""
from __future__ import annotations

import argparse
import json
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
from sqlalchemy import func, select, text

from blocklens.config import SEEDS
from blocklens.ingest.budget import Budget
from blocklens.ingest.sources import PooledRpcSource
from blocklens.label import build as lb
from blocklens.label import rules
from blocklens.label.sample import Point, Sampler, Series
from blocklens.store.db import session_factory
from blocklens.store.models import Swap
from scripts.phase5 import _close, _quote_decimals

OUT = Path(__file__).resolve().parents[1] / "reports" / "chain_spotcheck.json"
LABELS = ("RUG", "FAILED", "SURVIVED", "NEVER_LAUNCHED", "UNCLEAR")


def classify(s, row: dict, series: Series, launch_ts: int, end_ts: int) -> str:
    swaps = s.scalar(select(func.count()).select_from(Swap)
                     .where(Swap.chain == "base", Swap.pair_address == row["pool"])) or 0
    m = rules.measure(series, launch_ts=launch_ts, end_ts=end_ts,
                      sibling_pairs=row["siblings"] or 0, swaps_in_window=swaps)
    m.largest_outflow_amount = float(row["outflow"]) if row["outflow"] is not None else None
    return rules.classify(m).label


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--per-label", type=int, default=8)
    args = ap.parse_args()
    with session_factory()() as s:
        rows = [dict(r._mapping) for r in s.execute(text("""
            select l.token_address token, l.label, l.series_json series, l.sibling_pairs siblings,
                   l.largest_outflow_amount outflow, l.observed_to_ts, ts.pool_key pool, ts.dex,
                   ts.created_block, lower(coalesce(p.quote_token, '')) quote, coalesce(t.decimals, 18) decimals
            from token_label l
            join token_sample ts on ts.token_address = l.token_address and ts.chain = l.chain
            join pair p on p.chain = ts.chain and lower(p.address) = lower(ts.pool_key)
            left join token t on t.address = l.token_address and t.chain = l.chain
            where l.chain = 'base' and l.rule_version = :rv
            order by l.token_address
        """), {"rv": rules.RULE_VERSION}).all()]
        rng = np.random.default_rng(SEEDS.chain_spotcheck)
        picked = []
        for lab in LABELS:
            group = [r for r in rows if r["label"] == lab]
            k = min(args.per_label, len(group))
            picked += [group[i] for i in sorted(rng.choice(len(group), k, replace=False))]

        budget = Budget(max_calls=20_000)
        rpc = PooledRpcSource(budget)
        sampler = Sampler(rpc, budget)
        out, readings, mismatched = [], 0, 0
        for r in picked:
            stored = r["series"] or []
            pts = [p for p in stored if "e" not in p]
            launch_ts = int(rpc.get_block(r["created_block"])["timestamp"], 16)
            end_ts = int(r["observed_to_ts"].timestamp())
            q = r["quote"]
            got = sampler.points([(p["b"], p["t"]) for p in pts], token=r["token"], quote=q, dex=r["dex"],
                                 pair_key=r["pool"].lower(), token_decimals=r["decimals"],
                                 quote_decimals=_quote_decimals(q),
                                 token_is_zero=r["token"].lower() < q if q else True)
            bad = []
            for want, g in zip(pts, got):
                readings += 1
                diffs = {k: (want.get(k), v) for k, v in (("r", g.token_reserve), ("q", g.quote_reserve),
                                                          ("p", g.price)) if not _close(want.get(k), v)}
                if diffs:
                    mismatched += 1
                    bad.append({"block": want["b"], "stored_vs_read": diffs})
            fresh = Series(token_address=r["token"], pair_key=r["pool"], dex=r["dex"])
            fresh.points = list(got) + [Point(block=p["b"], ts=p["t"], token_reserve=None, quote_reserve=None,
                                              price=None, error=p["e"]) for p in stored if "e" in p]
            control = classify(s, r, lb.series_from(r | {"series_json": stored}), launch_ts, end_ts)
            again = classify(s, r, fresh, launch_ts, end_ts)
            out.append({"token": r["token"], "stored_label": r["label"], "control_label": control,
                        "fresh_label": again, "readings": len(pts), "readings_differing": len(bad),
                        "examples": bad[:3]})
            print(f"{r['token'][:10]} {r['label']:15s} control={control:15s} fresh={again:15s} "
                  f"readings={len(pts):3d} differing={len(bad)}")
    doc = {"generated_at": datetime.now(timezone.utc).isoformat(), "seed": SEEDS.chain_spotcheck,
           "rule_version": rules.RULE_VERSION, "population": len(rows), "per_label": args.per_label,
           "tokens": len(out), "readings": readings, "readings_differing": mismatched,
           "rpc_calls": budget.requests,
           "control_agrees": sum(o["control_label"] == o["stored_label"] for o in out),
           "fresh_agrees": sum(o["fresh_label"] == o["stored_label"] for o in out),
           "by_label": dict(Counter(o["stored_label"] for o in out)), "tokens_detail": out}
    OUT.write_text(json.dumps(doc, indent=1, default=str), encoding="utf8")
    print({k: doc[k] for k in ("tokens", "readings", "readings_differing", "rpc_calls",
                               "control_agrees", "fresh_agrees", "by_label")})


if __name__ == "__main__":
    main()
