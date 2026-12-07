"""Censoring exposure: how many rugs happen before the minute-5 decision?

**How to read it.** A launch pulled before minute 5 has no liquidity at
minute 5, so a buyer at minute 5 cannot buy it. Those launches are outside the
product's domain (the scoreable population), not a blind spot: the model was
never asked about them. The share is an upper bound on buyer losses, because a
pool pulled by minute 5 may have had no buyers. The template/non-template
split is a finding about speed: non-template scams are fast, the template is
comparatively slow.

    python -m scripts.censoring_exposure   # -> reports/censoring_exposure.json, figures/censoring_exposure.*

Read only. Two sources, because neither has everything:
- **Research set (n = 28 labelled rugs):** an exact rug minute per token, from
  `reports/leakage_audit.json` (A1). The 8 at minute 0 are the untradeable
  v4 pools of A3 (holdings never visible), not rugs observed at minute 0.
- **Live record:** no time-of-loss is stored (the resolver keeps only the
  6-hour price). What is stored is the two-way split: launches whose liquidity
  was already pulled by minute 5 (not scored), against resolved buyer losses
  between minute 5 and 6 hours. Same window and validity filter as the
  14,326 resolved launches.

Template: scored launches use `FAMILY_V2_SQL`. Unscored (pulled) launches have
no minute-5 reserve, so they use the template-name proxy of
`category_hype_full` (93% precision, 100% recall on scored).
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
from sqlalchemy import text

from blocklens.live import resolver as rv
from blocklens.store.db import session_factory
from scripts.category_hype_full import key
from scripts.category_landscape import INK, plt, save
from scripts.phase11_posthoc import FAMILY_V2_SQL

ROOT = Path(__file__).resolve().parents[1]
END = "2026-11-24 11:53:05+05"  # end of the 14,326-launch resolved window


def live() -> dict:
    with session_factory()() as s:
        pulled = s.execute(text(f"""select m.name, m.symbol from live_prediction p
            left join token_metadata m using (chain, token_address)
            where p.chain='base' and p.status = 'not scored: liquidity already pulled by minute 5'
              and {rv.VALID_SQL} and p.launch_ts <= cast(:e as timestamptz)"""), {**rv.VALID_PARAMS, "e": END}).all()
        sc = s.execute(text(f"""select m.name, m.symbol, p.buyer_loss, coalesce({FAMILY_V2_SQL}, false)
            from live_prediction p left join token_metadata m using (chain, token_address)
            where p.chain='base' and p.status='scored' and p.scored_at <= p.launch_ts + interval '6 hours'
              and {rv.VALID_SQL} and p.launch_ts <= cast(:e as timestamptz)"""), {**rv.VALID_PARAMS, "e": END}).all()
    tn = {key(n, y) for n, y, _, f in sc if f and key(n, y) != ("", "")}
    res = [r for r in sc if r[2] is not None]
    after = {"all": sum(1 for r in res if r[2]), "template": sum(1 for r in res if r[2] and r[3])}
    before = {"all": len(pulled), "template": sum(1 for n, y in pulled if key(n, y) in tn)}
    for d in (after, before):
        d["non-template"] = d["all"] - d["template"]
    return {"window_end": END, "resolved_scored": len(res),
            "groups": {g: {"before_minute_5": before[g], "minute_5_to_6h": after[g],
                           "share_before_minute_5": round(before[g] / (before[g] + after[g]), 3)}
                       for g in ("all", "template", "non-template")}}


def research() -> dict:
    a1 = json.loads((ROOT / "reports" / "leakage_audit.json").read_text(encoding="utf8"))["A1_censoring"]
    m = sorted(t["rug_minute"] for t in a1["tokens"] if t["label"] == "RUG" and t["rug_minute"] is not None)
    obs = [x for x in m if x > 0]
    return {"minutes": m, "n": len(m), "at_minute_0_untradeable": sum(x == 0 for x in m),
            "observed": len(obs), "observed_before_5": sum(x < 5 for x in obs),
            "observed_5_to_360": sum(5 <= x <= 360 for x in obs), "after_360": sum(x > 360 for x in m),
            "observed_quartiles": [float(np.percentile(obs, q)) for q in (0, 25, 50, 75, 100)]}


def main() -> None:
    R, L = research(), live()
    fig, (a, b) = plt.subplots(1, 2, figsize=(7.4, 3.6), gridspec_kw={"width_ratios": [1.15, 1]})

    edges = np.geomspace(1, 400, 14)
    obs = [x for x in R["minutes"] if x > 0]
    a.hist(obs, bins=edges, color="#888888", edgecolor="white")
    a.bar(0.7, R["at_minute_0_untradeable"], width=0.25, color="white", edgecolor=INK, hatch="////")
    a.set_xscale("log")
    a.set_xlim(0.5, 450)
    a.set_xticks([0.7, 5, 15, 60, 360], ["0*", "5", "15", "60", "360"])
    for x, lab in ((5, "minute 5\n(decision)"), (360, "6 h\n(label)")):
        a.axvline(x, color="#D55E00", linewidth=1.3)
        a.text(x * 1.08, a.get_ylim()[1] * 0.97, lab, fontsize=6.8, color="#D55E00", va="top")
    a.set_xlabel("rug minute after launch (log scale)", fontsize=7.5)
    a.set_ylabel("labelled rugs", fontsize=7.5)
    a.set_title(f"Research set: exact rug minute, n = {R['n']}\n"
                f"{R['observed_before_5']} of {R['observed']} observed rugs before minute 5", fontsize=8)
    a.tick_params(labelsize=7)

    groups = ["all", "template", "non-template"]
    y = np.arange(len(groups))[::-1]
    for yi, g in zip(y, groups):
        G = L["groups"][g]
        tot = G["before_minute_5"] + G["minute_5_to_6h"]
        p = 100 * G["before_minute_5"] / tot
        b.barh(yi, p, color="#D55E00", height=0.55)
        b.barh(yi, 100 - p, left=p, color="#bbbbbb", height=0.55)
        b.text(1, yi, f"{p:.0f}%  ({G['before_minute_5']:,})", va="center", fontsize=7, color="white" if p > 25 else INK)
        b.text(99, yi, f"({G['minute_5_to_6h']:,})", va="center", ha="right", fontsize=7)
    b.set_yticks(y, [f"{g}\n(n = {L['groups'][g]['before_minute_5'] + L['groups'][g]['minute_5_to_6h']:,})" for g in groups],
                 fontsize=7)
    b.set_xlim(0, 100)
    b.set_xlabel("% of losses inside 6 h", fontsize=7.5)
    b.set_title("Live: dead before minute 5 (orange, outside the domain)\nvs 5 min to 6 h; no per-loss time stored, two bins only",
                fontsize=8)
    b.tick_params(labelsize=7)
    fig.tight_layout(rect=(0, 0.2, 1, 1))
    fig.text(0.01, 0.005,
             "Pools pulled before minute 5 are empty at minute 5, so a buyer at minute 5 cannot buy them: they are outside the scoreable\n"
             "population, not missed by the model. Orange is an upper bound on buyer losses (a pulled pool may have had no buyers).\n"
             "Non-template scams are fast (84% dead by minute 5); the template is comparatively slow (11%).\n"
             "* minute 0: 8 untradeable v4 pools (leakage audit A3), holdings never visible, not a rug seen at minute 0.\n"
             "Live: pulled by minute 5 = not scored; 5 min to 6 h = resolved buyer losses (price at 6 h <= half the minute-5 price),\n"
             f"launches to 24 Nov, {L['resolved_scored']:,} resolved. Template: FAMILY_V2 on scored, name proxy (93% precision) on pulled.",
             fontsize=6.2, color="#333333", style="italic", va="bottom")
    save(fig, "censoring_exposure")
    g = L["groups"]
    out = {"statement": (
        f"Of the live launches that lose money within six hours, {100 * g['all']['share_before_minute_5']:.0f}% "
        "are already dead before our decision point. Those pools are empty by minute 5, so they cannot harm a "
        "buyer at minute 5. The system addresses launches that survive their first five minutes, not all launches."),
        "caveat": "Upper bound on buyer losses: a pool pulled by minute 5 may have had no buyers to lose money.",
        "speed_finding": (
            f"Non-template scams are fast ({100 * g['non-template']['share_before_minute_5']:.0f}% of their losses "
            f"are dead by minute 5); the template is comparatively slow "
            f"({100 * g['template']['share_before_minute_5']:.0f}%)."),
        "not_this": "Not 'the model misses these losses': it was never asked about them (scoreable population).",
        "research": R, "live": L}
    (ROOT / "reports" / "censoring_exposure.json").write_text(json.dumps(out, indent=1), encoding="utf8")
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
