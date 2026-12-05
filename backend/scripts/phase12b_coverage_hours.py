"""Phase 12b, Part A1 by hour: does the outcome differ once time of day is held fixed?

    python -m scripts.phase12b_coverage_hours    # reads reports/coverage_replay.json
                                                 # -> reports/coverage_by_hour.json

The scorer's outages are overnight, so the missed launches are skewed toward
night hours. This asks whether that timing is the *only* difference.
- **The missed side:** the replayed random sample of missed launches
  (`phase12b_coverage`), with the pool-state outcome proxy.
- **The scored side:** every valid, timely, resolved scored launch, with
  the resolver's own `buyer_loss`, outside the block-time hole.

The comparison is restricted to launches that traded by minute 5, the only
ones that can be scored. For each six-hour block of the day (PKT) it
reports:
- the missed launches' loss rate against the scored launches' loss rate;
- an hour-standardised scored loss rate: the scored rates reweighted to the
  missed sample's mix of hours and launch types.
The same is reported without the Phase 11 scam template.
"""
from __future__ import annotations

import json
import math
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path

from sqlalchemy import text

from blocklens.live import resolver as rv
from blocklens.store.db import session_factory
from scripts.phase11_posthoc import FAMILY_SQL
from scripts.phase12b_coverage import HOLE

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "reports" / "coverage_replay.json"
OUT = ROOT / "reports" / "coverage_by_hour.json"
PKT = timezone(timedelta(hours=5))
BLOCKS = [(0, 6), (6, 12), (12, 18), (18, 24)]


def block(ts: datetime) -> str:
    h = ts.astimezone(PKT).hour
    lo = next(lo for lo, hi in BLOCKS if lo <= h < hi)
    return f"{lo:02d}-{lo + 6:02d}"


def rate(k: int, n: int) -> dict:
    p = k / n if n else float("nan")
    se = math.sqrt(p * (1 - p) / n) if n else float("nan")
    return {"n": n, "losses": k, "rate": round(p, 4) if n else None,
            "ci": [round(max(0, p - 1.96 * se), 4), round(min(1, p + 1.96 * se), 4)] if n else None}


def by_week(miss, scored) -> dict:
    """Template share and loss rate per ISO week, missed sample against scored population."""
    out = {}
    weeks = sorted({r["ts"].isocalendar()[:2] for r in miss} | {r["ts"].isocalendar()[:2] for r in scored})
    for y, w in weeks:
        m = [r for r in miss if r["ts"].isocalendar()[:2] == (y, w)]
        s_ = [r for r in scored if r["ts"].isocalendar()[:2] == (y, w)]
        out[f"{y}-W{w:02d}"] = {
            "missed": {"n": len(m), "template": sum(bool(r.get("family")) for r in m),
                       "losses": sum(r["loss_proxy"] for r in m)},
            "scored": {"n": len(s_), "template": sum(r["family"] for r in s_), "losses": sum(r["loss"] for r in s_)}}
    return out


def main() -> None:
    rows = json.loads(SRC.read_text(encoding="utf8"))["rows"]
    miss = [r for r in rows if r["group"] == "missed" and "error" not in r and r.get("traded")
            and r.get("loss_proxy") is not None]
    for r in miss:
        r["ts"] = datetime.fromisoformat(r["launch_ts"])
        r["kind"] = "launchpad" if r["minted_in_window"] else "self-deployed"
    with session_factory()() as s:
        sc = s.execute(text(f"""
            select launch_ts, launch_type, buyer_loss, coalesce({FAMILY_SQL}, false)
            from live_prediction
            where chain = 'base' and status = 'scored' and buyer_loss is not null
              and scored_at <= launch_ts + interval '6 hours' and {rv.VALID_SQL}
              and not (launch_ts >= :h0 and launch_ts < :h1)
        """), {"h0": HOLE[0], "h1": HOLE[1], **rv.VALID_PARAMS}).all()
    scored = [{"ts": ts, "kind": k, "loss": bool(y), "family": bool(f)} for ts, k, y, f in sc]
    # Hold the period fixed too: scored outcomes stop where resolution has
    # reached, and the template's share grew over time, so only missed
    # launches inside the scored side's date range are compared.
    last = max(r["ts"] for r in scored)
    miss_all = miss
    miss = [r for r in miss if r["ts"] <= last]

    def analyse(m_rows, s_rows) -> dict:
        out = {"by_block": {}}
        for lo, hi in BLOCKS:
            key = f"{lo:02d}-{hi:02d}"
            m = [r for r in m_rows if block(r["ts"]) == key]
            s_ = [r for r in s_rows if block(r["ts"]) == key]
            out["by_block"][key] = {"missed": rate(sum(r["loss_proxy"] for r in m), len(m)),
                                    "scored": rate(sum(r["loss"] for r in s_), len(s_))}
        # standardise scored to the missed sample's (block, launch type) mix
        cells = Counter((block(r["ts"]), r["kind"]) for r in m_rows)
        num = den = 0.0
        for (b, k), w in cells.items():
            cell = [r for r in s_rows if block(r["ts"]) == b and r["kind"] == k]
            if cell:
                num += w * sum(r["loss"] for r in cell) / len(cell)
                den += w
        m_rate = rate(sum(r["loss_proxy"] for r in m_rows), len(m_rows))
        std = num / den if den else None
        out["missed_overall"] = m_rate
        out["scored_overall"] = rate(sum(r["loss"] for r in s_rows), len(s_rows))
        out["scored_standardised_to_missed_mix"] = None if std is None else round(std, 4)
        out["missed_minus_standardised"] = None if std is None else round(m_rate["rate"] - std, 4)
        out["missed_mix"] = {f"{b} {k}": w for (b, k), w in sorted(cells.items())}
        return out

    doc = {"generated_at": datetime.now(timezone.utc).isoformat(),
           "missed_traded_sample": len(miss_all), "missed_traded_in_scored_period": len(miss),
           "scored_period_ends": last.isoformat(), "scored_population": len(scored),
           "by_week": by_week(miss_all, scored),
           "with_template": analyse(miss, scored),
           "without_template": analyse([r for r in miss if not r.get("family")],
                                       [r for r in scored if not r["family"]])}
    OUT.write_text(json.dumps(doc, indent=1), encoding="utf8")
    print(json.dumps(doc, indent=1))


if __name__ == "__main__":
    main()
