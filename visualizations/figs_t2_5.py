"""Tiers 2 to 5 of the presentation figures. Imported by build_all.py.

Every number comes from visualizations/data/tier2_4.json, data/tier5.json
(written by queries_t2_4.py and queries_t5.py) or a committed artefact.
"""
from __future__ import annotations

import json
import math
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np
from matplotlib.cm import ScalarMappable
from matplotlib.lines import Line2D
from matplotlib.patches import Circle, FancyArrowPatch, Patch, PathPatch, Rectangle
from matplotlib.path import Path as MPath

import style as S
from style import plt

ROOT = Path(__file__).resolve().parent
REPO = ROOT.parent
REP = REPO / "backend" / "reports"
sys.path.insert(0, str(REPO / "backend"))
from blocklens.live.explain import LABELS  # noqa: E402

PKT = timezone(timedelta(hours=5))


def _j(p):
    return json.loads(Path(p).read_text(encoding="utf8"))


D = _j(ROOT / "data" / "tier2_4.json")
T5 = _j(ROOT / "data" / "tier5.json")
fmt = S.fmt


def lab(f):
    return LABELS.get(f, f)


def wilson(k, n, z=1.96):
    if n == 0:
        return (0.0, 0.0)
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (max(0.0, c - h), min(1.0, c + h))


def d_(s):
    return datetime.fromisoformat(s)


def rng_txt(a, b):
    a, b = d_(a).astimezone(PKT), d_(b).astimezone(PKT)
    return f"{a:%-d %b} to {b:%-d %b %Y}".replace("%-d", "") if False else f"{a.day} {a:%b} to {b.day} {b:%b %Y}"


# ---------------------------------------------------------------------------
# Tier 2
# ---------------------------------------------------------------------------
def fig06(reg):
    top = _j(REPO / "results" / "manifest.json")["figures"]["permutation_importance_top20"]
    fig = S.canvas(top=0.80, bottom=0.14, left=0.33, right=0.95)
    ax = fig.add_subplot(111)
    y = np.arange(len(top))[::-1]
    means = [t["mean"] for t in top]
    sds = [t["std"] for t in top]
    cols = [S.MAG if t["feature"].startswith(("t_", "r_")) else S.MAG_LIGHT for t in top]
    ax.barh(y, means, xerr=sds, color=cols, edgecolor=S.MAG, linewidth=1.2,
            hatch=["" if t["feature"].startswith(("t_", "r_")) else "//" for t in top],
            error_kw=dict(ecolor=S.INK, lw=1.4, capsize=4))
    ax.set_yticks(y, [lab(t["feature"]) for t in top], fontsize=S.T_SMALL + 1)
    ax.axvline(0, color=S.INK, linewidth=1)
    ax.set_xlabel("drop in PR-AUC when the feature is shuffled (mean of 30 repeats, ±1 s.d.)")
    ax.grid(axis="y", visible=False)
    S.mono_ticks(ax)
    for t_ in ax.get_yticklabels():
        t_.set_fontfamily(S.SANS)
    for yi, m, sd in zip(y, means, sds):
        if m >= 0.01:
            S.num(ax, m + sd + 0.006, yi, f"{m:.3f}", size=S.T_SMALL, va="center")
    ax.legend(handles=[Patch(facecolor=S.MAG, edgecolor=S.MAG, label="trading and launch features"),
                       Patch(facecolor=S.MAG_LIGHT, edgecolor=S.MAG, hatch="//", label="wallet-graph features")],
              loc="lower right")
    S.frame(fig, "The price run-up in the first five minutes carries the model",
            "Permutation importance, gradient boosting, research cohort: n = 179 tokens (64 losses), Jan to Apr 2026",
            "results/manifest.json (permutation_importance_top20, make_figures.py fig07_importance); "
            "what the model relies on, not what causes a loss")
    S.save(fig, "06_feature_importance")
    reg(6, 2, "06_feature_importance", "The price run-up in the first five minutes carries the model",
        "Price run-up by minute 5 is the feature the model relies on most (drop 0.335 in PR-AUC); graph features "
        "carry little weight.",
        "The 20 features whose shuffling most reduces gradient boosting's PR-AUC on held-out research data (30 "
        "repeats, ±1 s.d.). Permutation importance, not split-based. Hatched bars are wallet-graph features.",
        "179 tokens (64 losses), research random cohort before 20 Apr 2026; 30 repeats",
        "results/manifest.json (make_figures.py fig07_importance)")


SEP = [
    ("t_unique_buyers", "distinct buyers by minute 5", "log", "buyers"),
    ("t_first_buy_delay_s", "seconds from pool creation to the first buy", "log", "seconds"),
    ("t_top_buyer_share", "largest buyer's share of all buying", "lin", "share of buying"),
    ("t_same_block_buyers", "buyers within 2 s of pool creation", "log", "buyers"),
    ("g_prior_tokens_mean", "tokens each buyer bought before (graph prior)", "log", "prior tokens per buyer"),
]


def _hist_pair(ax, lo, nl, kind, unit):
    lo, nl = np.asarray(lo, float), np.asarray(nl, float)
    if kind == "log":
        tr = lambda v: np.log10(v + 1)  # noqa: E731
        allv = tr(np.concatenate([lo, nl]))
        edges = np.linspace(0, max(allv.max(), 0.5), 19)
    else:
        tr = lambda v: v  # noqa: E731
        edges = np.linspace(0, 1, 26)
    for v, c, ls, h, labl in ((nl, S.MAG_LIGHT, "-", "", "no loss"), (lo, S.CAT[0], "-", "//", "loss")):
        w = np.ones(len(v)) / len(v) * 100
        ax.hist(tr(v), bins=edges, weights=w, histtype="stepfilled" if labl == "no loss" else "step",
                color=c, edgecolor=S.MAG if labl == "no loss" else S.INK, linewidth=2.2 if labl == "loss" else 1.0,
                hatch=h, label=labl, alpha=1.0)
    if kind == "log":
        ticks = [t for t in (0, 1, 3, 10, 30, 100, 300, 1000) if np.log10(t + 1) <= edges[-1] * 1.02]
        ax.set_xticks([np.log10(t + 1) for t in ticks], [str(t) for t in ticks])
    ax.set_xlabel(unit + (" (log scale)" if kind == "log" else ""), fontsize=S.T_SMALL)
    ax.set_ylabel("% of class", fontsize=S.T_SMALL)
    S.mono_ticks(ax)
    ax.set_ylim(0, ax.get_ylim()[1] * 1.45)
    ml, mn = np.median(lo), np.median(nl)
    return ml, mn


