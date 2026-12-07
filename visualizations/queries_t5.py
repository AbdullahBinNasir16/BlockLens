"""Read-only data for Tier 5 series that the committed artefacts do not store
as series. Writes visualizations/data/tier5.json.

    cd backend && python ../visualizations/queries_t5.py

Reuses the committed full-record loader and classifier
(backend/scripts/category_hype_full.load_all, taxonomy_v1) and the same
template-name proxy (exact name and symbol of a scored template launch).
- Figure 22: weekly category share of all logged launches, and the weekly share
  of template-named launches (where the template enters).
- Figure 25: quantum-named launches per day, with how many were scored and how
  many have an exact 6-hour outcome (QUANTUM_OUTCOME_SQL).
Figures 21, 23 and 24 use committed artefacts directly
(category_landscape.json, category_hype_full.json, category_disguise.json).
"""
from __future__ import annotations

import json
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BACKEND = ROOT.parent / "backend"
sys.path.insert(0, str(BACKEND))

from sqlalchemy import text  # noqa: E402

from blocklens.store.db import session_factory  # noqa: E402
from scripts.category_hype_full import load_all  # noqa: E402

QUANTUM_OUTCOME_SQL = """
-- Figure 25: outcome status of every logged launch (joined to quantum-named launches in Python).
select token_address, status, buyer_loss from live_prediction where chain = 'base'
"""


def main() -> None:
    rows, meta = load_all()
    scored = [r for r in rows if r["scored"]]
    tnames = {r["key"] for r in scored if r["template"] and r["key"] != ("", "")}
    weekly = defaultdict(lambda: defaultdict(int))
    for r in rows:
        y, w, _ = r["launch"].astimezone(timezone.utc).isocalendar()
        k = f"{y}-W{w:02d}"
        weekly[k]["launches"] += 1
        weekly[k]["template_named"] += r["key"] in tnames
        for c in r["cats"]:
            weekly[k][c] += 1
    with session_factory()() as s:
        st = {t: (status, loss) for t, status, loss in s.execute(text(QUANTUM_OUTCOME_SQL)).all()}
    q = defaultdict(lambda: {"launches": 0, "scored": 0, "resolved": 0, "losses": 0, "template_named": 0})
    for r in rows:
        if "Quantum" not in r["cats"]:
            continue
        d = r["launch"].astimezone(timezone.utc).date().isoformat()
        status, loss = st.get(r["token"], (None, None))
        q[d]["launches"] += 1
        q[d]["scored"] += status == "scored"
        q[d]["resolved"] += loss is not None
        q[d]["losses"] += bool(loss)
        q[d]["template_named"] += r["key"] in tnames
    weeks = sorted(weekly)
    doc = {"generated_at": datetime.now(timezone.utc).isoformat(), "logged": meta["logged"],
           "with_name": meta["with_name"], "fetch_status": meta["fetch_status"],
           "period": [rows[0]["launch"].isoformat(), rows[-1]["launch"].isoformat()],
           "weekly": {w: dict(weekly[w]) for w in weeks},
           "quantum_daily": {d: q[d] for d in sorted(q)}}
    (ROOT / "data" / "tier5.json").write_text(json.dumps(doc, indent=1), encoding="utf8")
    print(weeks[0], weeks[-1], len(rows), sum(v["launches"] for v in q.values()))


if __name__ == "__main__":
    main()
