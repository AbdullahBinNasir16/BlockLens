"""Build the BlockLens presentation figures, the index page and the manifest.

    python visualizations/build_all.py            # renders from visualizations/data/*.json
    cd backend && python ../visualizations/queries.py   # refreshes the data first (read only)

Rendering never touches the database: every number comes from data/*.json
(written by queries.py) or a committed artefact under backend/reports/.
"""
from __future__ import annotations

import html
import json
import sys
from pathlib import Path

import numpy as np
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch, Rectangle

sys.path.insert(0, str(Path(__file__).resolve().parent))
import style as S  # noqa: E402
from style import plt  # noqa: E402

ROOT = Path(__file__).resolve().parent
D1 = json.loads((ROOT / "data" / "tier1.json").read_text(encoding="utf8"))

# ---------------------------------------------------------------------------
# registry: one entry per figure in the brief, built or not
# ---------------------------------------------------------------------------
REG: list[dict] = []


def reg(no, tier, name, title, claim, caption, n, source, status="built", reason=""):
    REG.append(dict(no=no, tier=tier, name=name, title=title, claim=claim, caption=caption, n=n,
                    source=source, status=status, reason=reason))


def fmt(x):
    return S.fmt(x)


# ---------------------------------------------------------------------------
# Tier 1
# ---------------------------------------------------------------------------
F = D1["funnel"]
STEP = {s["stage"]: s for s in F["steps"]}
LOGGED = F["steps"][0]["n"]
SCORED = STEP["Scored at minute 5"]["n"]
LABELLED = STEP["Labelled (exact 6-hour outcome)"]["n"]
TRAIN = STEP["Used in training (buyer-loss-live-1)"]["n"]
RANGE = "19 Oct to 6 Dec 2026"   # first logged launch to the last before the 6 Dec outage (PKT)


def fig01_pipeline():
    fig = S.canvas(top=0.80, bottom=0.10, left=0.02, right=0.98)
    ax = fig.add_axes([0.03, 0.08, 0.94, 0.76])
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 70)
    ax.axis("off")
    boxes = [
        ("Discover", "new Base Uniswap\nV3/V4 pools,\npolled every minute", None),
        ("Log", "every launch gets\na verdict row", f"{fmt(LOGGED)} launches"),
        ("Score at\nminute 5", "frozen model,\n23 features from\nthe first 5 minutes", f"{fmt(SCORED)} scored"),
        ("Resolve at\nhour 6", "price at 6 h against\nthe minute-5 price", f"{fmt(LABELLED)} labelled"),
        ("Learn", "retrain on the\nlabelled live record", f"{fmt(TRAIN)} trained on"),
    ]
    bw, gap, y0, bh = 16.4, 3.0, 22, 26
    xs = [1 + i * (bw + gap) for i in range(len(boxes))]
    for i, (x, (head, body, count)) in enumerate(zip(xs, boxes)):
        hi = i == 2
        ax.add_patch(FancyBboxPatch((x, y0), bw, bh, boxstyle="round,pad=0.4,rounding_size=1.2",
                                    facecolor=S.MAG if hi else "#f2f5f9", edgecolor=S.MAG, linewidth=2))
        c = "white" if hi else S.INK
        ax.text(x + bw / 2, y0 + bh - 3.2, head, ha="center", va="top", fontsize=19, fontweight="bold", color=c)
        ax.text(x + bw / 2, y0 + 8.8, body, ha="center", va="center", fontsize=S.T_SMALL + 1, color=c,
                linespacing=1.3)
        if count:
            S.num(ax, x + bw / 2, y0 - 4.5, count, size=S.T_BODY + 1, ha="center", va="top", fontweight="bold")
        if i < len(boxes) - 1:
            ax.add_patch(FancyArrowPatch((x + bw + 0.5, y0 + bh / 2), (x + bw + gap - 0.5, y0 + bh / 2),
                                         arrowstyle="-|>", mutation_scale=26, color=S.INK, linewidth=2.2))
    # feedback: Learn back to the model at Score
    ax.add_patch(FancyArrowPatch((xs[4] + bw / 2, y0 + bh + 1.2), (xs[2] + bw / 2, y0 + bh + 1.2),
                                 connectionstyle="arc3,rad=0.32", arrowstyle="-|>", mutation_scale=26,
                                 color=S.ACCENT, linewidth=2.4, linestyle=(0, (6, 3))))
    ax.text((xs[2] + xs[4] + bw) / 2, y0 + bh + 15.5,
            "feedback: the resolved outcomes train the next model", ha="center", va="bottom",
            fontsize=S.T_BODY, color=S.ACCENT, fontweight="bold")
    ax.text((xs[2] + xs[4] + bw) / 2, y0 + bh + 12.0,
            "buyer-loss-live-1 passed its registered gate; it is not served, buyer-loss-v1 stays live",
            ha="center", va="bottom", fontsize=S.T_SMALL, color=S.MUTED)
    ax.text(50, 4, "The scorer judges each launch once, at minute 5, and never revises it. "
            "The outcome is measured later and only then joins the training data.",
            ha="center", fontsize=S.T_BODY, color=S.INK)
    S.frame(fig, "BlockLens decides at minute 5 and learns from what happened by hour 6",
            f"The live system as built. n = {fmt(LOGGED)} logged launches, {RANGE} (PKT)",
            "visualizations/data/tier1.json (funnel query in visualizations/queries.py); "
            "backend/reports/live_model_c2.json")
    S.save(fig, "01_pipeline")
    reg(1, 1, "01_pipeline", "BlockLens decides at minute 5 and learns from what happened by hour 6",
        "The system judges each launch once at minute 5 and trains on outcomes measured at hour 6.",
        "Discover, log, score at minute 5, resolve at hour 6, learn; the dashed arrow is the feedback from "
        "resolved outcomes to the next model. buyer-loss-live-1 passed its registered gate but is not served.",
        f"{fmt(LOGGED)} logged, {fmt(SCORED)} scored, {fmt(LABELLED)} labelled, {fmt(TRAIN)} trained on; {RANGE}",
        "visualizations/data/tier1.json; backend/reports/live_model_c2.json")