def fig07(reg):
    sep = D["separation"]
    fig = S.canvas(top=0.80, bottom=0.12, left=0.06, right=0.98)
    gs = fig.add_gridspec(2, 3, hspace=0.62, wspace=0.28, top=0.78, bottom=0.12, left=0.06, right=0.98)
    meds = {}
    for i, (f, title, kind, unit) in enumerate(SEP):
        ax = fig.add_subplot(gs[i // 3, i % 3])
        v = sep["features"][f]
        ml, mn = _hist_pair(ax, v["loss"], v["no_loss"], kind, unit)
        meds[f] = (ml, mn)
        ax.set_title(title, fontsize=S.T_SMALL + 1, loc="left")
        fm = (lambda x: f"{x:.2f}") if f == "t_top_buyer_share" else (lambda x: f"{x:g}")
        S.num(ax, 0.98, 0.95, f"median loss {fm(ml)}\nmedian no loss {fm(mn)}", size=S.T_SMALL - 1,
              transform=ax.transAxes, ha="right", va="top")
    ax = fig.add_subplot(gs[1, 2])
    ax.axis("off")
    ax.legend(handles=[Patch(facecolor="none", edgecolor=S.INK, hatch="//", linewidth=2.2,
                             label=f"loss (n = {fmt(sep['losses'])})"),
                       Patch(facecolor=S.MAG_LIGHT, edgecolor=S.MAG,
                             label=f"no loss (n = {fmt(sep['n'] - sep['losses'])})")],
              loc="upper left", fontsize=S.T_SMALL + 1, title="each panel: share of its class", title_fontsize=S.T_SMALL)
    ax.text(0.0, 0.42, "Template launches excluded: they are\neasy to spot and would dominate every\n"
            "panel. These are the hard cases.", fontsize=S.T_SMALL, color=S.MUTED, va="top", transform=ax.transAxes)
    S.frame(fig, "Losing launches look different by minute 5, but every feature overlaps",
            f"Labelled live launches before the test window, template excluded: n = {fmt(sep['n'])} "
            f"({fmt(sep['losses'])} losses), {rng_txt(sep['from'], sep['to'])}",
            "visualizations/queries_t2_4.py (rows of backend/scripts/phase12b_live_model.py, launches before "
            "20 Nov 06:50 PKT) -> data/tier2_4.json")
    S.save(fig, "07_feature_separation")
    reg(7, 2, "07_feature_separation", "Losing launches look different by minute 5, but every feature overlaps",
        "What the model checks: buyer count, first-buy delay, buyer concentration, same-block buying and buyers' "
        "history all shift for losses, and none separates them alone.",
        "Distribution of five model inputs for losses (hatched outline) and non-losses (filled), each as a share "
        "of its class, with medians: " + "; ".join(f"{lab(f)} {meds[f][0]:g} vs {meds[f][1]:g}" for f in meds) + ".",
        f"{fmt(sep['n'])} launches ({fmt(sep['losses'])} losses), {rng_txt(sep['from'], sep['to'])}, template excluded",
        "visualizations/queries_t2_4.py -> data/tier2_4.json")


def fig08(reg):
    sb = D["same_block"]
    sw = sb["swaps"]
    buys = [s for s in sw if s["side"] == "buy"]
    sells = [s for s in sw if s["side"] == "sell"]
    early = {s["wallet"] for s in buys if s["t_s"] <= 2.0}
    fig = S.canvas(top=0.80, bottom=0.14, left=0.08, right=0.97)
    ax = fig.add_subplot(111)
    blocks = {}
    for s in sw:
        b = blocks.setdefault(s["block"], {"t": s["t_s"], "buy": set(), "sell": 0})
        if s["side"] == "buy":
            b["buy"].add(s["wallet"])
        else:
            b["sell"] += 1
    xs = lambda t: np.log10(t + 1)  # noqa: E731
    for b in blocks.values():
        nb = len(b["buy"])
        hit = b["t"] <= 2.0
        if nb:
            ax.bar(xs(b["t"]), nb, width=0.018, color=S.BAD if hit else S.MAG_LIGHT,
                   edgecolor=S.INK if hit else S.MAG, hatch="//" if hit else "", linewidth=1.0)
        if b["sell"]:
            ax.bar(xs(b["t"]), -b["sell"], width=0.018, color="#d9d9d9", edgecolor=S.MUTED, linewidth=0.8)
    ax.axhline(0, color=S.INK, linewidth=1)
    ax.axvline(xs(2.0), color=S.BAD, linewidth=2, linestyle=(0, (5, 3)))
    top = max(len(b["buy"]) for b in blocks.values())
    ax.text(xs(2.0) + 0.03, top * 0.95, f"{len(early)} wallets bought within 2 s\nof the pool's creation",
            color=S.BAD, fontsize=S.T_BODY, fontweight="bold", va="top")
    ticks = [0, 1, 2, 5, 10, 30, 60, 120, 300]
    ax.set_xticks([xs(t) for t in ticks], [str(t) for t in ticks])
    ax.set_xlim(-0.05, xs(310))
    ax.set_xlabel("seconds after the pool was created (log scale)")
    ax.set_ylabel("distinct buyers in the block (up)\nsells in the block (down)")
    S.mono_ticks(ax)
    ax.legend(handles=[Patch(facecolor=S.BAD, edgecolor=S.INK, hatch="//", label="buys within 2 s (same-block buyers)"),
                       Patch(facecolor=S.MAG_LIGHT, edgecolor=S.MAG, label="later buys"),
                       Patch(facecolor="#d9d9d9", edgecolor=S.MUTED, label="sells")], loc="upper right")
    lt = d_(sb["launch"]).astimezone(PKT)
    outcome = (f"lost buyers money: price at 6 h was {100 * sb['price_6h_vs_cutoff']:.0f}% of the minute-5 price"
               if sb["buyer_loss"] else "no buyer loss at 6 h")
    S.frame(fig, f"{len(early)} wallets bought within two seconds of the pool opening",
            f"One real launch, {sb['name']}, {lt:%d %b %Y %H:%M} PKT: {len(buys)} buys, {len(sells)} sells in 5 minutes; "
            f"price at 6 h {100 * sb['price_6h_vs_cutoff']:.0f}% of minute 5",
            f"transfers in swap transactions, classified as token_features.py does (queries_t2_4.py SAME_BLOCK_SQL); "
            f"token {sb['token'][:12]}…")
    S.save(fig, "08_same_block_buying")
    reg(8, 2, "08_same_block_buying", f"{len(early)} wallets bought within two seconds of the pool opening",
        "A bot operation is visible in one picture: dozens of wallets buy in the creation block before anyone "
        "else can.",
        f"Buys and sells per block in the first 5 minutes of {sb['name']} (token {sb['token']}, pool {sb['pool']}, "
        f"{sb['dex']}). Hatched red: wallets that bought within 2 s of pool creation, the definition of the model's "
        f"same-block-buyers feature (stored value {sb['t_same_block_buyers']:g}). {outcome[0].upper() + outcome[1:]}.",
        f"1 launch: {len(buys)} buys, {len(sells)} sells, {fmt(sb['t_unique_buyers'])} distinct buyers; {lt:%d %b %Y}",
        "transfer + swap tables (queries_t2_4.py SAME_BLOCK_SQL)")


def fig09(reg):
    v = D["separation"]["features"]["t_top_buyer_share"]
    sep = D["separation"]
    lo, nl = np.asarray(v["loss"]), np.asarray(v["no_loss"])
    fig = S.canvas(top=0.80, bottom=0.14, left=0.08, right=0.97)
    ax = fig.add_subplot(111)
    edges = np.linspace(0, 1, 41)
    ax.hist(nl, bins=edges, weights=np.ones(len(nl)) / len(nl) * 100, histtype="stepfilled", color=S.MAG_LIGHT,
            edgecolor=S.MAG, linewidth=1.0, label=f"survived (n = {fmt(len(nl))})")
    ax.hist(lo, bins=edges, weights=np.ones(len(lo)) / len(lo) * 100, histtype="step", color=S.INK, linewidth=2.6,
            hatch="//", label=f"lost money (n = {fmt(len(lo))})")
    ax.set_ylim(0, ax.get_ylim()[1] * 1.35)
    for arr, c, nm, dy in ((nl, S.MAG, "survived", 0.78), (lo, S.INK, "lost money", 0.68)):
        m = float(np.median(arr))
        ax.axvline(m, color=c, linewidth=2, linestyle=(0, (5, 3)))
        S.num(ax, m - 0.01, ax.get_ylim()[1] * dy, f"median {nm}: {m:.2f}", size=S.T_SMALL + 1, color=c, ha="right",
              bbox=dict(facecolor="white", edgecolor="none", pad=1))
    ov = np.minimum(np.histogram(lo, edges)[0] / len(lo), np.histogram(nl, edges)[0] / len(nl)).sum()
    ax.set_xlim(0, 1)
    ax.set_xlabel("largest single buyer's share of all buying in the first 5 minutes")
    ax.set_ylabel("% of launches in the group")
    S.mono_ticks(ax)
    ax.legend(loc="upper left")
    ttl = (f"Losing launches are not more concentrated: the two groups overlap by {100 * ov:.0f}%"
           if np.median(lo) <= np.median(nl) else
           f"Concentrated buying leans towards loss, but the two groups overlap by {100 * ov:.0f}%")
    S.frame(fig, ttl,
            f"Labelled live launches before the test window, template excluded: n = {fmt(sep['n'])} "
            f"({fmt(sep['losses'])} losses), {rng_txt(sep['from'], sep['to'])}",
            "visualizations/queries_t2_4.py -> data/tier2_4.json (feature t_top_buyer_share); overlap = shared "
            "area of the two normalised histograms")
    S.save(fig, "09_concentration")
    reg(9, 2, "09_concentration", ttl,
        f"Largest-wallet share alone cannot separate losses from survivors: the distributions share {100 * ov:.0f}% "
        "of their area.",
        f"Distribution of the largest buyer's share of buying for launches that lost money and those that survived, "
        f"each normalised to its group, with medians ({np.median(lo):.2f} against {np.median(nl):.2f}).",
        f"{fmt(sep['n'])} launches ({fmt(sep['losses'])} losses), template excluded",
        "visualizations/queries_t2_4.py -> data/tier2_4.json")


def fig10_skip(reg):
    fc = D["wallet_funding_source_counts"]
    reg(10, 2, "10_funding_source", "Funding source breakdown", "(not built)", "", "", "wallet.funding_source",
        status="skipped",
        reason=("the store has no CEX or bridge labels: wallet.funding_source holds only "
                + ", ".join(f"{k} {fmt(v)}" for k, v in sorted(fc.items(), key=lambda kv: -kv[1]))
                + ". Funding was never traced to ETH sources (the clusters are token-acquisition provenance), so "
                  "the fresh/CEX/bridge/cluster/unknown split and its loss rates cannot be computed"))


# ---------------------------------------------------------------------------
# Tier 3
# ---------------------------------------------------------------------------
def fig11(reg):
    C = D["cluster"]
    wallets = C["wallets"]
    t0 = d_(C["seeded_at"])
    tok1, tok2 = list(C["buys"])
    b1 = C["buys"][tok1]
    bought = {a for a, _, _ in b1}
    tx1 = {h for _, h, _ in b1}
    times1 = [d_(t) for _, _, t in b1]
    b2 = C["buys"][tok2]
    tx2 = {h for _, h, _ in b2}
    times2 = [d_(t) for _, _, t in b2]
    fig = S.canvas(top=0.80, bottom=0.10, left=0.02, right=0.98)
    ax = fig.add_axes([0.03, 0.08, 0.50, 0.74])
    ax.set_aspect("equal")
    ax.axis("off")
    n = len(wallets)
    for k, w in enumerate(wallets):
        a = 2 * np.pi * k / n
        x, y = np.cos(a), np.sin(a)
        ax.plot([0, x * 0.93], [0, y * 0.93], color="#c7c7c7", linewidth=0.8, zorder=1)
        hit = w in bought
        ax.add_patch(Circle((x, y), 0.035, facecolor=S.BAD if hit else "white", edgecolor=S.INK,
                            linewidth=1.0, hatch="////" if hit else "", zorder=3))
    ax.add_patch(Rectangle((-0.11, -0.11), 0.22, 0.22, facecolor=S.MAG, edgecolor=S.INK, zorder=4))
    ax.text(0, 0, "F", color="white", ha="center", va="center", fontsize=S.T_BODY + 2, fontweight="bold", zorder=5)
    ax.set_xlim(-1.25, 1.25)
    ax.set_ylim(-1.2, 1.2)
    # right: the story, numbers in mono
    tx = fig.add_axes([0.55, 0.10, 0.43, 0.70])
    tx.axis("off")
    spread1 = (max(times1) - min(times1)).total_seconds()
    m1 = (min(times1) - t0).total_seconds() / 60
    m2 = (min(times2) - t0).total_seconds() / 60
    lines = [
        ("funder (F), a contract", C["funder"]),
        (f"seeded {n} wallets in one transaction", f"{t0.astimezone(PKT):%d %b %Y %H:%M} PKT"),
        (f"{len(bought)} of {n} bought token {tok1[:10]}…", f"{len(tx1)} swap transaction{'s' * (len(tx1) > 1)}, "
                                                             f"+{m1:.0f} min, within {spread1:.0f} s"),
        (f"{len({a for a, _, _ in b2})} of {n} bought token {tok2[:10]}…", f"{len(tx2)} swap transaction{'s' * (len(tx2) > 1)}, "
                                                                          f"+{m2:.0f} min"),
    ]
    y = 0.98
    for head, val in lines:
        tx.text(0, y, head, fontsize=S.T_BODY, color=S.INK, va="top", transform=tx.transAxes)
        S.num(tx, 0, y - 0.07, val, size=S.T_SMALL, color=S.MUTED, va="top", transform=tx.transAxes)
        y -= 0.20
    tx.text(0, y + 0.02, f"{n} wallets on a holder list look like {n} buyers.\nThey were seeded together and bought together.",
            fontsize=S.T_BODY, fontweight="bold", color=S.INK, va="top", transform=tx.transAxes)
    tx.text(0, y - 0.13, f"Key: square = funder; red dot = bought {tok1[:10]}…;\ngrey line = the funder seeded that wallet.",
            fontsize=S.T_SMALL, color=S.MUTED, va="top", transform=tx.transAxes)
    ttl11 = (f"One funder, {n} wallets, all {len(bought)} buying within {spread1:.0f} seconds"
             if len(bought) == n else f"One funder, {n} wallets, {len(bought)} of them buying within {spread1:.0f} seconds")
    S.frame(fig, ttl11,
            f"A real cluster from the store: n = {n} wallets, seeded {t0.astimezone(PKT):%d %b %Y} (research period)",
            "graph_edge, transfer, swap via visualizations/queries_t2_4.py (CLUSTER_SQL); reports/cluster_cases.md; "
            "addresses in the caption")
    S.save(fig, "11_cluster_graph")
    reg(11, 3, "11_cluster_graph", ttl11,
        "Bundling is visible as a graph: a single funder's wallets act together, so a holder count overstates "
        "independent buyers.",
        f"Funder {C['funder']} (a contract) seeded {n} wallets in one transaction at {t0.astimezone(PKT):%d %b %Y %H:%M} "
        f"PKT. {len(bought)} of them received token {tok1} in {len(tx1)} swap transaction(s) {m1:.0f} minutes later "
        f"(spread {spread1:.0f} s), and {len({a for a, _, _ in b2})} received token {tok2} in {len(tx2)} transaction(s) "
        f"{m2:.0f} minutes after seeding. Nodes are wallets; links are funding edges; red hatched = bought {tok1[:10]}….",
        f"{n} wallets, 1 funder", "graph_edge, transfer, swap (queries_t2_4.py CLUSTER_SQL); reports/cluster_cases.md")


def fig12(reg):
    sizes = np.asarray(D["cluster_sizes"])
    fig = S.canvas(top=0.80, bottom=0.14, left=0.08, right=0.97)
    ax = fig.add_subplot(111)
    edges = np.unique(np.round(np.geomspace(2, sizes.max() + 1, 16)).astype(int))
    cnt, _ = np.histogram(sizes, bins=edges)
    ax.bar(edges[:-1], cnt, width=np.diff(edges), align="edge", color=S.MAG, edgecolor="white", linewidth=1.5)
    ax.set_xscale("log")
    for x0, x1, c in zip(edges[:-1], edges[1:], cnt):
        if c:
            S.num(ax, math.sqrt(x0 * x1), c + 0.6, str(c), size=S.T_SMALL + 1, ha="center", va="bottom")
    ax.set_xlabel("wallets in the cluster (log scale)")
    ax.set_ylabel("clusters (count)")
    from matplotlib.ticker import FuncFormatter
    ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:g}"))
    S.mono_ticks(ax)
    med = int(np.median(sizes))
    big = int((sizes >= 100).sum())
    S.num(ax, 0.98, 0.95, f"{len(sizes)} clusters, {fmt(int(sizes.sum()))} wallets\nmedian {med}, largest {fmt(int(sizes.max()))}\n"
          f"{big} clusters of 100+ wallets", transform=ax.transAxes, ha="right", va="top", size=S.T_BODY)
    S.frame(fig, f"Most clusters are small; {big} hold a hundred wallets or more",
            f"Wallets per funding cluster in the store: n = {len(sizes)} clusters, {fmt(int(sizes.sum()))} wallets",
            "wallet.cluster_id via visualizations/queries_t2_4.py (CLUSTER_SIZE_SQL)")
    S.save(fig, "12_cluster_sizes")
    reg(12, 3, "12_cluster_sizes", f"Most clusters are small; {big} hold a hundred wallets or more",
        f"Cluster sizes are skewed: median {med} wallets, largest {fmt(int(sizes.max()))}.",
        "Histogram of wallets per funding cluster on log-spaced bins.",
        f"{len(sizes)} clusters, {fmt(int(sizes.sum()))} wallets", "wallet table (queries_t2_4.py CLUSTER_SIZE_SQL)")


def fig13(reg):
    v = _j(REP / "cluster_validation.json")["measurements"]
    fig = S.canvas(top=0.80, bottom=0.16, left=0.08, right=0.97)
    gs = fig.add_gridspec(1, 2, wspace=0.18, top=0.76, bottom=0.25, left=0.08, right=0.97)
    out = {}
    for j, (key, title) in enumerate((("buys_only", "buys only"), ("buy_or_sell", "buys or sells"))):
        ax = fig.add_subplot(gs[0, j])
        r, c = v[key]["real"], v[key]["shuffled_control"]
        bars = [("same\ncluster", r["cluster_co_moves"], r["cluster_pairs"], S.CAT[0], "//"),
                ("random\npairs", r["random_co_moves"], r["random_pairs"], S.MAG_LIGHT, ""),
                ("shuffled\ncontrol", c["cluster_co_moves"], c["cluster_pairs"], "white", "..")]
        for i, (nm, k, n, col, h) in enumerate(bars):
            p = k / n
            lo, hi = wilson(k, n)
            ax.bar(i, 100 * p, width=0.62, color=col, edgecolor=S.INK, hatch=h, linewidth=1.2)
            ax.errorbar(i, 100 * p, yerr=[[100 * (p - lo)], [100 * (hi - p)]], color=S.INK, capsize=8, lw=1.8)
            S.num(ax, i, 100 * hi + 0.6, f"{100 * p:.1f}%\n{fmt(k)} / {fmt(n)}", size=S.T_SMALL, ha="center", va="bottom")
        ax.set_ylim(0, 25)
        ax.grid(axis="x", visible=False)
        ax.set_title(f"{title}: lift {r['lift']:.1f}×, p = {r['p_value']:.2g}", fontsize=S.T_BODY, loc="left")
        if j == 0:
            ax.set_ylabel("pairs that traded the same token\nin the same window (%)")
        S.mono_ticks(ax)
        ax.set_xticks(range(3), [b[0].replace(chr(10), " ") for b in bars], fontsize=S.T_SMALL + 1, fontfamily=S.SANS)
        out[key] = r
    fig.text(0.08, 0.075, "Whiskers: Wilson 95% intervals. The shuffle keeps each wallet's number of links but scrambles "
             "who links to whom;\nthe effect collapses, so it lives in the clusters, not the graph's shape. "
             f"The counts are small: {out['buys_only']['cluster_co_moves']} of {out['buys_only']['cluster_pairs']} "
             "cluster pairs for buys only.", fontsize=S.T_SMALL, color=S.INK, va="bottom")
    S.frame(fig, f"Wallets in one cluster trade together {out['buys_only']['lift']:.1f}× as often as random pairs",
            f"Co-movement in the research store: {out['buys_only']['cluster_pairs']} cluster pairs (buys only), "
            f"{out['buy_or_sell']['cluster_pairs']} (buys or sells), against {fmt(out['buys_only']['random_pairs'])} random pairs",
            "backend/reports/cluster_validation.json (measurements); intervals computed from its counts")
    S.save(fig, "13_comovement")
    reg(13, 3, "13_comovement", f"Wallets in one cluster trade together {out['buys_only']['lift']:.1f}× as often as random pairs",
        "The clustering finds something real: cluster pairs co-move far more than random pairs, and a "
        "degree-preserving shuffle removes the effect.",
        "Share of wallet pairs that traded the same token in the same window: same cluster, random pairs, and the "
        "shuffled control, for buys only and for buys or sells, with Wilson 95% intervals.",
        f"{out['buys_only']['cluster_pairs']} / {out['buy_or_sell']['cluster_pairs']} cluster pairs; "
        f"{fmt(out['buys_only']['random_pairs'])} random pairs", "backend/reports/cluster_validation.json")


# ---------------------------------------------------------------------------
# Tier 4
# ---------------------------------------------------------------------------
W = D["window"]
WIN = f"test window {rng_txt(W['from'], W['to'])}, template excluded"


def fig14(reg):
    L = D["lift"]
    rows = [("random", "Random ranking", L["random"]), ("launch_type", "Launch type alone", L["launch_type"]),
            ("v1", "v1 (frozen, served)", L["v1"]), ("live1", "live-1 (retrained, not served)", L["live1"])]
    fig = S.canvas(top=0.80, bottom=0.14, left=0.24, right=0.95)
    ax = fig.add_subplot(111)
    y = np.arange(len(rows))[::-1]
    for yi, (k, nm, r) in zip(y, rows):
        col = S.MAG if k == "live1" else (S.MAG_LIGHT if k == "v1" else "#e0e0e0")
        ax.barh(yi, r["lift"], height=0.6, color=col, edgecolor=S.MAG if k in ("v1", "live1") else S.MUTED,
                hatch="//" if k == "v1" else "", linewidth=1.2)
        if r["ci_lift"]:
            ax.errorbar(r["lift"], yi, xerr=[[r["lift"] - r["ci_lift"][0]], [r["ci_lift"][1] - r["lift"]]],
                        color=S.INK, capsize=7, lw=1.8)
        txt = f"{r['lift']:.1f}×" + (f"  [{r['ci_lift'][0]:.1f}, {r['ci_lift'][1]:.1f}]" if r["ci_lift"] else "")
        xpos = (r["ci_lift"][1] if r["ci_lift"] else r["lift"]) + 0.5
        S.num(ax, xpos, yi + 0.13, txt, size=S.T_BODY, va="center", fontweight="bold")
        S.num(ax, xpos, yi - 0.17, f"PR-AUC {r['pr_auc']:.3f}", size=S.T_SMALL, va="center", color=S.MUTED)
    ax.axvline(1, color=S.INK, linewidth=1.2, linestyle=(0, (4, 3)))
    ax.set_yticks(y, [r[1] for r in rows], fontsize=S.T_BODY)
    ax.set_xlim(0, 36)
    ax.set_xlabel("lift = PR-AUC / base rate (1 = random)")
    ax.grid(axis="y", visible=False)
    S.mono_ticks(ax)
    for t_ in ax.get_yticklabels():
        t_.set_fontfamily(S.SANS)
    S.frame(fig, "Retrained on the live record, the same features rank 22× better than random",
            f"Lift on the same launches: n = {fmt(W['n'])} ({W['losses']} losses, base rate {100 * W['base_rate']:.2f}%), {WIN}",
            "live_model_c2.json, same_window.json (intervals); launch type and live-1 via queries_t2_4.py, "
            "checked against live_model_c2.json")
    S.save(fig, "14_lift_comparison")
    reg(14, 4, "14_lift_comparison", "Retrained on the live record, the same features rank 22× better than random",
        f"On the registered window, live-1 scores {L['live1']['lift']:.1f}× random against v1's {L['v1']['lift']:.1f}×; "
        f"launch type alone is {L['launch_type']['lift']:.2f}×, no better than random once the template is excluded.",
        f"Lift (PR-AUC over the base rate {100 * W['base_rate']:.2f}%) with 95% bootstrap intervals. Launch type alone "
        "scores self-deployed launches 1 and launchpad launches 0. buyer-loss-live-1 is not served; buyer-loss-v1 is.",
        f"{fmt(W['n'])} launches, {W['losses']} losses, base rate {100 * W['base_rate']:.2f}%; {rng_txt(W['from'], W['to'])}",
        "backend/reports/live_model_c2.json, same_window.json; queries_t2_4.py")


def fig15(reg):
    P = D["pr"]
    fig = S.canvas(top=0.80, bottom=0.13, left=0.08, right=0.97)
    ax = fig.add_subplot(111)
    styles = [("live1", "buyer-loss-live-1", S.CAT[1], "-", 3.0), ("v1", "buyer-loss-v1", S.CAT[0], (0, (6, 3)), 2.6),
              ("launch_type", "launch type alone", S.CAT[2], (0, (1, 2)), 2.6)]
    for k, nm, c, ls, lw in styles:
        ax.plot(P[k]["recall"], P[k]["precision"], color=c, linestyle=ls, linewidth=lw,
                label=f"{nm} (PR-AUC {D['lift'][k]['pr_auc']:.3f})")
    ax.axhline(W["base_rate"], color=S.MUTED, linewidth=1.6, linestyle=(0, (3, 3)))
    S.num(ax, 0.30, W["base_rate"] + 0.015, f"random = base rate {100 * W['base_rate']:.2f}%", size=S.T_SMALL,
          ha="left", va="bottom", color=S.MUTED, bbox=dict(facecolor="white", edgecolor="none", pad=1))
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1.02)
    ax.set_xlabel("recall (share of losses caught)")
    ax.set_ylabel("precision (share of flags that were losses)")
    S.mono_ticks(ax)
    ax.legend(loc="upper right")
    S.frame(fig, "Retraining lifts precision at every level of recall",
            f"Precision-recall on the same launches: n = {fmt(W['n'])} ({W['losses']} losses), {WIN}",
            "visualizations/queries_t2_4.py -> data/tier2_4.json (v1 stored scores; live-1 recomputed and checked "
            "against backend/reports/live_model_c2.json)")
    S.save(fig, "15_pr_curves")
    reg(15, 4, "15_pr_curves", "Retraining lifts precision at every level of recall",
        "live-1's precision-recall curve lies above v1's across recall; launch type alone sits at the base rate.",
        "Precision against recall for the three rankers on one window; the dashed line is the base rate.",
        f"{fmt(W['n'])} launches, {W['losses']} losses; {rng_txt(W['from'], W['to'])}", "queries_t2_4.py -> data/tier2_4.json")


