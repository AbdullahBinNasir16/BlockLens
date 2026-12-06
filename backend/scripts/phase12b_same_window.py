"""Phase 12b, before Part D: both models on one window, and day against night.

    python -m scripts.phase12b_same_window   # -> reports/same_window.json

1. **Same window.** Frozen v1 (its logged live score) and `buyer-loss-live-1`
   (the C2 primary model, refitted here exactly as in C2) are scored on the
   same registered test launches, with exact labels. This holds for the
   primary window (template excluded) and the full window. Frozen v1's
   coverage of the window is checked: every test row must carry its logged
   score.
2. **Day against night.** The same test predictions, split by launch hour
   (PKT). Night is 00:00 to 06:00, as in the recovery plan. Each group gets
   its n, losses, base rate, PR-AUC, lift, and a bootstrap 95% interval
   (resampled within the group). Small groups are reported, not dropped.
   With very few losses the bootstrap degenerates, so the ranks of the
   night losses are recorded as well.
3. **Post hoc, from the leak audit:** the primary window again, without the
   drifted template variant the registered band misses.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
from sklearn.metrics import average_precision_score

from blocklens.config import SEEDS
from blocklens.store.db import session_factory
from sqlalchemy import text
from scripts.phase12_track_d import matrix
from scripts.phase12b_live_model import BOOT, BOUNDARY, PKT, TEST_END, fit, paired_ci, rows

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "reports" / "same_window.json"
VARIANT = (1.48e27, 1.49e27)


def boot_ci(y, p, rng) -> list[float] | None:
    n, v = len(y), []
    for _ in range(BOOT):
        i = rng.integers(0, n, n)
        if 0 < y[i].sum() < n:
            v.append(average_precision_score(y[i], p[i]))
    if len(v) < BOOT // 2:
        return None
    return [round(float(np.percentile(v, 2.5)), 4), round(float(np.percentile(v, 97.5)), 4)]


def block(y, scores: dict, rng) -> dict:
    base = float(y.mean()) if len(y) else 0.0
    out = {"launches": int(len(y)), "losses": int(y.sum()), "base_rate": round(base, 4)}
    if y.sum() == 0 or y.sum() == len(y):
        return out | {"note": "PR-AUC undefined: one class only"}
    for k, p in scores.items():
        ap = float(average_precision_score(y, p))
        out[k] = {"pr_auc": round(ap, 4), "lift": round(ap / base, 2), "ci": boot_ci(y, p, rng)}
    return out


def main() -> None:
    rs = rows()
    names = sorted(k for k in rs[0] if k.startswith(("t_", "g_", "r_")))
    train = [r for r in rs if r["launch"] < BOUNDARY]
    test = [r for r in rs if BOUNDARY <= r["launch"] < TEST_END]
    missing_v1 = sum(r.get("risk") is None for r in test)
    m = fit(train, names)
    rng = np.random.default_rng(SEEDS.phase12)

    doc = {"generated_at": datetime.now(timezone.utc).isoformat(),
           "window": {"from": min(r["launch"] for r in test).isoformat(),
                      "to": max(r["launch"] for r in test).isoformat()},
           "frozen_v1_missing_scores": missing_v1, "same_window": {}, "by_hour": {}}
    with session_factory()() as s:
        rc = {k: float(v) for k, v in s.execute(text(
            "select token_address, reserve_cutoff from live_prediction where chain = 'base' "
            "and dex = 'uniswap-v4' and reserve_cutoff is not null")).all()}
    variant = lambda r: rc.get(r["token"]) is not None and VARIANT[0] <= rc[r["token"]] < VARIANT[1]
    doc["variant_definition"] = ("post hoc (leak audit): uniswap-v4 with reserve_cutoff in [1.48e27, 1.49e27), "
                                 "just under the registered template band")
    for part, sel in (("primary", [r for r in test if not r["family"]]), ("full", test),
                      ("primary_minus_variant_posthoc", [r for r in test if not r["family"] and not variant(r)])):
        y = np.array([r["t2"] for r in sel])
        p_live = m.predict_proba(matrix(sel, names))[:, 1]
        p_v1 = np.array([r["risk"] for r in sel], dtype=float)
        b = block(y, {"frozen_v1": p_v1, "live_1": p_live}, rng)
        b["diff_ci_live_minus_v1"] = paired_ci(y, p_live, p_v1, np.random.default_rng(SEEDS.phase12))
        doc["same_window"][part] = b

        groups = {"night_00_06": lambda h: h < 6, "day_06_24": lambda h: h >= 6,
                  "00-06": lambda h: h < 6, "06-12": lambda h: 6 <= h < 12,
                  "12-18": lambda h: 12 <= h < 18, "18-24": lambda h: h >= 18}
        hrs = np.array([r["launch"].astimezone(PKT).hour for r in sel])
        if part == "primary_minus_variant_posthoc":
            continue
        doc["by_hour"][part] = {}
        night = hrs < 6
        doc.setdefault("night_loss_ranks", {})[part] = {
            k: {"within_night": [int(i) + 1 for i in np.where(y[night][(-s[night]).argsort()] == 1)[0]],
                "within_window": sorted(int(r) for r in ((-s).argsort().argsort() + 1)[night & (y == 1)]),
                "night_launches": int(night.sum())}
            for k, s in (("frozen_v1", p_v1), ("live_1", p_live))} if part == "primary" else None
        for g, f in groups.items():
            mask = np.array([f(h) for h in hrs])
            doc["by_hour"][part][g] = block(y[mask], {"frozen_v1": p_v1[mask], "live_1": p_live[mask]},
                                            np.random.default_rng(SEEDS.phase12))
    OUT.write_text(json.dumps(doc, indent=1), encoding="utf8")
    print(json.dumps(doc, indent=1))


if __name__ == "__main__":
    main()
