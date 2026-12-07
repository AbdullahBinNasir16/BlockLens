"""Form 10, action A15: the paper agent's drawdown on the frozen forward record.

The forward record in the FYP-1 report was frozen on 2026-11-21 at 10:11:57
UTC (results/manifest.json, "generated"). This script re-runs the
pre-registered paper agent over exactly the rows resolved by then, checks that
it reproduces the frozen trade counts, means and totals, and adds the risk
side the report did not have: the worst fall of the running total from a peak
(one unit of notional per trade, in launch order) and the longest losing run.

    python scripts/agent_drawdown.py            # against DATABASE_URL
    python scripts/agent_drawdown.py --write    # also writes the JSON report

Run on 2026-12-07 against the forward-test machine's log (the same log Phase 11
used); the result is in reports/paper_agent_drawdown.json.
"""
from __future__ import annotations

import json
import sys
from datetime import datetime
from pathlib import Path

from blocklens.live import resolver as rv
from blocklens.store.db import session_factory

BACKEND = Path(__file__).resolve().parents[1]
MANIFEST = BACKEND.parent / "results" / "manifest.json"
OUT = BACKEND / "reports" / "paper_agent_drawdown.json"


def main(write: bool) -> int:
    frozen = json.loads(MANIFEST.read_text(encoding="utf8"))
    as_of = datetime.fromisoformat(frozen["generated"])
    with session_factory()() as s:
        pol = rv.paper_agent(s, as_of=as_of)["policies"]["headline"]
    result: dict = {"as_of": frozen["generated"], "cost": rv.COSTS["headline"],
                    "unit": "one unit of notional per trade, launch order",
                    "policies": {}, "reproduces_frozen_record": True}
    for name in ("AGENT", "LAUNCHPAD", "CONTROL"):
        p, f = pol[name], frozen["headline"]["paper_agent"][name]
        same = all(p[k] == f[k] for k in ("trades", "mean", "total"))
        result["reproduces_frozen_record"] &= same
        result["policies"][name] = {k: p[k] for k in
                                    ("trades", "mean", "total", "max_drawdown",
                                     "longest_losing_run")}
        print(f"{name:10} trades {p['trades']:>6}  mean {p['mean']:+.4f}  "
              f"max drawdown {p['max_drawdown']:>9.2f}  losing run {p['longest_losing_run']:>4}"
              f"  {'matches frozen record' if same else 'DIFFERS from frozen record'}")
    if write:
        OUT.write_text(json.dumps(result, indent=1) + "\n", encoding="utf8")
        print(f"wrote {OUT.relative_to(BACKEND.parent)}")
    return 0 if result["reproduces_frozen_record"] else 1


if __name__ == "__main__":
    sys.exit(main("--write" in sys.argv))
