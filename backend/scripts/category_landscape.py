"""Category landscape, blocks 3 and 4: what each declared narrative is worth.

    python -m scripts.category_landscape   # -> reports/category_landscape.json, figures

Analysis only. Nothing here touches the model, the scorer or buyer-loss-v1.

**Population:** live launches scored within 6 h of launch (the timely rule),
inside `resolver.VALID_SQL`, with name and symbol fetched into
`token_metadata` (`scripts.category_fetch`). Resolved means an exact 6-hour
label (`buyer_loss` not null). Loss = buyer_loss (price at 6 h <= half the
minute-5 price).

**Measures per category:**
- **hype:** launches per ISO week and share of that week's launches;
- **quality:** resolved, losses, loss rate with a Wilson 95% interval; under
  30 resolved is reported as insufficient, not as a rate;
- **as-of prior:** for category c at time t, the loss rate of c's launches
  whose label resolved strictly before t, shrunk toward the global loss rate
  of everything resolved before t: (losses + K * base) / (n + K), K = 30.
  A leakage test asserts no contributor resolved at or after t.

Every figure is given with and without the template family (`FAMILY_V2_SQL`),
because the template is 84.5% losses and would otherwise decide any category
it is named into.
"""
from __future__ import annotations

import bisect
import json
import math
import random
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import networkx as nx
import numpy as np
from sqlalchemy import text

from blocklens.category.classify import TAXONOMY, classify, load
from blocklens.config import SEEDS
from blocklens.live import resolver as rv
from blocklens.store.db import session_factory
from scripts.phase11_posthoc import FAMILY_V2_SQL

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "reports" / "category_landscape.json"
FIG = ROOT / "reports" / "figures"
K = 30                    # prior shrinkage, in pseudo-launches
MIN_RESOLVED = 30
GENERIC = {"Infra"}       # broad words ("network", "protocol"); coverage is also given without them


def wilson(k: int, n: int, z: float = 1.96) -> list[float]:
    if n == 0:
        return [float("nan")] * 2
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return [round(max(0.0, c - h), 4), round(min(1.0, c + h), 4)]


def load_rows() -> tuple[list[dict], dict]:
    with session_factory()() as s:
        q = s.execute(text(f"""
            select p.token_address, p.launch_ts, p.resolved_6h_at, p.buyer_loss, m.name, m.symbol, m.status,
                   coalesce({FAMILY_V2_SQL}, false)
            from live_prediction p join token_metadata m using (chain, token_address)
            where p.chain = 'base' and p.status = 'scored'
              and p.scored_at <= p.launch_ts + interval '6 hours' and {rv.VALID_SQL}
            order by p.launch_ts, p.token_address"""), rv.VALID_PARAMS).all()
        meta = {"fetched": s.execute(text("select count(*) from token_metadata")).scalar(),
                "fetched_by_status": dict(s.execute(text("select status, count(*) from token_metadata group by 1")).all()),
                "resolved_in_record": s.execute(text(f"""select count(*) from live_prediction where chain='base'
                    and status='scored' and buyer_loss is not null and scored_at <= launch_ts + interval '6 hours'
                    and {rv.VALID_SQL}"""), rv.VALID_PARAMS).scalar()}
    rows = []
    for tok, lt, rt, y, name, sym, st, fam in q:
        c = classify(name, sym)
        rows.append({"token": tok, "launch": lt, "resolved_at": rt, "y": None if y is None else int(bool(y)),
                     "name": name, "symbol": sym, "template": bool(fam), "cats": c["categories"],
                     "subs": c["subcategories"], "invisible": c["invisible_chars"]})
    return rows, meta


def week(t: datetime) -> str:
    y, w, _ = t.isocalendar()
    return f"{y}-W{w:02d}"


def table(rows: list[dict], key: str) -> dict:
    out = {}
    groups = defaultdict(list)
    for r in rows:
        for c in r[key]:
            groups[c].append(r)
    for c, g in sorted(groups.items(), key=lambda kv: -len(kv[1])):
        res = [r for r in g if r["y"] is not None]
        k = sum(r["y"] for r in res)
        out[c] = {"launches": len(g), "resolved": len(res), "losses": k,
                  "loss_rate": round(k / len(res), 4) if len(res) >= MIN_RESOLVED else None,
                  "loss_rate_ci": wilson(k, len(res)) if len(res) >= MIN_RESOLVED else None,
                  "insufficient": len(res) < MIN_RESOLVED,
                  "template_share": round(sum(r["template"] for r in g) / len(g), 3)}
    return out


