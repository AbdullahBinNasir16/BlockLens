"""Category landscape, item 2: the hype series on the full logged record.

    python -m scripts.category_hype_full   # -> reports/category_hype_full.json, figures

The resolved-only hype series (`category_landscape`) weighs each day by how
much of it the resolver covered. This one uses every logged launch with a
fetched name, scored or not, across the whole logged period, so it does not
depend on resolver coverage.

**The template on unscored launches.** The template definition
(`FAMILY_V2_SQL`) needs the minute-5 reserve, which only scored launches
have. For the full record a measured proxy is used: a launch whose exact
(name, symbol), with invisible characters removed, matches the name of a
launch flagged as template among scored launches.
- Its precision is measured on scored launches: of the scored launches
  carrying a template name, the share that are template.
- Its recall is measured the same way: of the scored template launches,
  the share caught by name.
Both are reported, and the RWA test is given with the proxy stated.

**The RWA test** (the strongest claim in the resolved-only panel): is the
apparent RWA wave one operation? It compares RWA's share of all launches with
RWA's share once template-named launches are removed, per day, 7-day rolling.
"""
from __future__ import annotations

import json
import math
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np
from sqlalchemy import text

from blocklens.category.classify import INVISIBLE, classify, load
from blocklens.store.db import session_factory
from scripts.category_landscape import INK, plt, save
from scripts.phase11_posthoc import FAMILY_V2_SQL

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "reports" / "category_hype_full.json"


def key(name, sym) -> tuple[str, str]:
    return (INVISIBLE.sub("", name or "").strip().lower(), INVISIBLE.sub("", sym or "").strip().lower())


def load_all() -> tuple[list[dict], dict]:
    with session_factory()() as s:
        q = s.execute(text(f"""
            select p.token_address, p.launch_ts, p.status, m.name, m.symbol,
                   case when p.status = 'scored' then coalesce({FAMILY_V2_SQL}, false) end
            from live_prediction p join token_metadata m using (chain, token_address)
            where p.chain = 'base' order by p.launch_ts""")).all()
        meta = {"logged": s.execute(text("select count(*) from live_prediction where chain='base'")).scalar(),
                "with_name": len(q),
                "fetch_status": dict(s.execute(text("select status, count(*) from token_metadata group by 1")).all())}
    rows = []
    for tok, lt, st, n, y, fam in q:
        c = classify(n, y)
        rows.append({"token": tok, "launch": lt, "scored": st == "scored", "template": fam, "key": key(n, y),
                     "cats": c["categories"], "subs": c["subcategories"]})
    return rows, meta


def rolling(rows: list[dict], pred) -> tuple[list, list, list]:
    by_day = defaultdict(lambda: [0, 0])
    for r in rows:
        d = r["launch"].astimezone(timezone.utc).date()
        by_day[d][1] += 1
        by_day[d][0] += bool(pred(r))
    days = sorted(by_day)
    k = np.convolve([by_day[d][0] for d in days], np.ones(7), "valid")
    n = np.convolve([by_day[d][1] for d in days], np.ones(7), "valid")
    return days[6:], (100 * k / n).tolist(), n.tolist()