def mpos(m):
    """Minutes to a log-like position that keeps minute 0 on the axis."""
    return np.log10(np.asarray(m, dtype=float) + 1)


def fig02_timeline():
    R = D1["research_rugs"]
    med = R["median_all"]["median"]
    obs = [m for m in R["minutes"] if m > 0]
    zero = sum(1 for m in R["minutes"] if m == 0)
    fig = S.canvas(top=0.78, bottom=0.17, left=0.05, right=0.97)
    ax = fig.add_subplot(111)
    ax.set_xlim(mpos(0) - 0.08, mpos(480))
    ax.set_ylim(-4.4, 7.2)
    ax.grid(False)
    for sp in ("left", "top", "right"):
        ax.spines[sp].set_visible(False)
    ax.set_yticks([])
    ax.axvspan(mpos(0), mpos(5), color="#eef3f8", zorder=0)
    ax.axvspan(mpos(5), mpos(360), color="#f8f1ef", zorder=0)
    ax.text((mpos(0) + mpos(5)) / 2, 6.6, "what the model sees", ha="center", fontsize=S.T_BODY, color=S.MAG,
            fontweight="bold")
    ax.text((mpos(5) + mpos(360)) / 2, 6.6, "what the label measures", ha="center", fontsize=S.T_BODY,
            color=S.ACCENT, fontweight="bold")
    # dots: each observed rug, stacked when close
    xs = mpos(obs)
    bins = np.round(xs / 0.035)
    level: dict = {}
    for x, b in zip(xs, bins):
        k = level.get(b, 0)
        level[b] = k + 1
        ax.scatter(x, 0.55 + k * 0.62, s=150, color=S.INK, zorder=3)
    for k in range(zero):
        ax.scatter(mpos(0), 0.55 + k * 0.62, s=150, facecolor="white", edgecolor=S.INK, linewidth=1.6,
                   hatch="////", zorder=3)
    marks = [(0, "launch", S.INK), (5, "minute 5\nDECIDE", S.MAG), (med, f"minute {med:.0f}\nmedian rug", S.INK),
             (360, "hour 6\nLABEL", S.ACCENT)]
    for m, lab, c in marks:
        ax.axvline(mpos(m), color=c, linewidth=2.6 if m in (5, 360) else 1.6,
                   linestyle="-" if m != med else (0, (5, 3)), zorder=2)
        ax.text(mpos(m), -0.45, lab, ha="center", va="top", fontsize=S.T_BODY, color=c, fontweight="bold",
                linespacing=1.15, bbox=dict(boxstyle="round,pad=0.25", facecolor="white", edgecolor="none"))
    ticks = [0, 1, 2, 5, 10, 15, 30, 60, 120, 360]
    ax.set_xticks(mpos(ticks), [str(t) for t in ticks])
    S.mono_ticks(ax)
    ax.set_xlabel("minutes after launch (log scale)")
    ax.annotate("", xy=(mpos(med), -3.0), xytext=(mpos(5), -3.0),
                arrowprops=dict(arrowstyle="-|>", color=S.INK, linewidth=2, mutation_scale=22))
    ax.text((mpos(5) + mpos(med)) / 2, -3.3, f"{med - 5:.0f} min after the decision", ha="center", va="top",
            fontsize=S.T_SMALL + 1, fontfamily=S.MONO,
            bbox=dict(boxstyle="round,pad=0.2", facecolor="white", edgecolor="none"))
    ax.text(mpos(0.35), 2.6, f"{zero} untradeable pools\n(hatched): no rug time\nobservable",
            fontsize=S.T_SMALL, color=S.MUTED, va="center", ha="left")
    r0, r1 = R["launch_range"][0][:10], R["launch_range"][1][:10]
    S.frame(fig, "The median rug lands ten minutes after the model has decided",
            f"Research set: one dot per labelled rug at the minute it died. n = {R['n']} "
            f"({len(obs)} observed, {zero} untradeable), launches 27 Jun to 10 Jul 2026",
            "backend/reports/leakage_audit.json (A1_censoring.tokens); median over all 28 = "
            f"{med:.2f} min; over the 20 observed = {np.median(obs):.1f} min")
    S.save(fig, "02_launch_timeline")
    reg(2, 1, "02_launch_timeline", "The median rug lands ten minutes after the model has decided",
        "Rugs die after the minute-5 decision and well inside the 6-hour label window.",
        f"Launch, minute 5 (decide), minute {med:.0f} (median rug), hour 6 (label), on a log scale. Each dot is "
        f"one labelled rug in the research set; the {zero} hatched dots at minute 0 are untradeable pools with no "
        f"observable rug time. Median over all 28 = {med:.2f} min; over the 20 observed = {np.median(obs):.1f} min.",
        f"{R['n']} labelled rugs (research set), launches {r0} to {r1}",
        "backend/reports/leakage_audit.json")


