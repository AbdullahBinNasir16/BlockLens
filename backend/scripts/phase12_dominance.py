"""Phase 12, Block 1: the dominance check.

    python -m scripts.phase12_dominance      # -> reports/dominance_check.{json,md}

Does launch type alone carry the model? Same split, same learner, same
target as the out-of-time check behind the 0.80 (`make_figures.fig06_decay`):
- train: research launches before 1 Mar 2026 with a buyer-loss outcome;
- test: the random cohort, 1 Mar to 17 Apr 2026, families seen in training
  excluded;
- target `t2`: a buy at minute 5 is worth <= 50% at the end of the window;
- learner: `phase5_model.boosting()`, PR-AUC (average precision).

Part 2, the live record. The research test set above has one self-deployed
token in 57, so launch type barely varies there. The live record has both
types in volume:
- train: valid, timely, resolved live launches before the block-time fix
  (16 Nov 06:30 UTC);
- test: the same from the fix on, resolved by `LIVE_RESOLVED_BY`;
- features: the 23 v1 features as the scorer logged them at minute 5;
- learner and metric as in part 1, refitted on the live training set; the
  frozen v1 risk is reported beside it.

Launch type is `r_mint_in_window`: 1 = minted inside the window with locked
liquidity (launchpad), 0 = self-deployed. The live scorer derives
`launch_type` from the same feature (`live/scorer.py`).
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
from sqlalchemy import text
from sklearn.metrics import average_precision_score

import scripts.phase6_model as m6
from blocklens.live import resolver as rv
from blocklens.store.db import session_factory
from scripts.phase5_model import boosting, matrix
from scripts.phase11_posthoc import FAMILY_SQL

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "reports" / "dominance_check.json"
MD = ROOT / "reports" / "dominance_check.md"
CUT = datetime(2026, 3, 1, tzinfo=timezone.utc)
TEST_END = datetime(2026, 4, 18, tzinfo=timezone.utc)
LAUNCH_TYPE = "r_mint_in_window"
# The live test set is frozen at the rows resolved by this time (Phase 12
# registration, DECISIONS.md 2026-12-05), so a rerun gives the same numbers.
LIVE_RESOLVED_BY = "2026-12-05T15:00:00+00:00"


def live_rows() -> list[dict]:
    with session_factory()() as s:
        q = s.execute(text(f"""
            select token_address, launch_ts, risk, buyer_loss, features,
                   coalesce({FAMILY_SQL}, false)
            from live_prediction
            where chain = :c and status = 'scored' and buyer_loss is not null and features is not null
              and scored_at <= launch_ts + interval '6 hours' and {rv.VALID_SQL}
              and resolved_6h_at <= cast(:a as timestamptz)
            order by launch_ts, token_address, pool_key
        """), {"c": rv.CHAIN, "a": LIVE_RESOLVED_BY, **rv.VALID_PARAMS}).all()
    out = []
    for tok, lt, risk, y, f, fam in q:
        f = f if isinstance(f, dict) else json.loads(f)
        out.append({"token": tok, "launch": lt, "risk": float(risk), "t2": int(bool(y)), "family": bool(fam), **f})
    return out


def live_part(names: list[str]) -> dict:
    rows = live_rows()
    train = [r for r in rows if r["launch"] < rv.FIX_DEPLOYED_AT]
    test = [r for r in rows if r["launch"] >= rv.FIX_DEPLOYED_AT]
    y = np.array([r["t2"] for r in test])
    lt = np.array([r[LAUNCH_TYPE] for r in test])
    return {
        "split": {"train": f"valid timely resolved live launches before {rv.FIX_DEPLOYED_AT.isoformat()}",
                  "test": f"the same from {rv.FIX_DEPLOYED_AT.isoformat()}, resolved by {LIVE_RESOLVED_BY}"},
        "train": {"launches": len(train), "losses": int(sum(r["t2"] for r in train))},
        "test": {"launches": len(test), "losses": int(y.sum()), "base_rate": round(float(y.mean()), 4)},
        "pr_auc": {
            "frozen_v1_risk": round(float(average_precision_score(y, [r["risk"] for r in test])), 4),
            "refit_all_23_features": round(pr_auc(train, test, names), 4),
            "refit_launch_type_alone": round(pr_auc(train, test, [LAUNCH_TYPE]), 4),
            "refit_22_without_launch_type": round(pr_auc(train, test, [n for n in names if n != LAUNCH_TYPE]), 4)},
        "test_by_launch_type": {
            "launchpad": {"launches": int((lt == 1).sum()), "losses": int(y[lt == 1].sum())},
            "self_deployed": {"launches": int((lt == 0).sum()), "losses": int(y[lt == 0].sum())}},
        "post_hoc_by_family": by_family(train, test, names),
    }


def by_family(train: list[dict], test: list[dict], names: list[str]) -> dict:
    """Descriptive, post hoc: the Phase 11 scam family (`phase11_posthoc.FAMILY_SQL`)
    against the rest of the test set, with the models fitted once on the whole
    training set."""
    sets = {"family": [r for r in test if r["family"]], "without_family": [r for r in test if not r["family"]]}
    models = {k: (fit(train, n), n) for k, n in (("all_23", names), ("launch_type_alone", [LAUNCH_TYPE]),
                                                   ("22_without_launch_type", [x for x in names if x != LAUNCH_TYPE]))}
    out = {"train_family_launches": sum(r["family"] for r in train)}
    for k, rs in sets.items():
        y = np.array([r["t2"] for r in rs])
        e = {"launches": len(rs), "losses": int(y.sum()), "base_rate": round(float(y.mean()), 4)}
        if 0 < y.sum() < len(y):
            e["frozen_v1_risk"] = round(float(average_precision_score(y, [r["risk"] for r in rs])), 4)
            e.update({f"refit_{m}": round(ap(mod, rs, n), 4) for m, (mod, n) in models.items()})
        out[k] = e
    return out


def split(sets: dict) -> tuple[list[dict], list[dict]]:
    """The out-of-time split of `make_figures.fig06_decay`, unchanged."""
    rows = [r for side in ("TRAIN", "CAL", "EVAL") for r in sets[side] if r["t2"] is not None]
    train = [r for r in rows if r["launch"] < CUT]
    held = {r["family"] for r in train}
    test = [r for r in sets["CAL"] + sets["EVAL"] if r["t2"] is not None and CUT <= r["launch"] < TEST_END
            and r["family"] not in held]
    return train, test


def fit(train: list[dict], names: list[str]):
    return boosting().fit(matrix(train, names), np.array([r["t2"] for r in train]))


def ap(m, test: list[dict], names: list[str]) -> float:
    return float(average_precision_score(np.array([r["t2"] for r in test]), m.predict_proba(matrix(test, names))[:, 1]))


def pr_auc(train: list[dict], test: list[dict], names: list[str]) -> float:
    return ap(fit(train, names), test, names)


def main() -> None:
    sets = m6.load()
    names = sorted({k for r in sets["TRAIN"] for k in r if k.startswith(("t_", "g_", "r_"))})
    train, test = split(sets)
    y = np.array([r["t2"] for r in test])
    full = pr_auc(train, test, names)
    alone = pr_auc(train, test, [LAUNCH_TYPE])
    without = pr_auc(train, test, [n for n in names if n != LAUNCH_TYPE])
    lt = np.array([r[LAUNCH_TYPE] for r in test])
    doc = {"research_out_of_time": {}, "live": live_part(names)}
    doc["research_out_of_time"] = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "split": {"train": f"research launches before {CUT.date()}", "test": f"random cohort {CUT.date()} to "
                  f"{TEST_END.date()} (exclusive), training families excluded", "target": "t2 (buyer loss)",
                  "metric": "PR-AUC (average precision)", "learner": "phase5_model.boosting()"},
        "train": {"tokens": len(train), "losses": int(sum(r["t2"] for r in train))},
        "test": {"tokens": len(test), "losses": int(y.sum()), "base_rate": round(float(y.mean()), 4)},
        "pr_auc": {"all_23_features": round(full, 4), "launch_type_alone": round(alone, 4),
                   "22_features_without_launch_type": round(without, 4)},
        "test_by_launch_type": {
            "launchpad": {"tokens": int((lt == 1).sum()), "losses": int(y[lt == 1].sum())},
            "self_deployed": {"tokens": int((lt == 0).sum()), "losses": int(y[lt == 0].sum())}},
    }
    doc = {"generated_at": doc["research_out_of_time"].pop("generated_at"), **doc}
    OUT.write_text(json.dumps(doc, indent=1), encoding="utf8")
    print(json.dumps(doc, indent=1))


if __name__ == "__main__":
    main()