def asof_prior(rows: list[dict], cats: list[str]) -> tuple[dict, dict]:
    """Prior per (launch, category) at t = launch time, from labels resolved strictly before t."""
    res = sorted((r for r in rows if r["y"] is not None), key=lambda r: r["resolved_at"])
    times = [r["resolved_at"] for r in res]
    cum_all = np.cumsum([0] + [r["y"] for r in res])
    per = {}
    for c in cats:
        mem = [r for r in res if c in r["cats"]]
        per[c] = ([r["resolved_at"] for r in mem], np.cumsum([0] + [r["y"] for r in mem]))
    priors: dict[tuple[str, str], dict] = {}
    for r in rows:
        t = r["launch"]
        i = bisect.bisect_left(times, t)              # contributors: resolved_at < t
        base = cum_all[i] / i if i else None
        for c in r["cats"]:
            ts, cum = per[c]
            j = bisect.bisect_left(ts, t)
            if base is None:
                continue
            priors[(r["token"], c)] = {"t": t, "n": j, "losses": int(cum[j]),
                                       "prior": (cum[j] + K * base) / (j + K), "base": base}
    # leakage test: recompute a seeded sample by brute force and assert every contributor resolved before t
    rng = random.Random(SEEDS.phase12)
    keys = rng.sample(sorted(priors), min(500, len(priors)))
    bad = 0
    for tok, c in keys:
        p = priors[(tok, c)]
        contrib = [r for r in res if c in r["cats"] and r["resolved_at"] < p["t"]]
        late = [r for r in res if c in r["cats"] and r["resolved_at"] >= p["t"]]
        assert all(r["resolved_at"] < p["t"] for r in contrib)
        if len(contrib) != p["n"] or sum(r["y"] for r in contrib) != p["losses"]:
            bad += 1
        # the launch itself can never contribute to its own prior: it resolves 6 h after t at the earliest
        assert all(r["token"] != tok for r in contrib)
        _ = late
    assert bad == 0, f"{bad} priors disagree with the brute-force recompute"
    return priors, {"checked": len(keys), "mismatches": bad,
                    "rule": "contributors to the prior at t are exactly the category's launches with resolved_at < t; "
                            "brute-force recompute agrees on every sampled (launch, category); no launch contributes "
                            "to its own prior"}


def hype(rows: list[dict], cats: list[str]) -> dict:
    by_week = defaultdict(list)
    for r in rows:
        by_week[week(r["launch"])].append(r)
    out = {}
    for w in sorted(by_week):
        g = by_week[w]
        cnt = Counter(c for r in g for c in r["cats"])
        out[w] = {"launches": len(g), **{c: {"n": cnt[c], "share": round(cnt[c] / len(g), 4)} for c in cats}}
    return out


def cooccur(rows: list[dict], cats: list[str]) -> dict:
    e = Counter()
    for r in rows:
        cs = sorted(r["cats"])
        for i in range(len(cs)):
            for j in range(i + 1, len(cs)):
                e[(cs[i], cs[j])] += 1
    return {f"{a}|{b}": n for (a, b), n in e.most_common()}


# ---- figures -------------------------------------------------------------------
INK, GREY = "#222222", "#8a8a8a"
plt.rcParams.update({
    "font.family": "DejaVu Sans", "font.size": 9, "axes.titlesize": 10, "axes.labelsize": 9,
    "xtick.labelsize": 8, "ytick.labelsize": 8, "legend.fontsize": 8, "legend.frameon": False,
    "axes.spines.top": False, "axes.spines.right": False, "axes.edgecolor": INK, "text.color": INK,
    "savefig.bbox": "tight", "savefig.pad_inches": 0.04, "svg.fonttype": "none", "pdf.fonttype": 42,
})


def save(fig, name: str) -> None:
    FIG.mkdir(parents=True, exist_ok=True)
    for ext in ("pdf", "svg"):
        fig.savefig(FIG / f"{name}.{ext}")
    from io import BytesIO
    from PIL import Image
    buf = BytesIO()
    fig.savefig(buf, format="png", dpi=150)
    fig.savefig(FIG / f"{name}.png", dpi=150)
    (FIG / "greyscale_proof").mkdir(exist_ok=True)
    Image.open(buf).convert("L").save(FIG / "greyscale_proof" / f"{name}.png")
    plt.close(fig)