def fig16(reg):
    c4 = _j(REP / "live_model_c4.json")
    t = c4["test"]["without_template"]
    fig = S.canvas(top=0.80, bottom=0.13, left=0.08, right=0.62)
    ax = fig.add_subplot(111)
    ax.plot([0, 1], [0, 1], color=S.MUTED, linewidth=1.4, linestyle=(0, (4, 3)))
    for k, nm, c, mk, ls in (("raw", "before (as fitted)", S.CAT[0], "o", "-"),
                             ("calibrated", "after (isotonic)", S.CAT[2], "s", (0, (6, 3)))):
        b = [x for x in t[k]["bins"] if x["n"] > 0]
        xs = [x["mean_predicted"] for x in b]
        ys = [x["observed"] for x in b]
        ax.plot(xs, ys, color=c, linestyle=ls, linewidth=2.2, zorder=2)
        ax.scatter(xs, ys, s=[30 + 6 * math.sqrt(x["n"]) * 4 for x in b], marker=mk, color=c, edgecolor="white",
                   linewidth=1, zorder=3,
                   label=f"{nm}: Brier {t[k]['brier']:.4f}, ECE {t[k]['ece']:.3f}")
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1.05)
    ax.set_aspect("equal")
    ax.set_xlabel("mean predicted probability in the bin")
    ax.set_ylabel("observed buyer-loss rate in the bin")
    S.mono_ticks(ax)
    hnd, lbl = ax.get_legend_handles_labels()
    tx = fig.add_axes([0.64, 0.14, 0.34, 0.64])
    tx.axis("off")
    b = t["raw"]["bins"]
    tx.text(0, 1, "bin        n   predicted  observed", fontfamily=S.MONO, fontsize=S.T_SMALL, va="top",
            fontweight="bold", transform=tx.transAxes)
    for i, x in enumerate(b):
        tx.text(0, 0.93 - i * 0.068, f"{x['bin']:<8} {x['n']:>5}   {x['mean_predicted']:>8.3f}  {x['observed']:>8.3f}",
                fontfamily=S.MONO, fontsize=S.T_SMALL, va="top", transform=tx.transAxes)
    tx.text(0, 0.93 - len(b) * 0.068 - 0.02, f"(before calibration; constant Brier {t['raw']['brier_constant']:.4f})\n"
            "Point size grows with n: most launches sit in the\nlowest bin, and bins with n = 1 are noise.",
            fontsize=S.T_SMALL, color=S.MUTED, va="top", transform=tx.transAxes)
    tx.legend(hnd, lbl, loc="lower left", bbox_to_anchor=(0, -0.08), fontsize=S.T_SMALL, markerscale=0.5)
    S.frame(fig, "Calibration did not improve the template-free probabilities",
            f"buyer-loss-live-1 before and after calibration: n = {fmt(t['raw']['n'])} "
            f"({t['raw']['losses']} losses), {WIN}",
            "backend/reports/live_model_c4.json (test.without_template; calibrator chosen on the last 72 h of "
            "training data, Phase 12b C4)")
    S.save(fig, "16_calibration")
    reg(16, 4, "16_calibration", "Calibration did not improve the template-free probabilities",
        f"On the template-free test, Brier went from {t['raw']['brier']:.4f} before calibration to "
        f"{t['calibrated']['brier']:.4f} after (constant {t['raw']['brier_constant']:.4f}); both beat the constant.",
        "Ten equal-width bins of predicted probability against the observed loss rate, before (as fitted) and "
        "after the isotonic calibrator; the diagonal is perfect calibration. Point size grows with bin n.",
        f"{fmt(t['raw']['n'])} launches, {t['raw']['losses']} losses; {rng_txt(W['from'], W['to'])}",
        "backend/reports/live_model_c4.json")