def fig03_funnel():
    steps = F["steps"]
    fig = S.canvas(top=0.80, bottom=0.10, left=0.03, right=0.97)
    ax = fig.add_axes([0.26, 0.14, 0.27, 0.62])
    n = len(steps)
    y = np.arange(n)[::-1]
    vmax = steps[0]["n"]
    ax.set_xlim(0, vmax * 1.32)
    ax.set_ylim(-0.6, n - 0.4)
    yax = ax.get_yaxis_transform()   # x in axes fraction, y in data
    short = {
        "Labelled (exact 6-hour outcome)": "Labelled\n(exact 6-hour outcome)",
        "Used in training (buyer-loss-live-1)": "Used in training\n(buyer-loss-live-1)",
    }
    for yi, s in zip(y, steps):
        last = s is steps[-1]
        ax.barh(yi, s["n"], height=0.62, color=S.MAG if last else S.MAG_LIGHT, edgecolor=S.MAG, linewidth=1.4)
        S.num(ax, s["n"] + vmax * 0.02, yi, fmt(s["n"]), size=S.T_BODY + 1, va="center", fontweight="bold")
        ax.text(-0.03, yi, short.get(s["stage"], s["stage"]), transform=yax, ha="right", va="center",
                fontsize=S.T_BODY, color=S.INK, linespacing=1.15, fontweight="bold" if last else "normal")
    ax.set_yticks([])
    ax.set_xticks([0, 25000, 50000, 75000, 100000], ["0", "25k", "50k", "75k", "100k"])
    S.mono_ticks(ax)
    ax.set_xlabel("launches")
    ax.grid(axis="y", visible=False)
    # drop-offs, named, beside the gap between the two steps they separate
    reason = {
        "missed during outages (host asleep)": "missed in outages (host asleep)",
        "not a launch (token existed a day earlier)": "not a launch (token a day old)",
        "resolved but late or outside the validity rule": "resolved late or outside the rule",
        "held out as the registered test, 20 to 24 Nov": "held out: registered test, 20–24 Nov",
        "launched after the test window or resolved after registration": "after the test, or resolved later",
    }
    for yi, s in zip(y, steps):
        if not s["drop"]:
            continue
        items = sorted(s["drop"].items(), key=lambda kv: -kv[1])
        ax.text(1.14, yi + 0.5, "\n".join(f"−{fmt(v):>7}  {reason.get(k, k)}" for k, v in items), transform=yax,
                fontsize=S.T_SMALL, color=S.MUTED, va="center", fontfamily=S.MONO, linespacing=1.2,
                clip_on=False)
        ax.annotate("", xy=(1.11, yi + 0.12), xytext=(1.11, yi + 0.88), xycoords=yax, textcoords=yax,
                    arrowprops=dict(arrowstyle="-|>", color=S.MUTED, linewidth=1.4, mutation_scale=14))
    ax.text(1.14, n - 0.4, "dropped between steps, and why", transform=yax, fontsize=S.T_BODY, color=S.INK,
            fontweight="bold", va="bottom")
    S.frame(fig, f"Of {fmt(LOGGED)} logged launches, {fmt(TRAIN)} became training data",
            f"Every launch the live system logged, {RANGE} (PKT), followed to the training set of buyer-loss-live-1",
            "visualizations/queries.py (FUNNEL_STATUS_SQL, FUNNEL_LABEL_SQL) -> data/tier1.json; "
            "split as in backend/scripts/phase12b_live_model.py")
    S.save(fig, "03_data_funnel")
    drops = "; ".join(f"{s['stage']}: " + ", ".join(f"{k} {fmt(v)}" for k, v in s["drop"].items())
                      for s in steps if s["drop"])
    reg(3, 1, "03_data_funnel", f"Of {fmt(LOGGED)} logged launches, {fmt(TRAIN)} became training data",
        "Most of the attrition is outages and launches outside the scoreable population, not the model.",
        "Logged, seen by the scorer, scoreable, scored at minute 5, labelled with an exact 6-hour outcome, and "
        "used to train buyer-loss-live-1, with each drop named. " + drops + ".",
        " → ".join(fmt(s["n"]) for s in steps) + f"; launches {RANGE}",
        "visualizations/queries.py → data/tier1.json")


