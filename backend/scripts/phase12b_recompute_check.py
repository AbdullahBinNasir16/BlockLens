"""Phase 12b: can the logged test features be recomputed? (leak audit check 2, reproducibility)

    python -m scripts.phase12b_recompute_check   # -> reports/recompute_check.json

The 150 seeded test launches from the leak audit are recomputed through
`token_features.token_row` with three address contexts:

1. **now:** the store as it is today (the audit's original check).
2. **as_of:** pinned infrastructure snapshots rebuilt for the hour each
   launch was scored, and pools created by then. The live scorer refreshes
   its context hourly, so the hour's start is the closest rebuild.
3. **pinned_current:** one snapshot of today's list, written to
   `blocklens/graph/known_addresses/infra_snapshots/`. This is the version
   future model runs pin in their manifest.

Each context reports the mismatches against the logged values, by feature and
by token.
"""
from __future__ import annotations

import json
import random
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy import text

from blocklens.config import SEEDS
from blocklens.model import token_features as tf
from blocklens.store.db import session_factory
from scripts.phase12b_leak_audit import RECOMPUTE
from scripts.phase12b_live_model import BOUNDARY, TEST_END, rows

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "reports" / "recompute_check.json"
T_FEATURES = None  # filled from names


def same(a, b) -> bool:
    if a is None or b is None:
        return a is None and b is None
    return abs(float(a) - float(b)) <= 1e-6 * max(1.0, abs(float(a)))


def compare(sample, rowfn, names) -> dict:
    by_feat, toks, toks_t = {n: 0 for n in names}, set(), set()
    for r in sample:
        row = rowfn(r)
        for n in names:
            if not same(r.get(n), row.get(n)):
                by_feat[n] += 1
                toks.add(r["token"])
                if n.startswith("t_") or n.startswith("r_"):
                    toks_t.add(r["token"])
    return {"tokens_any_mismatch": len(toks), "tokens_own_window_mismatch": len(toks_t),
            "by_feature": {k: v for k, v in by_feat.items() if v}}


def main() -> None:
    rs = rows()
    names = sorted(k for k in rs[0] if k.startswith(("t_", "g_", "r_")))
    test = [r for r in rs if BOUNDARY <= r["launch"] < TEST_END]
    sample = random.Random(SEEDS.phase12).sample(test, min(RECOMPUTE, len(test)))
    doc: dict = {"generated_at": datetime.now(timezone.utc).isoformat(), "sample": len(sample),
                 "note": "t_ and r_ features describe the token's own first five minutes; g_ features read "
                         "other wallets' history in the store, which an infrastructure snapshot does not pin."}
    with session_factory()() as s:
        sa = dict(s.execute(text("select token_address, scored_at from live_prediction where token_address = any(:t)"),
                            {"t": [r["token"] for r in sample]}).all())
        now = tf.Context(s, "base")
        doc["now"] = compare(sample, lambda r: tf.token_row(s, now, token=r["token"]), names)

        cur = tf.write_infra_snapshot(s, "base", note="current store; pinned for Phase 12b model runs")
        pinned = tf.Context(s, "base", infra_snapshot=cur["version"])
        doc["pinned_current"] = {"snapshot": cur,
                                 **compare(sample, lambda r: tf.token_row(s, pinned, token=r["token"]), names)}

        ctxs, snaps = {}, {}
        for r in sample:
            h = sa[r["token"]].replace(minute=0, second=0, microsecond=0)
            if h not in ctxs:
                snap = tf.write_infra_snapshot(s, "base", as_of=h, note="as-of rebuild for the recompute check")
                snaps[h.isoformat()] = snap["version"]
                ctxs[h] = tf.Context(s, "base", infra_snapshot=snap["version"], pools_as_of=h)
        doc["as_of"] = {"snapshots": snaps,
                        **compare(sample, lambda r: tf.token_row(
                            s, ctxs[sa[r["token"]].replace(minute=0, second=0, microsecond=0)], token=r["token"]), names)}
    OUT.write_text(json.dumps(doc, indent=1), encoding="utf8")
    print(json.dumps({k: v for k, v in doc.items() if k != "as_of"} | {"as_of": {k: v for k, v in doc["as_of"].items() if k != "snapshots"}}, indent=1))


if __name__ == "__main__":
    main()