def fig17(reg):
    sc = D["scores"]
    fig = S.canvas(top=0.80, bottom=0.14, left=0.08, right=0.97)
    gs = fig.add_gridspec(1, 2, wspace=0.16, top=0.74, bottom=0.17, left=0.08, right=0.97)
    edges = np.linspace(-4, 0, 33)
    for j, (k, nm) in enumerate((("v1", "buyer-loss-v1 (frozen)"), ("live1", "buyer-loss-live-1 (retrained)"))):
        ax = fig.add_subplot(gs[0, j])
        lo = np.log10(np.clip(sc[k]["loss"], 1e-4, 1))
        nl = np.log10(np.clip(sc[k]["no_loss"], 1e-4, 1))
        ax.hist(nl, bins=edges, weights=np.ones(len(nl)) / len(nl) * 100, histtype="stepfilled", color=S.MAG_LIGHT,
                edgecolor=S.MAG, label=f"no loss (n = {fmt(len(nl))})")
        ax.hist(lo, bins=edges, weights=np.ones(len(lo)) / len(lo) * 100, histtype="step", color=S.INK, linewidth=2.6,
                hatch="//", label=f"loss (n = {fmt(len(lo))})")
        ax.set_xticks([-4, -3, -2, -1, 0], ["0.0001", "0.001", "0.01", "0.1", "1"])
        ax.set_xlabel("predicted probability of loss (log scale)")
        if j == 0:
            ax.set_ylabel("% of launches in the group")
        ax.set_title(nm, fontsize=S.T_BODY, loc="left")
        S.num(ax, 0.02, 0.95, f"median loss {np.median(sc[k]['loss']):.3f}\nmedian no loss {np.median(sc[k]['no_loss']):.4f}",
              transform=ax.transAxes, va="top", size=S.T_SMALL)
        S.mono_ticks(ax)
        ax.legend(loc="upper left", bbox_to_anchor=(0, 0.84), fontsize=S.T_SMALL)
    S.frame(fig, "The retrained model pushes losses and survivors further apart",
            f"Predicted probability, losses against the rest: n = {fmt(W['n'])} "
            f"({W['losses']} losses), {WIN}",
            "queries_t2_4.py -> data/tier2_4.json (v1 stored; live-1 recomputed, checked against live_model_c2.json); "
            "scores < 0.0001 drawn at 0.0001")
    S.save(fig, "17_score_separation")
    reg(17, 4, "17_score_separation", "The retrained model pushes losses and survivors further apart",
        "live-1 gives losses much higher scores than survivors; v1's two distributions overlap more.",
        "Distribution of predicted probability (log scale) for losses and non-losses, each normalised to its group, "
        "for frozen v1 and retrained live-1 on the same launches.",
        f"{fmt(W['n'])} launches, {W['losses']} losses; {rng_txt(W['from'], W['to'])}", "queries_t2_4.py -> data/tier2_4.json")