def fig04_rug_hist():
    R = D1["research_rugs"]
    obs = [m for m in R["minutes"] if m > 0]
    zero = sum(1 for m in R["minutes"] if m == 0)
    fig = S.canvas(top=0.80, bottom=0.14, left=0.08, right=0.96)
    ax = fig.add_subplot(111)
    edges = np.geomspace(5, 360, 13)   # bins start at the decision point, end at the label
    cnt, _ = np.histogram(obs, bins=edges)
    ax.bar(edges[:-1], cnt, width=np.diff(edges), align="edge", color=S.MAG, edgecolor="white", linewidth=1.5)
    ax.bar(0.62, zero, width=0.2, color="white", edgecolor=S.INK, hatch="////", linewidth=1.6)
    ax.set_xscale("log")
    ax.set_xlim(0.45, 480)
    ax.set_ylim(0, max(max(cnt), zero) * 1.3)
    ax.set_xticks([0.62, 1, 5, 15, 60, 360], ["0", "1", "5", "15", "60", "360"])
    ax.xaxis.set_minor_locator(plt.NullLocator())
    S.mono_ticks(ax)
    ax.set_xlabel("minute the rug happened, after launch (log scale; 0 shown separately)")
    ax.set_ylabel("labelled rugs (count)")
    top = ax.get_ylim()[1]
    for x, lab, c, ha, k in ((5, "minute 5: decision", S.MAG, "left", 1.07), (360, "hour 6: label", S.ACCENT,
                                                                             "right", 0.93)):
        ax.axvline(x, color=c, linewidth=2.6)
        ax.text(x * k, top * 0.97, lab, color=c, fontsize=S.T_BODY, fontweight="bold", va="top", ha=ha)
    ax.text(0.8, zero * 0.55, f"{zero} untradeable\npools, no rug\ntime observable", ha="left",
            va="center", fontsize=S.T_SMALL, color=S.MUTED)
    for x0, x1, c in zip(edges[:-1], edges[1:], cnt):
        if c:
            S.num(ax, np.sqrt(x0 * x1), c + 0.12, str(c), size=S.T_BODY, ha="center", va="bottom")
    S.frame(fig, "No observed rug happened before the minute-5 decision",
            f"Research set: time to rug for every labelled rug. n = {R['n']} ({len(obs)} observed, 0 before "
            f"minute 5; {zero} untradeable)",
            "backend/reports/leakage_audit.json (A1_censoring.tokens; rug = pool holdings at or below 10% of "
            "running peak, from transfers inside launch + 24 h)")
    S.save(fig, "04_time_to_rug")
    reg(4, 1, "04_time_to_rug", "No observed rug happened before the minute-5 decision",
        "In the research set, 0 of 20 observed rugs happened before minute 5; all 20 fell inside 6 hours.",
        f"Histogram of rug minute on log-spaced bins, with lines at minute 5 and hour 6. The {zero} untradeable "
        "pools have no observable rug time and are drawn hatched at 0, not counted as rugs at minute 0. "
        f"Quartiles of the observed: {', '.join(f'{q:.1f}' for q in np.percentile(obs, [25, 50, 75]))} min.",
        f"{R['n']} labelled rugs (20 observed, {zero} untradeable)", "backend/reports/leakage_audit.json")