def main() -> None:
    rows, meta = load_all()
    doc, _ = load()
    cats = list(doc["categories"])
    scored = [r for r in rows if r["scored"]]
    tnames = {r["key"] for r in scored if r["template"] and r["key"] != ("", "")}
    named = [r for r in scored if r["key"] in tnames]
    prec = sum(1 for r in named if r["template"]) / max(1, len(named))
    tmpl = [r for r in scored if r["template"]]
    rec = sum(1 for r in tmpl if r["key"] in tnames) / max(1, len(tmpl))
    for r in rows:
        r["tname"] = r["key"] in tnames
    out: dict = {"generated_at": datetime.now(timezone.utc).isoformat(), **meta,
                 "period": [rows[0]["launch"].isoformat(), rows[-1]["launch"].isoformat()],
                 "template_name_proxy": {"distinct_names": len(tnames), "scored_with_template_name": len(named),
                                         "precision_on_scored": round(prec, 3), "recall_on_scored": round(rec, 3),
                                         "launches_with_template_name_all": sum(r["tname"] for r in rows)}}

    # all categories, full record
    series = {}
    for c in cats:
        days, sh, n = rolling(rows, lambda r, c=c: c in r["cats"])
        series[c] = sh
    out["share_pct_7d_all"] = {"days": [d.isoformat() for d in days], **{c: [round(v, 3) for v in series[c]] for c in cats}}
    nontn = [r for r in rows if not r["tname"]]
    series_nt = {}
    for c in cats:
        d2, sh, _ = rolling(nontn, lambda r, c=c: c in r["cats"])
        series_nt[c] = sh
    out["share_pct_7d_without_template_names"] = {c: [round(v, 3) for v in series_nt[c]] for c in cats}

    # the RWA test
    _, rwa_all, nall = rolling(rows, lambda r: "RWA" in r["cats"])
    _, rwa_nt, _ = rolling(nontn, lambda r: "RWA" in r["cats"])
    _, oil_all, _ = rolling(rows, lambda r: "RWA/Oil and state funds" in r["subs"])
    _, oil_nt, _ = rolling(nontn, lambda r: "RWA/Oil and state funds" in r["subs"])
    _, tn_share, _ = rolling(rows, lambda r: r["tname"])
    rwa_rows = [r for r in rows if "RWA" in r["cats"]]
    out["rwa_test"] = {
        "rwa_share_all": {"first": round(rwa_all[0], 1), "last": round(rwa_all[-1], 1),
                          "min": round(min(rwa_all), 1), "max": round(max(rwa_all), 1)},
        "rwa_share_without_template_names": {"first": round(rwa_nt[0], 1), "last": round(rwa_nt[-1], 1),
                                             "min": round(min(rwa_nt), 1), "max": round(max(rwa_nt), 1)},
        "oil_funds_share_all": {"first": round(oil_all[0], 1), "last": round(oil_all[-1], 1), "max": round(max(oil_all), 1)},
        "oil_funds_share_without_template_names": {"first": round(oil_nt[0], 1), "last": round(oil_nt[-1], 1),
                                                   "max": round(max(oil_nt), 1)},
        "template_name_share_all": {"first": round(tn_share[0], 1), "last": round(tn_share[-1], 1),
                                    "max": round(max(tn_share), 1)},
        "rwa_launches": len(rwa_rows), "rwa_launches_with_template_name": sum(r["tname"] for r in rwa_rows),
        "days": [d.isoformat() for d in days]}

    # figure 1: small multiples, full record
    shown = [c for c in cats if max(series[c]) > 0]
    ncol, nrow = 4, math.ceil(len(shown) / 4)
    fig, axes = plt.subplots(nrow, ncol, figsize=(7.4, 1.35 * nrow + 0.75), sharex=True)
    axes = axes.ravel()
    x = np.arange(len(days))
    for ax, c in zip(axes, shown):
        ax.fill_between(x, series[c], color="#c8c8c8", linewidth=0)
        ax.plot(x, series[c], color=INK, linewidth=1.1)
        ax.plot(x, series_nt[c], color="#0072B2", linewidth=1.0, linestyle=(0, (4, 2)))
        ax.set_title(c, fontsize=7.8, pad=2)
        ax.grid(True, color="#e5e5e5", linewidth=0.5)
        ax.set_ylim(0, max(series[c] + series_nt[c]) * 1.2)
        ax.tick_params(labelsize=6.5)
    for ax in axes[len(shown):]:
        ax.set_axis_off()
    ticks = [i for i, d in enumerate(days) if d.weekday() == 0][::2]
    for ax in axes[max(0, len(shown) - ncol):len(shown)]:
        ax.set_xticks(ticks, [days[i].strftime("%d %b") for i in ticks])
        ax.tick_params(axis="x", labelbottom=True)
    for ax in axes[::ncol]:
        ax.set_ylabel("% of launches", fontsize=6.8)
    axes[0].plot([], [], color=INK, label="all launches")
    axes[0].plot([], [], color="#0072B2", linestyle=(0, (4, 2)), label="template names removed")
    fig.legend(loc="lower right", fontsize=7.4, ncol=1, bbox_to_anchor=(0.97, 0.12), frameon=False)
    fig.suptitle(f"Hype on the full record: share of launches whose name claims each narrative, 7-day rolling\n"
                 f"n = {len(rows):,} logged launches with a fetched name, "
                 f"{days[0] - timedelta(days=6):%d %b} to {days[-1]:%d %b %Y} (UTC); y-axes differ by panel",
                 fontsize=8.2, x=0.01, ha="left")
    fig.tight_layout(rect=(0, 0.06, 1, 0.93))
    fig.text(0.01, 0.008,
             "Built from every logged launch, scored or not: does not depend on resolver coverage. "
             f"Template names: exact name and symbol of a template launch;" "\n"
             f"on scored launches they are {100 * prec:.0f}% template (precision) and catch {100 * rec:.0f}% "
             "of template launches (recall). Resolved-only version: category_hype_all.",
             fontsize=6.6, color="#333333", va="bottom", style="italic")
    save(fig, "category_hype_full_record")

    # figure 2: the RWA test
    fig, ax = plt.subplots(figsize=(7.0, 3.3))
    ax.plot(x, rwa_all, color=INK, linewidth=1.8, label="RWA, all launches")
    ax.plot(x, rwa_nt, color="#0072B2", linewidth=1.8, linestyle=(0, (5, 2)), label="RWA, template names removed")
    ax.plot(x, tn_share, color="#D55E00", linewidth=1.2, linestyle=":", label="template-named launches (any category)")
    ax.set_xticks(ticks, [days[i].strftime("%d %b") for i in ticks])
    ax.set_ylabel("% of logged launches, 7-day rolling")
    ax.set_ylim(0, max(rwa_all + tn_share) * 1.15)
    ax.grid(True, color="#e5e5e5", linewidth=0.6)
    ax.legend(fontsize=7.4, loc="upper left")
    ax.set_title(f"Is the RWA wave one operation? Full record, n = {len(rows):,} launches", fontsize=9)
    fig.text(0.01, -0.06,
             f"Template names: {100 * prec:.0f}% precision, {100 * rec:.0f}% recall, measured on scored launches. "
             "Every logged launch counted, scored or not.",
             fontsize=6.8, color="#333333", style="italic")
    save(fig, "category_rwa_test_full_record")

    OUT.write_text(json.dumps(out, indent=1, default=str), encoding="utf8")
    print(json.dumps({k: v for k, v in out.items() if not k.startswith("share")}, indent=1, default=str)[:3000])


if __name__ == "__main__":
    main()