def fig18(reg):
    tl = D["timeline"]
    sp = D["train_split"]
    hole = _j(REP / "decay_cadence.json")["hole"]
    fig = S.canvas(top=0.80, bottom=0.14, left=0.07, right=0.97)
    ax = fig.add_subplot(111)
    hs = [d_(r["h"]) for r in tl]
    n = np.array([r["n"] for r in tl])
    miss = np.array([r["missed"] for r in tl])
    seen = n - miss
    w = 1 / 24
    import matplotlib.dates as mdates
    x = mdates.date2num(hs)
    ax.bar(x, seen, width=w, color=S.MAG, linewidth=0, label="logged and seen by the scorer")
    ax.bar(x, miss, bottom=seen, width=w, color="#d9d9d9", linewidth=0, label="logged, missed in an outage")
    top = n.max() * 1.25
    tr0, b, te = d_(sp["train_from"]), d_(sp["boundary"]), d_(sp["test_end"])
    h0, h1 = d_(hole["from"]), d_(hole["to"])
    ax.axvspan(mdates.date2num(tr0), mdates.date2num(b), ymin=0.9, ymax=0.97, color=S.CAT[0])
    ax.axvspan(mdates.date2num(b), mdates.date2num(te), ymin=0.9, ymax=0.97, color=S.BAD, hatch="//")
    ax.axvspan(mdates.date2num(h0), mdates.date2num(h1), ymax=0.88, facecolor="none", hatch="xx", edgecolor=S.MUTED,
               linewidth=0)
    ax.axvline(mdates.date2num(b), color=S.INK, linewidth=2)
    ax.axvline(mdates.date2num(te), color=S.INK, linewidth=2)
    ax.text(mdates.date2num(tr0) + 0.5, top * 0.935, f"TRAIN: {fmt(sp['train'])} labelled launches",
            ha="left", va="center", fontsize=S.T_BODY, color="white", fontweight="bold")
    ax.text(mdates.date2num(te) + 0.4, top * 0.935, f"TEST: {fmt(sp['test_full'])}\n({fmt(sp['test_primary'])} template-free)",
            ha="left", va="center", fontsize=S.T_SMALL + 1, color=S.BAD, fontweight="bold")
    ax.text(mdates.date2num(h0 + (h1 - h0) / 2), top * 0.62, "block-time bug:\nno valid labels\n6–16 Nov",
            ha="center", fontsize=S.T_SMALL, color=S.INK, bbox=dict(facecolor="white", edgecolor=S.MUTED, pad=4))
    ax.set_ylim(0, top)
    ax.xaxis.set_major_locator(mdates.WeekdayLocator(byweekday=0))
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%d %b"))
    ax.set_xlim(mdates.date2num(hs[0]) - 0.5, mdates.date2num(hs[-1]) + 0.5)
    ax.set_xlabel("launch time (week starting, PKT)")
    ax.set_ylabel("launches per hour")
    S.mono_ticks(ax)
    ax.legend(handles=[Patch(color=S.MAG, label="logged and seen by the scorer"),
                       Patch(color="#d9d9d9", label="logged, missed in an outage"),
                       Patch(facecolor="white", edgecolor=S.MUTED, hatch="xx", label="excluded by rule (block-time bug)")],
              loc="upper left", bbox_to_anchor=(0.0, 0.86), fontsize=S.T_SMALL)
    S.frame(fig, "Trained on everything before 20 November, tested on the four days after",
            f"Every logged launch per hour, n = {fmt(int(n.sum()))}, 19 Oct to 6 Dec 2026 (PKT); train "
            f"{fmt(sp['train'])}, test {fmt(sp['test_full'])}",
            "queries_t2_4.py (TIMELINE_SQL); split: phase12b_live_model.py; excluded window: decay_cadence.json (hole)")
    S.save(fig, "18_temporal_split")
    reg(18, 4, "18_temporal_split", "Trained on everything before 20 November, tested on the four days after",
        "The train/test split is temporal: no test launch precedes any training launch, and the outage gaps and "
        "the excluded block-time window are visible.",
        f"Logged launches per hour (seen by the scorer, and missed in outages stacked on top), with the training "
        f"window (to {b.astimezone(PKT):%d %b %H:%M} PKT) and the registered test window (to {te.astimezone(PKT):%d %b %H:%M} "
        "PKT) marked, and the 6 to 16 Nov block-time window that has no valid labels hatched.",
        f"{fmt(int(n.sum()))} logged launches; train {fmt(sp['train'])}, test {fmt(sp['test_full'])}",
        "queries_t2_4.py TIMELINE_SQL; decay_cadence.json")


def fig19(reg):
    dc = _j(REP / "decay_cadence.json")
    fig = S.canvas(top=0.78, bottom=0.14, left=0.07, right=0.98)
    gs = fig.add_gridspec(1, 3, wspace=0.22, top=0.72, bottom=0.21, left=0.07, right=0.98)
    a = dc["design_a_fixed_test"]
    af = dc["design_a_family_excluded_from_training"]
    e = dc["design_a_earlier_test_window"]
    bdes = dc["design_b_fixed_train"]
    panels = [
        (f"(a) test fixed, 20–23 Nov\nn = {fmt(a['test']['launches'])}, {a['test']['losses']} losses, base "
         f"{100 * a['test']['base_rate']:.1f}%", [(a, "template in training", S.CAT[1], "o"),
                                                  (af, "template excluded from training", S.CAT[2], "s")],
         "days_stale", "age of the training data (days)"),
        (f"(b) test fixed, 2–5 Nov\nn = {fmt(e['test']['launches'])}, {e['test']['losses']} losses, base "
         f"{100 * e['test']['base_rate']:.1f}%", [(e, "4-day training window", S.CAT[2], "s")],
         "days_stale", "age of the training data (days)"),
        (f"(c) trained 21–24 Oct, then frozen\nn = {fmt(bdes['train']['launches'])} training launches, "
         f"{bdes['train']['losses']} losses", [(bdes, "frozen model", S.CAT[0], "^")],
         "days_after_train", "days after the training window"),
    ]
    ymax = max(p["lift_ci"][1] for d in (a, af, e, bdes) for p in d["points"]) * 1.32
    for j, (title, series, xk, xl) in enumerate(panels):
        ax = fig.add_subplot(gs[0, j])
        for d, nm, c, mk in series:
            xs = np.array([p[xk] for p in d["points"]], float)
            off = {"o": -0.6, "s": 0.6}.get(mk, 0) if len(series) > 1 else 0
            ys = [p["lift"] for p in d["points"]]
            lo = [p["lift"] - p["lift_ci"][0] for p in d["points"]]
            hi = [p["lift_ci"][1] - p["lift"] for p in d["points"]]
            ax.errorbar(xs + off, ys, yerr=[lo, hi], fmt=mk, color=c, markersize=10, capsize=5, lw=1.6, label=nm)
        ax.axhline(1, color=S.MUTED, linewidth=1.2, linestyle=(0, (3, 3)))
        ax.set_ylim(0, ymax)
        ax.set_title(title, fontsize=S.T_SMALL + 1, loc="left")
        ax.set_xlabel(xl, fontsize=S.T_SMALL + 1)
        if xk == "days_stale":
            ax.invert_xaxis()
        if j == 0:
            ax.set_ylabel("lift = PR-AUC / base rate")
        S.mono_ticks(ax)
        ax.legend(loc="upper left", fontsize=S.T_SMALL - 1)
    fig.text(0.07, 0.062, "Lift with bootstrap 95% intervals; the 3 Nov scam family is excluded from every test window; "
             "training windows are four days, subsampled to equal size."+"\n"+"Launches from 6 to 16 Nov have no valid labels "
             "(block-time bug), so no point uses them. Post hoc.", fontsize=S.T_SMALL, color=S.INK)
    S.frame(fig, "Which period a model learns from matters more than its age",
            "Training-data age and frozen decay on the live record, 21 Oct to 23 Nov 2026 (post hoc); n per panel "
            "in the panel titles",
            "backend/reports/decay_cadence.json (backend/scripts/phase12_decay.py); restyle of report Figure 13")
    S.save(fig, "19_cadence")
    reg(19, 4, "19_cadence", "Which period a model learns from matters more than its age",
        "Lift depends on which period the model was trained on more than on how many days have passed; the "
        "post-break training windows score far higher on the 20–23 Nov test.",
        "Restyle of report Figure 13. (a) and (b) hold a test window fixed and vary the age of a four-day training "
        "window; (c) holds the training window fixed and scores later windows. Lift with bootstrap 95% intervals; "
        "scam family excluded from every test window. Post hoc.",
        f"(a) {fmt(a['test']['launches'])} test launches, (b) {fmt(e['test']['launches'])}, "
        f"(c) {fmt(bdes['train']['launches'])} training launches", "backend/reports/decay_cadence.json")