def fig05_censoring():
    C = D1["censoring"]["live"]
    G = C["groups"]
    fig = S.canvas(top=0.80, bottom=0.14, left=0.20, right=0.95)
    ax = fig.add_axes([0.20, 0.31, 0.74, 0.43])
    order = [("all", "All losses"), ("template", "Template"), ("non-template", "Not template")]
    y = np.array([2.3, 1.0, 0.0])
    ax.set_xlim(0, 100)
    ax.set_ylim(-0.55, 2.85)
    yax = ax.get_yaxis_transform()
    for yi, (k, lab) in zip(y, order):
        g = G[k]
        tot = g["before_minute_5"] + g["minute_5_to_6h"]
        p = 100 * g["before_minute_5"] / tot
        h = 0.78 if k == "all" else 0.62
        ax.barh(yi, p, height=h, color=S.CAT[0], hatch="//", edgecolor="white", linewidth=0)
        ax.barh(yi, 100 - p, left=p, height=h, color=S.CAT[4], edgecolor=S.MUTED, linewidth=1.0)
        ax.text(-0.015, yi + 0.1, lab, transform=yax, ha="right", va="bottom",
                fontsize=S.T_BODY + (2 if k == "all" else 0), fontweight="bold" if k == "all" else "normal")
        ax.text(-0.015, yi - 0.05, f"n = {fmt(tot)}", transform=yax, ha="right", va="top",
                fontsize=S.T_SMALL, fontfamily=S.MONO, color=S.MUTED)
        inside = p > 18
        S.num(ax, (p / 2) if inside else p + 1.2, yi, f"{p:.0f}%", size=S.T_BODY + (6 if k == "all" else 2),
              ha="center" if inside else "left", va="center", fontweight="bold",
              color="white" if inside else S.INK,
              bbox=dict(boxstyle="round,pad=0.15", facecolor=S.CAT[0], edgecolor="none") if inside else None)
        S.num(ax, 99, yi, f"{100 - p:.0f}%", size=S.T_BODY, ha="right", va="center", color=S.INK)
    ax.set_xlim(0, 100)
    ax.set_ylim(-0.55, 2.85)
    ax.set_yticks([])
    ax.set_xticks([0, 25, 50, 75, 100], ["0", "25", "50", "75", "100"])
    S.mono_ticks(ax)
    ax.set_xlabel("% of launches that lost money within 6 hours")
    ax.grid(axis="y", visible=False)
    ax.add_patch(Rectangle((0, 3.0), 2.6, 0.2, facecolor=S.CAT[0], edgecolor="white", hatch="//",
                           linewidth=0, clip_on=False))
    ax.text(3.4, 3.1, "dead before minute 5 (empty pool: outside the domain)", va="center",
            fontsize=S.T_SMALL + 1, clip_on=False)
    ax.add_patch(Rectangle((60, 3.0), 2.6, 0.2, facecolor=S.CAT[4], edgecolor=S.MUTED, clip_on=False))
    ax.text(63.4, 3.1, "lost money from minute 5 to hour 6", va="center", fontsize=S.T_SMALL + 1,
            clip_on=False)
    fig.text(0.04, 0.075,
             "A pool pulled before minute 5 has no liquidity at minute 5, so a buyer at minute 5 cannot buy it: "
             "these launches were never asked about, not missed.\n"
             "Non-template scams are fast (84% dead by minute 5); the template is comparatively slow (11%).\n"
             "The dark share is an upper bound on buyer losses: a pulled pool may have had no buyers.",
             fontsize=S.T_SMALL, color=S.INK, va="bottom", linespacing=1.35)
    S.frame(fig, "Almost half of six-hour losses are already dead before the decision point",
            f"Live launches that lost money within 6 hours. n = {fmt(G['all']['before_minute_5'] + G['all']['minute_5_to_6h'])}, "
            f"launches 19 Oct to 24 Nov 2026 ({fmt(C['resolved_scored'])} resolved scored launches)",
            "backend/reports/censoring_exposure.json (scripts/censoring_exposure.py); template: FAMILY_V2 on "
            "scored, name proxy (93% precision) on pulled")
    S.save(fig, "05_censoring_split")
    reg(5, 1, "05_censoring_split", "Almost half of six-hour losses are already dead before the decision point",
        "47% of six-hour losses are dead before minute 5 and outside the product's domain; non-template scams "
        "are fast (84%), the template slow (11%).",
        "Losses inside 6 hours split into dead before minute 5 (pulled, not scored) and minute 5 to hour 6 "
        "(resolved buyer losses), for all, template and non-template launches. Upper bound on buyer losses: a "
        "pulled pool may have had no buyers. Template: FAMILY_V2 on scored launches, name proxy on pulled ones.",
        f"{fmt(G['all']['before_minute_5'] + G['all']['minute_5_to_6h'])} losses (template "
        f"{fmt(G['template']['before_minute_5'] + G['template']['minute_5_to_6h'])}, non-template "
        f"{fmt(G['non-template']['before_minute_5'] + G['non-template']['minute_5_to_6h'])}); launches to 24 Nov 2026",
        "backend/reports/censoring_exposure.json")


