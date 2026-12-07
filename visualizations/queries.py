"""Read-only data for the presentation figures. Every number a figure prints
comes from here: a SQL query against the BlockLens store (run here, results
written to data/*.json) or an existing committed artefact under
backend/reports/.

    cd backend && python ../visualizations/queries.py      # -> visualizations/data/tier1.json
"""
from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BACKEND = ROOT.parent / "backend"
sys.path.insert(0, str(BACKEND))

from sqlalchemy import text  # noqa: E402

from blocklens.live import resolver as rv  # noqa: E402
from blocklens.store.db import session_factory  # noqa: E402
from scripts.phase12b_live_model import BOUNDARY, RESOLVED_BY, TEST_END  # noqa: E402

DATA = ROOT / "data"
# The last launch logged before the 6 Dec outage. Fixed so the funnel does not
# move while the scorer runs.
CUTOFF = "2026-12-06 04:38:21+05"

FUNNEL_STATUS_SQL = """
-- Funnel, step 1-4: every logged launch by the scorer's verdict.
select status, count(*) from live_prediction
where chain = 'base' and launch_ts <= cast(:cutoff as timestamptz)
group by 1 order by 2 desc
"""

FUNNEL_LABEL_SQL = f"""
-- Funnel, step 5-6: scored launches with an exact 6-hour label, and the
-- buyer-loss-live-1 train/test split (same filters as scripts/phase12b_live_model.py).
select
  count(*) filter (where buyer_loss is null)                                   as unresolved,
  count(*) filter (where buyer_loss is not null)                               as resolved_any,
  count(*) filter (where buyer_loss is not null and features is not null
                   and scored_at <= launch_ts + interval '6 hours' and {rv.VALID_SQL}) as labelled,
  count(*) filter (where buyer_loss is not null and features is not null
                   and scored_at <= launch_ts + interval '6 hours' and {rv.VALID_SQL}
                   and resolved_6h_at <= cast(:resolved_by as timestamptz) and launch_ts < :boundary) as train,
  count(*) filter (where buyer_loss is not null and features is not null
                   and scored_at <= launch_ts + interval '6 hours' and {rv.VALID_SQL}
                   and resolved_6h_at <= cast(:resolved_by as timestamptz)
                   and launch_ts >= :boundary and launch_ts < :test_end)            as test,
  min(launch_ts), max(launch_ts)
from live_prediction
where chain = 'base' and status = 'scored' and launch_ts <= cast(:cutoff as timestamptz)
"""


def funnel() -> dict:
    with session_factory()() as s:
        st = dict(s.execute(text(FUNNEL_STATUS_SQL), {"cutoff": CUTOFF}).all())
        lab = s.execute(text(FUNNEL_LABEL_SQL), {"cutoff": CUTOFF, "resolved_by": RESOLVED_BY,
                                                 "boundary": BOUNDARY, "test_end": TEST_END,
                                                 **rv.VALID_PARAMS}).one()
        first = s.execute(text("select min(launch_ts) from live_prediction where chain='base'")).scalar()
    out_of_domain = {
        "no trades in the first 5 minutes": st.get("not scored: no trades in the first 5 minutes", 0),
        "liquidity pulled by minute 5": st.get("not scored: liquidity already pulled by minute 5", 0),
        "trades settled without token transfers": st.get("not scored: trades settled without token transfers", 0),
        "not a launch (token existed a day earlier)":
            st.get("not scored: a new pool for a token that existed a day earlier, not a launch", 0),
    }
    logged = sum(st.values())
    missed = st.get("not scored: missed during an outage (past its 6-hour mark)", 0)
    unread = st.get("not scored: could not read the first 5 minutes", 0)
    scored = st.get("scored", 0)
    unresolved, resolved_any, labelled, train, test, _, _ = lab
    return {
        "cutoff": CUTOFF, "first_launch": first.isoformat(), "status_counts": st,
        "steps": [
            {"stage": "Logged", "n": logged, "drop": None},
            {"stage": "Seen by the scorer", "n": logged - missed,
             "drop": {"missed during outages (host asleep)": missed}},
            {"stage": "Scoreable", "n": logged - missed - sum(out_of_domain.values()),
             "drop": out_of_domain},
            {"stage": "Scored at minute 5", "n": scored, "drop": {"first 5 minutes could not be read": unread}},
            {"stage": "Labelled (exact 6-hour outcome)", "n": labelled,
             "drop": {"not yet resolved": unresolved,
                      "resolved but late or outside the validity rule": resolved_any - labelled}},
            {"stage": "Used in training (buyer-loss-live-1)", "n": train,
             "drop": {"held out as the registered test, 20 to 24 Nov": test,
                      "launched after the test window or resolved after registration": labelled - train - test}},
        ],
        "train_split": {"boundary": BOUNDARY.isoformat(), "test_end": TEST_END.isoformat(),
                        "resolved_by": RESOLVED_BY, "train": train, "test": test},
    }


def research_rugs() -> dict:
    a1 = json.loads((BACKEND / "reports" / "leakage_audit.json").read_text(encoding="utf8"))["A1_censoring"]
    toks = [t for t in a1["tokens"] if t["label"] == "RUG" and t["rug_minute"] is not None]
    m = sorted(t["rug_minute"] for t in toks)
    launches = sorted(t["launch"] for t in toks)
    return {"minutes": m, "n": len(m), "median_all": a1["all_labelled"]["RUG_rug_minute"],
            "launch_range": [launches[0], launches[-1]], "definition": a1["definition"]}


def main() -> None:
    DATA.mkdir(exist_ok=True)
    cens = json.loads((BACKEND / "reports" / "censoring_exposure.json").read_text(encoding="utf8"))
    doc = {"generated_at": datetime.now(timezone.utc).isoformat(), "funnel": funnel(),
           "research_rugs": research_rugs(), "censoring": cens}
    (DATA / "tier1.json").write_text(json.dumps(doc, indent=1, default=str), encoding="utf8")
    f = doc["funnel"]
    print(json.dumps(f["steps"], indent=1), f["train_split"], doc["research_rugs"]["median_all"])


if __name__ == "__main__":
    main()