def fig20(reg):
    td = _j(REP / "track_d.json")
    g, r, pa = td["gate"], td["result"], td["pr_auc"]
    fig = S.canvas(top=0.80, bottom=0.14, left=0.06, right=0.97)
    ax = fig.add_axes([0.06, 0.40, 0.90, 0.32])
    ax.axvspan(g["min_gain"], 0.12, color="#e8f2ea")
    ax.axvline(0, color=S.INK, linewidth=1.4)
    ax.axvline(g["min_gain"], color=S.GOOD, linewidth=2.6)
    ax.text(g["min_gain"] + 0.003, 0.92, f"registered gate: gain ≥ +{g['min_gain']:.2f}\nand interval above 0 → pass",
            color=S.GOOD, fontsize=S.T_BODY, fontweight="bold", va="top", transform=ax.get_xaxis_transform())
    ax.errorbar(r["gain_primary"], 0.4, xerr=[[r["gain_primary"] - r["ci"][0]], [r["ci"][1] - r["gain_primary"]]],
                fmt="o", color=S.BAD, markersize=16, capsize=10, lw=3)
    S.num(ax, r["gain_primary"], 0.12, f"measured: {r['gain_primary']:+.3f}  [{r['ci'][0]:+.3f}, {r['ci'][1]:+.3f}]",
          ha="center", size=S.T_BODY + 1, color=S.BAD, fontweight="bold", transform=ax.get_xaxis_transform())
    ax.set_xlim(-0.25, 0.12)
    ax.set_ylim(0, 1)
    ax.set_yticks([])
    ax.grid(axis="y", visible=False)
    ax.set_xlabel("change in PR-AUC from adding Track D wallet-history features (paired bootstrap 95%)")
    S.mono_ticks(ax)
    bx = fig.add_axes([0.06, 0.08, 0.90, 0.20])
    bx.axis("off")
    rows = [("baseline, 23 features", pa["baseline_23"]["primary"]), ("plus Track D", pa["plus_track_d"]["primary"]),
            ("Track D alone", pa["track_d_alone"]["primary"])]
    bx.text(0, 1, "PR-AUC on the primary set", fontsize=S.T_BODY, fontweight="bold", va="top", transform=bx.transAxes)
    for i, (nm, v) in enumerate(rows):
        bx.text(0.02 + i * 0.33, 0.55, nm, fontsize=S.T_BODY, va="top", transform=bx.transAxes)
        S.num(bx, 0.02 + i * 0.33, 0.2, f"{v:.3f}", size=S.T_TITLE, va="top", transform=bx.transAxes, fontweight="bold")
    S.frame(fig, "Track D failed its registered gate: wallet history made the model worse",
            f"Primary set: n = {fmt(td['sets']['primary'])} launches ({td['sets']['primary_losses']} losses), from 16 Nov "
            f"11:30 PKT to the run on {d_(td['generated_at']).astimezone(PKT):%d %b %Y}; trained on "
            f"{fmt(td['sets']['train'])} earlier launches",
            "backend/reports/track_d.json; split at resolver.FIX_DEPLOYED_AT; 2,000 paired bootstrap resamples, "
            "seed 20261205")
    S.save(fig, "20_track_d_gate")
    reg(20, 4, "20_track_d_gate", "Track D failed its registered gate: wallet history made the model worse",
        f"Adding wallet-history features changed PR-AUC by {r['gain_primary']:+.3f} [{r['ci'][0]:+.3f}, {r['ci'][1]:+.3f}] "
        f"against a registered gate of +{g['min_gain']:.2f}: a clear, pre-registered negative result.",
        "The registered threshold (gain of at least +0.03 with the interval above zero) and the measured change with "
        "its paired bootstrap interval, with the three PR-AUCs underneath.",
        f"{fmt(td['sets']['primary'])} launches, {td['sets']['primary_losses']} losses (primary); train {fmt(td['sets']['train'])}",
        "backend/reports/track_d.json")


# ---------------------------------------------------------------------------
# Tier 5
# ---------------------------------------------------------------------------
DISPLAY = {"Self-declared test or rug": "Self-declared|test or rug"}


def fig21(reg):
    cl = _j(REP / "category_landscape.json")["template_free"]
    base = cl["base_rate"]
    cats, subs = cl["categories"], cl["subcategories"]
    parent = {s: s.split("/")[0] for s in subs}
    # Seating: categories with subcategories (long outer labels) sit left and right, where radial labels
    # run horizontally; leaf categories (short labels) fill the top and bottom. Longest leaf names go
    # next to the sides.
    nk = {c: sum(1 for s in subs if parent[s] == c) for c in cats}
    withk = sorted([c for c in cats if nk[c]], key=lambda c: -nk[c])
    right, left = [], []
    for c in withk:
        (right if sum(nk[x] for x in right) <= sum(nk[x] for x in left) else left).append(c)
    leaves = sorted([c for c in cats if not nk[c]], key=lambda c: -len(c))
    top, bottom = leaves[0::2], leaves[1::2]

    def ends_out(xs):
        a, b = xs[0::2], xs[1::2]
        return a + b[::-1]

    top, bottom = ends_out(top), ends_out(bottom)
    order = right + ["_gap1"] + top + ["_gap2"] + left + ["_gap3"] + bottom + ["_gap4"]
    slots = {c: 1.1 if c.startswith("_gap") else (1.8 if "|" in DISPLAY.get(c, "") else
                                                    max(1, sum(1 for s in subs if parent[s] == c))) for c in order}
    tot = sum(slots.values())
    hi = max(v["loss_rate"] for v in list(cats.values()) + list(subs.values()) if not v["insufficient"])
    norm = S.risk_norm(base, 0.0, max(hi, base * 2))
    fig = plt.figure(figsize=(S.W, S.H))
    ax = fig.add_axes([0.15, 0.0, 0.70, 0.87])
    ax.set_aspect("equal")
    ax.axis("off")
    ax.set_ylim(-3.4, 3.4)
    ax.set_xlim(-4.86, 4.86)
    R1, R2 = 1.5, 2.15
    maxl = max(v["launches"] for v in list(cats.values()) + list(subs.values()))
    rad = lambda n: 0.07 + 0.2 * math.sqrt(n / maxl)  # noqa: E731
    SX, SY = 1.4, 0.85
    pos = {}
    start = -math.pi * sum(slots[c] for c in right) / tot
    disp = lambda c: DISPLAY.get(c, c).replace("|", chr(10))  # noqa: E731

    def node(x, y, v, r, square=False):
        ins = v["insufficient"]
        fc = "none" if ins else S.RISK_CMAP(norm(v["loss_rate"]))
        kw = dict(facecolor=fc, edgecolor=S.INK, linewidth=1.4, linestyle=(0, (3, 2)) if ins else "-", zorder=4)
        ax.add_patch(Rectangle((x - r, y - r), 2 * r, 2 * r, **kw) if square else Circle((x, y), r, **kw))

    def nums_of(v):
        return "n<30 resolved" if v["insufficient"] else f"{100 * v['loss_rate']:.1f}% of {fmt(v['resolved'])}"

    def label(x, y, ang, name, v, size, dist):
        deg = math.degrees(ang) % 360
        right = deg <= 90 or deg >= 270
        rot = deg if right else deg - 180
        ha = "left" if right else "right"
        nx_, ny_ = math.cos(ang), math.sin(ang)
        tx_, ty_ = -ny_, nx_
        sh = 0.07
        up, dn = (4.0, 1.2) if chr(10) in name else (1, 1)
        ax.text(x + nx_ * dist + tx_ * sh * up, y + ny_ * dist + ty_ * sh * up, name, rotation=rot, rotation_mode="anchor",
                ha=ha, va="center", fontsize=size, color=S.INK, zorder=6)
        ax.text(x + nx_ * dist - tx_ * sh * dn, y + ny_ * dist - ty_ * sh * dn, nums_of(v), rotation=rot, rotation_mode="anchor",
                ha=ha, va="center", fontsize=size - 2, color=S.MUTED, fontfamily=S.MONO, zorder=6)

    for c in order:
        width = 2 * math.pi * slots[c] / tot
        if c.startswith("_gap"):
            start += width
            continue
        mid = start + width / 2
        x, y = SX * R1 * math.cos(mid), SY * R1 * math.sin(mid)
        pos[c] = (x, y, mid)
        r = rad(cats[c]["launches"])
        node(x, y, cats[c], r)
        kids = [s for s in subs if parent[s] == c]
        if not kids:
            label(x, y, mid, disp(c), cats[c], S.T_SMALL + 1, r + 0.07)
        else:
            # parent label: horizontal, just inside the ring, on a white box over the chords
            # parent label beside its own node, on the side facing the centre
            sgn = 1 if x > 0 else -1
            lx, ly = x - sgn * (r + 0.1), y
            hz = "right" if sgn > 0 else "left"
            if math.sin(mid) > 0.44:      # towards the top: label above the node
                lx, ly, hz = x, y + math.copysign(r + 0.3, y), "center"
            ax.text(lx, ly + 0.11, c, ha=hz, va="center", fontsize=S.T_SMALL + 1, fontweight="bold", zorder=7,
                    bbox=dict(facecolor="white", edgecolor="none", pad=0.6))
            ax.text(lx, ly - 0.13, nums_of(cats[c]), ha=hz, va="center", fontsize=S.T_SMALL - 1, color=S.MUTED,
                    fontfamily=S.MONO, zorder=7, bbox=dict(facecolor="white", edgecolor="none", pad=0.6))
            for i, s in enumerate(kids):
                a = start + width * (i + 0.5) / len(kids)
                sx, sy = SX * R2 * math.cos(a), SY * R2 * math.sin(a)
                ax.plot([x, sx], [y, sy], color=S.MUTED, linewidth=1, linestyle=(0, (3, 2)), zorder=2)
                rs = rad(subs[s]["launches"]) * 0.9
                node(sx, sy, subs[s], rs, square=True)
                label(sx, sy, a, s.split("/")[1], subs[s], S.T_SMALL, rs + 0.07)
        start += width
    # chords: the most common pairs of categories claimed by one name, drawn under everything else
    co = sorted(cl["cooccurrence"].items(), key=lambda kv: -kv[1])[:8]
    cmax = co[0][1]
    for pair, k in co:
        a_, b_ = pair.split("|")
        if a_ not in pos or b_ not in pos:
            continue
        (x1, y1, _), (x2, y2, _) = pos[a_], pos[b_]
        p = MPath([(x1 * 0.9, y1 * 0.9), (0.3 * (x1 + x2), 0.3 * (y1 + y2)), (x2 * 0.9, y2 * 0.9)],
                  [MPath.MOVETO, MPath.CURVE3, MPath.CURVE3])
        ax.add_patch(PathPatch(p, facecolor="none", edgecolor=S.MAG, alpha=0.45, linewidth=1 + 7 * k / cmax, zorder=1))
    ax.add_patch(Circle((0, 0), 0.42, facecolor=S.NEUTRAL, edgecolor=S.INK, linewidth=1.2, zorder=5))
    ax.text(0, 0.1, "base rate", ha="center", va="center", fontsize=S.T_SMALL, zorder=6)
    S.num(ax, 0, -0.12, f"{100 * base:.1f}%", ha="center", va="center", size=S.T_BODY + 3, fontweight="bold", zorder=6)
    # colour scale and legend
    cax = fig.add_axes([0.905, 0.22, 0.016, 0.5])
    sm = ScalarMappable(norm=norm, cmap=S.RISK_CMAP)
    cb = fig.colorbar(sm, cax=cax)
    cb.set_label("loss rate of resolved launches", fontsize=S.T_SMALL)
    cb.ax.axhline(base, color=S.INK, linewidth=3)
    cb.ax.text(-1.2, base, f"base {100 * base:.1f}%", ha="right", va="center", fontsize=S.T_SMALL, fontfamily=S.MONO,
               transform=cb.ax.get_yaxis_transform())
    cb.ax.yaxis.set_major_formatter(plt.FuncFormatter(lambda v, _: f"{100 * v:.0f}%"))
    S.mono_ticks(cb.ax)
    lg = fig.add_axes([0.02, 0.16, 0.17, 0.5])
    lg.axis("off")
    lg.legend(handles=[Line2D([], [], marker="o", color="w", markerfacecolor=S.NEUTRAL, markeredgecolor=S.INK,
                              markersize=14, label="category"),
                       Line2D([], [], marker="s", color="w", markerfacecolor=S.NEUTRAL, markeredgecolor=S.INK,
                              markersize=12, label="subcategory"),
                       Line2D([], [], marker="o", color="w", markerfacecolor="none", markeredgecolor=S.INK,
                              linestyle="none", markersize=14, label="under 30 resolved:\nno rate claimed"),
                       Line2D([], [], color=S.MAG, linewidth=5, alpha=0.6, label="launches claiming\nboth (top 8 pairs)")],
              loc="upper left", fontsize=S.T_SMALL, labelspacing=1.2)
    lg.text(0, 0.18, "Area = launches.\nGreen below the base\nrate, red above.\nA category is a self-label\nin the name, not a\nverified property.",
            fontsize=S.T_SMALL, color=S.MUTED, va="top")
    oil = subs.get("RWA/Oil and state funds")
    fig.text(0.04, 0.955, "Serious-sounding fund names are the dangerous ones", fontsize=S.T_TITLE, fontweight="bold",
             va="top")
    fig.text(0.04, 0.905, f"Template-free launches by the narrative their name claims: n = {fmt(cl['resolved'])} "
             f"resolved, 26 Oct to 25 Nov 2026", fontsize=S.T_SUB, color=S.MUTED, va="top")
    fig.text(0.02, 0.025, "Source: reports/category_landscape.json\n(template_free; taxonomy_v1)", fontsize=S.T_SMALL,
             color=S.MUTED)
    S.save(fig, "21_category_graph")
    reg(21, 5, "21_category_graph", "Serious-sounding fund names are the dangerous ones",
        f"Outside the template, oil and state-fund names lose {100 * oil['loss_rate']:.1f}% "
        f"[{100 * oil['loss_rate_ci'][0]:.1f}, {100 * oil['loss_rate_ci'][1]:.1f}] against a {100 * base:.1f}% base rate.",
        "Radial category graph, template excluded: categories on the inner ring, subcategories on the outer ring "
        "beside their parent, colour diverging around the base rate at the centre, area by launches; categories "
        "with under 30 resolved launches are dashed outlines with no rate. Chords: the eight most common pairs of "
        "categories claimed by one name.",
        f"{fmt(cl['resolved'])} resolved template-free launches ({cl['losses']} losses); 26 Oct to 25 Nov 2026",
        "backend/reports/category_landscape.json")