# ---------------------------------------------------------------------------
# Tiers 2-5: registered, not yet built (Tier 1 is the house-style checkpoint)
# ---------------------------------------------------------------------------
PENDING = "pending: awaiting the house-style check after Tier 1"
LATER = [
    (6, 2, "06_feature_importance", "Feature importance (permutation, top 20)", "phase5/6 permutation importance artefact (report fig07)"),
    (7, 2, "07_feature_separation", "Feature separation panel", "live_prediction.features, labelled launches"),
    (8, 2, "08_same_block_buying", "Same-block buying, one real launch", "store swaps for one launch"),
    (9, 2, "09_concentration", "Largest-wallet share, losses against survivors", "live_prediction.features"),
    (10, 2, "10_funding_source", "Funding source breakdown", "to be checked: funding labels in the store"),
    (11, 3, "11_cluster_graph", "A real cluster, drawn as a graph", "reports/cluster_cases.md (report fig10)"),
    (12, 3, "12_cluster_sizes", "Cluster size distribution", "store clusters"),
    (13, 3, "13_comovement", "Co-movement lift", "co-movement artefact (report fig09)"),
    (14, 4, "14_lift_comparison", "Lift comparison on the C2 window", "backend/reports/live_model_c2.json, same_window.json"),
    (15, 4, "15_pr_curves", "Precision-recall curves, same window", "C2 test window scores"),
    (16, 4, "16_calibration", "Calibration before and after", "backend/reports/live_model_c4.json"),
    (17, 4, "17_score_separation", "Score separation", "C2 test window scores"),
    (18, 4, "18_temporal_split", "Temporal split with outages", "live_prediction + outage table"),
    (19, 4, "19_cadence", "Retraining cadence (fig13, restyled)", "backend/reports/decay_cadence.json"),
    (20, 4, "20_track_d_gate", "Track D gate (failed)", "Track D artefact"),
    (21, 5, "21_category_graph", "Category graph, radial", "backend/reports/category_landscape json"),
    (22, 5, "22_hype_series", "Hype series, full record", "backend/reports/category_hype_full.json"),
    (23, 5, "23_rwa", "RWA with and without the template", "backend/reports/category_hype_full.json"),
    (24, 5, "24_disguise", "Disguise (restyled)", "backend/reports/category_disguise.json"),
    (25, 5, "25_quantum_wave", "Quantum wave (emerging, outcomes not in)", "backend/reports/category_hype_full.json"),
]

TIERS = {1: "Tier 1 · the system", 2: "Tier 2 · what the model looks at", 3: "Tier 3 · the wallet graph",
         4: "Tier 4 · the result", 5: "Tier 5 · findings"}