CMAP = matplotlib.colors.LinearSegmentedColormap.from_list(
    "loss", plt.get_cmap("magma_r")(np.linspace(0.05, 0.85, 256)))   # luminance falls monotonically: greyscale-safe


def graph_figure(top: dict, sub: dict, edges: dict, base: float, n_res: int, n_all: int, tag: str) -> None:
    """Categories on a ring (angle by size order), subcategories outside their parent,
    co-occurrence as chords inside the ring."""
    bysize = list(top)                                 # sorted by launches
    cats = [bysize[i // 2] if i % 2 == 0 else bysize[-(i // 2) - 1] for i in range(len(bysize))]  # big, small, big...  (interleaved so small ones do not crowd)
    subs = {}
    for sname, v in sub.items():
        if v["launches"] >= 15:
            subs.setdefault(sname.split("/")[0], []).append((sname, v))
    # each category gets an angular sector sized by max(1, its subcategories); parents at the
    # sector centre on the inner ring, subcategories spread across the sector on the outer ring
    width = {c: 1.4 + 0.8 * len(subs.get(c, [])) for c in cats}
    total = sum(width.values())
    pos, ang, a0 = {}, {}, math.pi / 2
    for c in cats:
        span = 2 * math.pi * width[c] / total
        ang[c] = a0 - span / 2
        pos[c] = (math.cos(ang[c]), math.sin(ang[c]))
        items = subs.get(c, [])
        for j, (sname, _) in enumerate(items):
            a = a0 - span * (j + 0.5) / len(items)
            pos[sname] = (1.7 * math.cos(a), 1.7 * math.sin(a))
        a0 -= span
    allv = {**top, **{k: v for its in subs.values() for k, v in its}}
    rated = [v["loss_rate"] for v in allv.values() if v.get("loss_rate") is not None]
    vmax = max(rated + [2 * base])
    norm = matplotlib.colors.Normalize(vmin=0, vmax=vmax)
    vol = max(v["launches"] for v in allv.values())
    area = lambda n: 25 + 900 * n / vol

    fig, ax = plt.subplots(figsize=(7.6, 7.4))
    co = [(k.split("|"), n) for k, n in edges.items() if n >= 5]
    wmax = max([n for _, n in co] + [1])
    for (a_, b_), n in co:
        (x1, y1), (x2, y2) = pos[a_], pos[b_]
        ax.annotate("", (x2, y2), (x1, y1), arrowprops=dict(
            arrowstyle="-", color="#4a90c2", alpha=0.55, linewidth=0.5 + 6 * n / wmax,
            connectionstyle="arc3,rad=0.18"), zorder=1)
    for parent, items in subs.items():
        for sname, _ in items:
            ax.plot(*zip(pos[parent], pos[sname]), linestyle=(0, (3, 2)), color="#777777", linewidth=0.8, zorder=1)
    for nd, v in allv.items():
        is_top = "/" not in nd
        x, y = pos[nd]
        kw = dict(s=area(v["launches"]), edgecolor=INK, linewidth=1.2 if is_top else 0.7, zorder=3,
                  marker="o" if is_top else "s")
        if v.get("loss_rate") is None:
            ax.scatter(x, y, facecolor="white", hatch="//////", **kw)
        else:
            ax.scatter(x, y, color=CMAP(norm(v["loss_rate"])), **kw)
        rate = "n<30 resolved" if v.get("loss_rate") is None else f"{100 * v['loss_rate']:.1f}% of {v['resolved']:,}"
        r = math.hypot(x, y)
        off = math.sqrt(area(v["launches"])) / 2 + 6
        ux, uy = (x / r, y / r) if r else (0, 1)
        ha = "left" if ux > 0.3 else ("right" if ux < -0.3 else "center")
        va = "bottom" if uy > 0.3 else ("top" if uy < -0.3 else "center")
        if is_top and len(subs.get(nd, [])) >= 2:  # top-level labels sit inside the ring, toward the centre, to keep the outside for subcategories
            ux, uy = -ux, -uy
            ha = {"left": "right", "right": "left"}.get(ha, ha)
            va = {"bottom": "top", "top": "bottom"}.get(va, va)
        ax.annotate(nd.split("/")[-1] + "\n" + rate, (x, y), xytext=(ux * off, uy * off), textcoords="offset points",
                    ha=ha, va=va, fontsize=7.4 if is_top else 6.4, fontweight="bold" if is_top else "normal",
                    zorder=4, bbox=dict(boxstyle="round,pad=0.12", fc="white", ec="none", alpha=0.8))
    sm = matplotlib.cm.ScalarMappable(norm=matplotlib.colors.Normalize(0, 100 * vmax), cmap=CMAP)
    cb = fig.colorbar(sm, ax=ax, fraction=0.03, pad=0.05, shrink=0.7)
    cb.set_label("Loss rate of resolved launches (%)")
    cb.ax.axhline(100 * base, color="#0072B2", linewidth=2.2)
    for lab, n in (("1,000", 1000), ("100", 100)):
        if n <= vol:
            ax.scatter([], [], s=area(n), facecolor="white", edgecolor=INK, label=f"{lab} launches")
    ax.scatter([], [], s=60, facecolor="white", edgecolor=INK, hatch="//////", label="under 30 resolved")
    ax.plot([], [], color="#4a90c2", linewidth=3, alpha=0.6, label="launches claiming both (>= 5)")
    ax.plot([], [], color="#777777", linestyle=(0, (3, 2)), label="subcategory of")
    ax.plot([], [], color="#0072B2", linewidth=2.2, label=f"loss rate of all launches, {100 * base:.1f}% (line on colour bar)")
    ax.legend(loc="lower left", bbox_to_anchor=(-0.02, -0.08), fontsize=7, labelspacing=1.1, borderpad=0.2,
              handletextpad=1.6, ncol=1, scatterpoints=1)
    ax.set_title(f"What each declared narrative is worth: Base launches by the category their name claims "
                 f"({tag})", fontsize=9)
    ax.text(1.0, -0.08, f"n = {n_all:,} launches with a fetched name; {n_res:,} with an exact 6 h label." "\n"
            "Circle = category, square = subcategory; area = launches; shade = loss rate." "\n"
            "A category is a self-label in the name or symbol, not a verified property.",
            transform=ax.transAxes, fontsize=6.8, color="#555555", ha="right", va="top")
    ax.set_xlim(-2.55, 2.55)
    ax.set_ylim(-2.3, 2.3)
    ax.set_aspect("equal")
    ax.set_axis_off()
    save(fig, f"category_graph_{tag.replace(' ', '_')}")


def daily_share(rows: list[dict], cats: list[str]) -> tuple[list, dict, list]:
    """7-day rolling share of launches claiming each category, by UTC day."""
    by_day = defaultdict(list)
    for r in rows:
        by_day[r["launch"].date()].append(r)
    days = sorted(by_day)
    n = np.array([len(by_day[d]) for d in days], float)
    out = {}
    for c in cats:
        k = np.array([sum(c in r["cats"] for r in by_day[d]) for d in days], float)
        kk, nn = np.convolve(k, np.ones(7), "valid"), np.convolve(n, np.ones(7), "valid")
        out[c] = (100 * kk / nn).tolist()
    return days[6:], out, n.tolist()


def hype_figure(rows: list[dict], cats: list[str], tag: str) -> dict:
    days, share, n = daily_share(rows, cats)
    cats = [c for c in cats if max(share[c]) > 0]
    ncol = 4
    nrow = math.ceil(len(cats) / ncol)
    fig, axes = plt.subplots(nrow, ncol, figsize=(7.4, 1.35 * nrow + 0.5), sharex=True)
    axes = axes.ravel()
    x = np.arange(len(days))
    for ax, c in zip(axes, cats):
        y = share[c]
        ax.fill_between(x, y, color="#c8c8c8", linewidth=0)
        ax.plot(x, y, color=INK, linewidth=1.1)
        ax.set_title(c, fontsize=7.8, pad=2)
        ax.grid(True, color="#e5e5e5", linewidth=0.5)
        ax.set_ylim(0, max(y) * 1.2)
        ax.tick_params(labelsize=6.5)
    for ax in axes[len(cats):]:
        ax.set_axis_off()
    ticks = [i for i, d in enumerate(days) if d.weekday() == 0][::2]
    for ax in axes[max(0, len(cats) - ncol):len(cats)]:
        ax.set_xticks(ticks, [days[i].strftime("%d %b") for i in ticks])
        ax.tick_params(axis="x", labelbottom=True)
    for ax in axes[::ncol]:
        ax.set_ylabel("% of launches", fontsize=6.8)
    fig.suptitle(f"Hype: share of launches whose name claims each narrative, 7-day rolling ({tag})" "\n"
                 f"n = {len(rows):,} launches, {days[0] - timedelta(days=6):%d %b} to "
                 f"{days[-1]:%d %b %Y} (UTC); y-axes differ by panel", fontsize=8.2)
    fig.tight_layout(rect=(0, 0.045, 1, 1))
    fig.text(0.01, 0.008,
             f"Built from resolved launches only (exact 6 h label), plotted {days[0]:%d %b} to {days[-1]:%d %b %Y}: "
             "weeks with heavier resolver coverage carry more weight." "\n"
             "Shares within a day are comparable; the absolute launch rate is not shown.",
             fontsize=6.8, color="#333333", va="bottom", style="italic")
    save(fig, f"category_hype_{tag.replace(' ', '_')}")
    return {"days": [d.isoformat() for d in days], "share_pct_7d": {c: [round(v, 3) for v in share[c]] for c in cats}}


def main() -> None:
    rows, meta = load_rows()
    doc, _ = load()
    cats = list(doc["categories"])
    res = [r for r in rows if r["y"] is not None]
    out: dict = {"generated_at": datetime.now(timezone.utc).isoformat(), "taxonomy": doc["version"],
                 "taxonomy_written_at": doc["written_at"], "fetch": meta, "launches_with_name": len(rows),
                 "resolved_with_name": len(res)}
    for tag, sel in (("all", rows), ("template_free", [r for r in rows if not r["template"]])):
        rs = [r for r in sel if r["y"] is not None]
        k = sum(r["y"] for r in rs)
        cov = sum(1 for r in rs if r["cats"]) / len(rs)
        cov_ng = sum(1 for r in rs if set(r["cats"]) - GENERIC) / len(rs)
        out[tag] = {
            "resolved": len(rs), "losses": k, "base_rate": round(k / len(rs), 4),
            "coverage_resolved": round(cov, 4), "coverage_resolved_without_generic": round(cov_ng, 4),
            "unclassified": {"resolved": sum(1 for r in rs if not r["cats"]),
                             "loss_rate": round(sum(r["y"] for r in rs if not r["cats"]) /
                                                max(1, sum(1 for r in rs if not r["cats"])), 4)},
            "invisible_chars": table([dict(r, flag=["invisible"] if r["invisible"] else []) for r in sel], "flag"),
            "categories": table(sel, "cats"), "subcategories": table(sel, "subs"),
            "cooccurrence": cooccur(sel, cats), "hype_weekly": hype(sel, cats)}
        priors, leak = asof_prior(sel, cats)
        last = {}
        for (tok, c), p in priors.items():
            if c not in last or p["t"] > last[c]["t"]:
                last[c] = p
        out[tag]["asof_prior"] = {"K": K, "leakage_test": leak,
                                  "at_latest_launch": {c: {"t": p["t"].isoformat(), "members_resolved_before": p["n"],
                                                           "losses": p["losses"], "prior": round(p["prior"], 4),
                                                           "global_base_before": round(p["base"], 4)}
                                                       for c, p in last.items()}}
        graph_figure(out[tag]["categories"], out[tag]["subcategories"], out[tag]["cooccurrence"],
                     k / len(rs), len(rs), len(sel), tag.replace("_", " "))
        out[tag]["hype_daily_7d"] = hype_figure(sel, cats, tag.replace("_", " "))
    OUT.write_text(json.dumps(out, indent=1, default=str), encoding="utf8")
    for tag in ("all", "template_free"):
        o = out[tag]
        print(tag, {k: o[k] for k in ("resolved", "losses", "base_rate", "coverage_resolved",
                                      "coverage_resolved_without_generic", "unclassified")})
        for c, v in o["categories"].items():
            print(f"  {c:28s} n={v['launches']:5d} res={v['resolved']:5d} loss={v['loss_rate']} {v['loss_rate_ci']}")
        print("  leak:", o["asof_prior"]["leakage_test"]["mismatches"], "of", o["asof_prior"]["leakage_test"]["checked"])


if __name__ == "__main__":
    main()