def fig22(reg):
    wk = T5["weekly"]
    weeks = list(wk)
    cats = ["RWA", "Meme", "Majors", "Infra", "AI"]
    styles = [(S.CAT[0], "-", "o"), (S.CAT[1], (0, (6, 3)), "s"), (S.CAT[2], (0, (2, 2)), "^"),
              (S.CAT[3], "-", "D"), ("#7a7a7a", (0, (8, 2, 2, 2)), "v")]
    fig = S.canvas(top=0.80, bottom=0.15, left=0.08, right=0.84)
    ax = fig.add_subplot(111)
    x = np.arange(len(weeks))
    ends = []
    for c, (col, ls, mk) in zip(cats, styles):
        y = [100 * wk[w].get(c, 0) / wk[w]["launches"] for w in weeks]
        ax.plot(x, y, color=col, linestyle=ls, marker=mk, markersize=9, linewidth=2.6)
        ends.append([y[-1], c, col])
    ends.sort()
    for i in range(1, len(ends)):                       # spread end labels at least 1.3 points apart
        ends[i][0] = max(ends[i][0], ends[i - 1][0] + 1.3)
    for yv, c, col in ends:
        ax.text(x[-1] + 0.15, yv, c, fontsize=S.T_BODY, color=col, va="center", fontweight="bold")
    tn = [100 * wk[w]["template_named"] / wk[w]["launches"] for w in weeks]
    ax2 = ax.twinx()
    ax2.bar(x, tn, width=0.55, color=S.BAD, alpha=0.18, edgecolor=S.BAD, hatch="//", linewidth=1, zorder=0)
    ax2.set_ylim(0, 100)
    ax2.set_ylabel("template-named launches, % (bars)", color=S.BAD)
    ax2.grid(False)
    ax2.spines["right"].set_visible(True)
    S.mono_ticks(ax2)
    ax.set_zorder(ax2.get_zorder() + 1)
    ax.patch.set_visible(False)
    jump = int(np.argmax(np.diff(tn))) + 1
    ax.text(x[0] - 0.2, 26.4, f"hatched bars: template-named launches, {tn[jump - 1]:.0f}% → {tn[jump]:.0f}% of the week",
             fontsize=S.T_BODY, color=S.BAD, fontweight="bold", va="top", zorder=6,
             bbox=dict(facecolor="white", edgecolor="none", pad=2))
    labels = []
    for w in weeks:
        y_, n_ = w.split("-W")
        mon = datetime.fromisocalendar(int(y_), int(n_), 1)
        labels.append(f"{mon:%d %b}")
    ax.set_xticks(x, labels)
    ax.set_ylim(0, 30)
    ax.set_xlabel("week starting (UTC); first and last weeks are partial")
    ax.set_ylabel("share of all logged launches whose name claims it (%)")
    S.mono_ticks(ax)
    rwa0 = 100 * wk[weeks[3]]["RWA"] / wk[weeks[3]]["launches"]
    rwa1 = 100 * wk[weeks[-1]]["RWA"] / wk[weeks[-1]]["launches"]
    S.frame(fig, "RWA names more than doubled their share of launches in late November",
            f"Weekly category share, every logged launch with a name: n = {fmt(T5['with_name'])}, "
            "19 Oct to 5 Dec 2026 (UTC)",
            "queries_t5.py (category_hype_full.load_all, taxonomy_v1) -> data/tier5.json; template-named = exact name "
            "and symbol of a scored template launch")
    S.save(fig, "22_hype_series")
    reg(22, 5, "22_hype_series", "RWA names more than doubled their share of launches in late November",
        f"RWA's share went from {rwa0:.0f}% (week of {labels[3]}) to {rwa1:.0f}% (week of {labels[-1]}), as "
        "template-named launches rose from a few percent to a quarter of the record.",
        "Weekly share of all logged launches whose name claims each of the five largest categories (lines), with "
        "the weekly share of template-named launches (bars, right axis). First and last weeks are partial.",
        f"{fmt(T5['with_name'])} logged launches; 19 Oct to 5 Dec 2026", "queries_t5.py -> data/tier5.json")


def fig23(reg):
    h = _j(REP / "category_hype_full.json")
    days = [datetime.fromisoformat(d) for d in h["share_pct_7d_all"]["days"]]
    a = h["share_pct_7d_all"]["RWA"]
    b = h["share_pct_7d_without_template_names"]["RWA"]
    import matplotlib.dates as mdates
    fig = S.canvas(top=0.80, bottom=0.14, left=0.08, right=0.84)
    ax = fig.add_subplot(111)
    x = mdates.date2num(days)
    ax.fill_between(x, b, a, color=S.BAD, alpha=0.15, hatch="//", edgecolor=S.BAD, linewidth=0)
    ax.plot(x, a, color=S.CAT[0], linewidth=3, label="RWA, all launches")
    ax.plot(x, b, color=S.CAT[1], linewidth=3, linestyle=(0, (6, 3)), label="RWA, template names removed")
    ax.text(x[-1] + 0.4, a[-1], "all launches", fontsize=S.T_BODY, color=S.CAT[0], va="center", fontweight="bold")
    ax.text(x[-1] + 0.4, b[-1], "template names\nremoved", fontsize=S.T_BODY, color=S.CAT[1], va="center",
            fontweight="bold")
    i13 = min(range(len(days)), key=lambda i: abs((days[i] - datetime(2026, 11, 13)).days))
    i25 = min(range(len(days)), key=lambda i: abs((days[i] - datetime(2026, 11, 25)).days))
    ax.annotate(f"a real wave: {b[i13]:.0f}% → {b[i25]:.0f}%\nwithout the template", xy=(x[i25], b[i25]),
                xytext=(x[i13] - 6, 19), fontsize=S.T_BODY, color=S.CAT[1], fontweight="bold",
                arrowprops=dict(arrowstyle="-|>", color=S.CAT[1], lw=1.8))
    ax.text(x[-4], (a[-4] + b[-4]) / 2, "then farmed:\nthe gap is\ntemplate names", fontsize=S.T_BODY, color=S.BAD,
            fontweight="bold", ha="center", va="center")
    ax.xaxis.set_major_locator(mdates.WeekdayLocator(byweekday=0))
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%d %b"))
    ax.set_ylim(0, 26)
    ax.set_xlabel("day (UTC), 7-day rolling")
    ax.set_ylabel("RWA share of logged launches (%)")
    S.mono_ticks(ax)
    p = h["template_name_proxy"]
    S.frame(fig, "A real RWA wave, then farmed by the template",
            f"RWA share of every logged launch, 7-day rolling: n = {fmt(h['with_name'])} launches, 19 Oct to 5 Dec 2026 (UTC)",
            f"backend/reports/category_hype_full.json (rwa test); template names {100 * p['precision_on_scored']:.0f}% "
            f"precision, {100 * p['recall_on_scored']:.0f}% recall on scored launches")
    S.save(fig, "23_rwa")
    reg(23, 5, "23_rwa", "A real RWA wave, then farmed by the template",
        f"RWA rose from {b[i13]:.0f}% to {b[i25]:.0f}% of launches between 13 and 25 Nov without template names; after "
        "that the extra share is template names.",
        "RWA share of all logged launches (solid) and with template-named launches removed (dashed), 7-day rolling; "
        "the hatched gap is template names. Template names: exact name and symbol of a scored template launch "
        f"({100 * p['precision_on_scored']:.0f}% precision, {100 * p['recall_on_scored']:.0f}% recall).",
        f"{fmt(h['with_name'])} logged launches; 19 Oct to 5 Dec 2026", "backend/reports/category_hype_full.json")