def write_index():
    parts = []
    for t, label in TIERS.items():
        rows = [r for r in REG if r["tier"] == t]
        parts.append(f'<h2 id="tier{t}">{html.escape(label)}</h2>')
        for r in rows:
            if r["status"] != "built":
                parts.append(f'<div class="pending"><b>{r["no"]}. {html.escape(r["title"])}</b> · not built yet '
                             f'({html.escape(r["reason"])})</div>')
                continue
            parts.append(f"""<figure id="f{r['no']}">
  <img src="figures/{r['name']}.png" alt="{html.escape(r['title'])}" loading="lazy">
  <figcaption>
    <div class="t">{r['no']}. {html.escape(r['title'])}</div>
    <div>{html.escape(r['caption'])}</div>
    <div class="n">n: {html.escape(r['n'])}</div>
    <div class="f">figures/{r['name']}.{{svg,pdf,png}} · <a href="figures/greyscale/{r['name']}.png">greyscale proof</a> · source: {html.escape(r['source'])}</div>
  </figcaption>
</figure>""")
    nav = "".join(f'<a href="#tier{t}">{html.escape(l)}</a>' for t, l in TIERS.items())
    built = sum(r["status"] == "built" for r in REG)
    page = f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>BlockLens figures</title>
<style>
 body {{ font: 16px/1.5 "Segoe UI", system-ui, sans-serif; color: #1d1d1f; background: #f4f4f4; margin: 0; }}
 main {{ max-width: 1400px; margin: 0 auto; padding: 24px 16px 80px; }}
 h1 {{ font-size: 26px; margin: 8px 0 4px; }}
 h2 {{ font-size: 15px; letter-spacing: .06em; text-transform: uppercase; color: #5f6368; margin: 48px 0 12px;
       border-top: 1px solid #d0d0d0; padding-top: 14px; }}
 nav a {{ margin-right: 18px; font-size: 14px; }}
 figure {{ margin: 0 0 36px; background: #fff; border: 1px solid #e0e0e0; padding: 14px; }}
 figure img {{ width: 100%; height: auto; display: block; }}
 figcaption {{ margin-top: 10px; font-size: 15px; }}
 .t {{ font-weight: 700; font-size: 17px; margin-bottom: 4px; }}
 .n {{ margin-top: 6px; font-family: Consolas, monospace; font-size: 14px; }}
 .f {{ margin-top: 4px; font-family: Consolas, monospace; font-size: 12px; color: #5f6368; }}
 .pending {{ color: #5f6368; font-size: 14px; padding: 6px 0; border-bottom: 1px dashed #d0d0d0; }}
</style></head><body><main>
<h1>BlockLens presentation figures</h1>
<p style="color:#5f6368">{built} of {len(REG)} built. Every number traces to visualizations/data/*.json or a committed artefact; see MANIFEST.md.</p>
<nav>{nav}</nav>
{''.join(parts)}
</main></body></html>"""
    (ROOT / "index.html").write_text(page, encoding="utf8")


def write_manifest():
    lines = ["# Visualizations manifest", "",
             "One row per figure in the brief. **Claim** is the single sentence the figure supports; use it to "
             "match a slide sentence to its figure. Every built figure is in `figures/` as SVG, PDF and PNG "
             "(200 dpi), with a greyscale proof in `figures/greyscale/`.", "",
             "Data: `queries.py` runs the read-only SQL and writes `data/*.json`; `build_all.py` renders only "
             "from those files and committed artefacts under `backend/reports/`.", "",
             "| # | File | Claim | Data source | Status |", "|---|---|---|---|---|"]
    for r in sorted(REG, key=lambda r: r["no"]):
        st = "built" if r["status"] == "built" else f"not built: {r['reason']}"
        claim = r["claim"].replace("|", "\\|")
        lines.append(f"| {r['no']} | `{r['name']}` | {claim} | {r['source']} | {st} |")
    (ROOT / "MANIFEST.md").write_text("\n".join(lines) + "\n", encoding="utf8")


def main():
    fig01_pipeline()
    fig02_timeline()
    fig03_funnel()
    fig04_rug_hist()
    fig05_censoring()
    for no, tier, name, title, src in LATER:
        reg(no, tier, name, title, "(not built)", "", "", src, status="pending", reason=PENDING)
    write_index()
    write_manifest()
    print(f"built {sum(r['status'] == 'built' for r in REG)} of {len(REG)}")


if __name__ == "__main__":
    main()