def fig24(reg):
    d = _j(REP / "category_disguise.json")
    N, ex = d["numbers"], d["examples"]
    base = N["base_rate_all"]
    fig = S.canvas(top=0.80, bottom=0.12, left=0.06, right=0.97)
    ax = fig.add_axes([0.21, 0.18, 0.31, 0.56])
    rows = [("hidden characters", N["invisible"]["rate"], N["invisible"]["n"], N["invisible"]["ci"]),
            ("all resolved launches", base, N["resolved"], None),
            ("template, hidden", N["invisible_template"]["rate"], N["invisible_template"]["n"], None),
            ("template, plain", N["template_without_invisible"]["rate"], N["template_without_invisible"]["n"], None)]
    y = np.array([3.3, 2.3, 0.9, 0.0])
    norm = S.risk_norm(base, 0, 1)
    for yi, (nm, r, n, ci) in zip(y, rows):
        ax.barh(yi, 100 * r, height=0.62, color=S.RISK_CMAP(norm(r)), edgecolor=S.INK, linewidth=1.0,
                hatch="//" if "hidden" in nm else "")
        if ci:
            ax.errorbar(100 * r, yi, xerr=[[100 * (r - ci[0])], [100 * (ci[1] - r)]], color=S.INK, capsize=6, lw=1.6)
        S.num(ax, 100 * r + (6 if ci else 1.5), yi, f"{100 * r:.1f}%  n = {fmt(n)}", size=S.T_BODY, va="center")
        ax.text(-1.5, yi, nm, ha="right", va="center", fontsize=S.T_BODY)
    ax.axvline(100 * base, color=S.INK, linewidth=1.6, linestyle=(0, (4, 3)))
    S.num(ax, 100 * base + 1, 3.95, f"base rate {100 * base:.1f}%", size=S.T_SMALL, color=S.INK)
    ax.text(1, 1.55, "inside the template:", fontsize=S.T_SMALL + 1, color=S.MUTED, style="italic",
            bbox=dict(facecolor="white", edgecolor="none", pad=1))
    ax.set_xlim(0, 145)
    ax.set_ylim(-0.6, 4.2)
    ax.set_yticks([])
    ax.set_xticks([0, 25, 50, 75, 100], ["0", "25", "50", "75", "100"])
    ax.set_xlabel("% that lost buyers half their money within 6 h")
    ax.grid(axis="y", visible=False)
    S.mono_ticks(ax)
    tx = fig.add_axes([0.58, 0.12, 0.40, 0.64])
    tx.axis("off")
    tx.text(0, 1.0, "A marker of the operation,\nnot an independent risk signal", fontsize=S.T_BODY + 2,
            fontweight="bold", va="top", transform=tx.transAxes)
    tx.text(0, 0.84, f"{100 * N['template_share']:.0f}% of the {N['invisible']['n']} are the template; only "
            f"{N['invisible_not_template']['n']} sit outside it ({N['invisible_not_template']['losses']} loss).",
            fontsize=S.T_SMALL + 1, va="top", transform=tx.transAxes, color=S.INK)
    tx.text(0, 0.74, f"{'shows':<10} {'stored as (▮ = hidden)':<26} {'n':>4}", fontfamily=S.MONO, fontsize=S.T_SMALL,
            fontweight="bold", va="top", transform=tx.transAxes)
    INV = {chr(c) for c in (0x200a, 0x200b, 0x200c, 0x200d, 0x200e, 0x200f, 0x2060, 0xfeff, 0x00ad,
                            0x202a, 0x202b, 0x202c, 0x202d, 0x202e)}
    rtl = chr(0x202e)
    pick = [ex[i] for i in (0, 1, 3, 5, 6) if i < len(ex)]
    for i, e in enumerate(pick):
        plain = "".join(ch for ch in e["symbol"] if ch not in INV)
        shown = plain[::-1] if rtl in e["symbol"] else plain          # an override reverses what the wallet shows
        stored = "".join("▮" if ch in INV else ch for ch in e["symbol"])
        tx.text(0, 0.64 - i * 0.095, f"{shown[:10]:<10} {stored[:26]:<26} {e['launches_with_symbol']:>4}",
                fontfamily=S.MONO, fontsize=S.T_SMALL, va="top", transform=tx.transAxes)
    tx.text(0, 0.64 - 5 * 0.095 - 0.01, "USDT: a right-to-left override makes the stored bytes 'TDSU'\n"
            "display as 'USDT', so a filter reading the bytes never sees 'USDT'.",
            fontsize=S.T_SMALL, color=S.MUTED, va="top", transform=tx.transAxes)
    S.frame(fig, f"Hidden characters in a name: {100 * N['invisible']['rate']:.0f}% lose, because it is the template",
            f"Resolved Base launches scored live: n = {fmt(N['resolved'])}, 26 Oct to 25 Nov 2026; "
            f"{N['invisible']['n']} with hidden characters",
            f"backend/reports/category_disguise.json; colour diverges around the {100 * base:.1f}% base rate; "
            "table n = launches sharing the symbol")
    S.save(fig, "24_disguise")
    reg(24, 5, "24_disguise", f"Hidden characters in a name: {100 * N['invisible']['rate']:.0f}% lose, because it is the template",
        f"{N['invisible']['n']} launches with hidden characters lost {100 * N['invisible']['rate']:.1f}% "
        f"[{100 * N['invisible']['ci'][0]:.1f}, {100 * N['invisible']['ci'][1]:.1f}], {N['invisible']['lift_vs_all']}× the "
        f"{100 * base:.1f}% base; inside the template, disguised {100 * N['invisible_template']['rate']:.1f}% against "
        f"plain {100 * N['template_without_invisible']['rate']:.1f}%: a marker of the operation, not an independent signal.",
        "Loss rate for launches with hidden characters against all resolved launches, and inside the template for "
        "disguised against plain names, colour diverging around the base rate; examples of how the names are stored.",
        f"{fmt(N['resolved'])} resolved launches; {N['invisible']['n']} with hidden characters; 26 Oct to 25 Nov 2026",
        "backend/reports/category_disguise.json")


def fig25(reg):
    q = T5["quantum_daily"]
    days = [datetime.fromisoformat(d) for d in q]
    v = list(q.values())
    import matplotlib.dates as mdates
    fig = S.canvas(top=0.80, bottom=0.14, left=0.08, right=0.97)
    ax = fig.add_subplot(111)
    x = mdates.date2num(days)
    n = np.array([r["launches"] for r in v])
    sc = np.array([r["scored"] for r in v])
    rs = np.array([r["resolved"] for r in v])
    ax.bar(x, n, width=0.8, color=S.MAG_LIGHT, edgecolor=S.MAG, label="quantum-named launches")
    ax.bar(x, sc, width=0.8, color=S.MAG, edgecolor=S.MAG, label="of which scored")
    ax.bar(x, rs, width=0.8, color=S.CAT[0], hatch="//", edgecolor="white", label="of which have a 6-hour outcome")
    dec = [i for i, d in enumerate(days) if d >= datetime(2026, 12, 3)]
    tot_dec = int(n[dec].sum())
    ax.annotate(f"{tot_dec} launches in 3 days,\n{int(sc[dec].sum())} scored, {int(rs[dec].sum())} resolved:\nEMERGING, OUTCOMES NOT YET IN",
                xy=(x[dec[0]], n[dec[0]]), xytext=(x[dec[0]] - 22, n.max() * 0.72), fontsize=S.T_BODY,
                fontweight="bold", color=S.INK, arrowprops=dict(arrowstyle="-|>", color=S.INK, lw=1.8))
    ax.xaxis.set_major_locator(mdates.WeekdayLocator(byweekday=0))
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%d %b"))
    ax.set_xlabel("launch day (UTC)")
    ax.set_ylabel("launches per day (count)")
    S.mono_ticks(ax)
    ax.legend(loc="upper left")
    S.frame(fig, "Quantum names surged in December; whether they rug is not known yet",
            f"Launches whose name claims the quantum narrative, per day: n = {fmt(int(n.sum()))} of "
            f"{fmt(T5['with_name'])} logged launches, 19 Oct to 5 Dec 2026 (UTC)",
            "visualizations/queries_t5.py (QUANTUM_OUTCOME_SQL, taxonomy_v1) -> data/tier5.json; do not pair with "
            "the earlier 'Quantum 0 of 36' figure")
    S.save(fig, "25_quantum_wave")
    reg(25, 5, "25_quantum_wave", "Quantum names surged in December; whether they rug is not known yet",
        f"{tot_dec} quantum-named launches appeared on 3 to 5 Dec; none has a 6-hour outcome yet, so no loss rate is "
        "claimed.",
        "Quantum-named launches per day, with how many were scored and how many have an exact 6-hour outcome. "
        "Labelled emerging: the December wave has no resolved outcomes.",
        f"{fmt(int(n.sum()))} quantum-named launches; 19 Oct to 5 Dec 2026", "queries_t5.py -> data/tier5.json")


ALL = [fig06, fig07, fig08, fig09, fig10_skip, fig11, fig12, fig13, fig14, fig15, fig16, fig17, fig18, fig19,
       fig20, fig21, fig22, fig23, fig24, fig25]
