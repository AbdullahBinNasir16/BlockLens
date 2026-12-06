"""Category landscape: the disguise figure (hidden characters in names and symbols).

    python -m scripts.category_disguise_figure   # -> reports/figures/category_disguise.{pdf,svg,png}

Real examples from the resolved live record, each shown as a wallet displays
it, with the hidden characters marked, and that launch's 6-hour outcome. The
headline numbers are recomputed here from the same population as
`category_landscape` (resolved, timely, inside VALID_SQL). Lift is given
against the matching base rate: all resolved launches, because the 482 are
drawn from all launches, template included.
"""
from __future__ import annotations

import json
import unicodedata
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from sqlalchemy import text

from blocklens.category.classify import INVISIBLE
from blocklens.live import resolver as rv
from blocklens.store.db import session_factory
from scripts.category_landscape import FIG, load_rows, save, wilson
from scripts.phase11_posthoc import FAMILY_V2_SQL

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "reports" / "category_disguise.json"
# Bidirectional controls also hide or reorder text; they appear alongside the
# classifier's set in the non-template examples. Marked here, not used to count.
HIDDEN = set(" ​‌‍‎‏⁠﻿­؜‪‫‬‭‮"
             "⁦⁧⁨⁩⁮͏")
# (displayed symbol, template?) chosen to cover each frequent pattern, one non-loss template name,
# and the non-template patterns. Matching is on the raw symbol.
PICK = ["AO D F", "SOS F", "UDO F", "LU N C", "National Oil Trust Fun d",
        "U S O E", "‎‮TDSU", "X T O"]


def displayed(s: str) -> str:
    """What a reader sees: hidden characters render as nothing; a right-to-left override reverses what follows."""
    out = ""
    i = 0
    while i < len(s):
        ch = s[i]
        if ch == "‮":
            rest = "".join(c for c in s[i + 1:] if c not in HIDDEN)
            return out + rest[::-1]
        if ch not in HIDDEN:
            out += ch
        i += 1
    return out


def marked(s: str) -> str:
    return "".join("▮" if c in HIDDEN else c for c in s)


def codes(s: str) -> str:
    from collections import Counter
    c = Counter(f"U+{ord(ch):04X}" for ch in s if ch in HIDDEN)
    return ", ".join(f"{k}" + (f" ×{v}" if v > 1 else "") for k, v in c.items())


def clean(s: str) -> str:
    return "".join(c for c in s if ord(c) < 0x2600 or c in HIDDEN or c == "▮").strip()


def main() -> None:
    rows, _ = load_rows()
    res = [r for r in rows if r["y"] is not None]
    inv = [r for r in res if r["invisible"]]
    k = lambda sel: sum(r["y"] for r in sel)
    base_all = k(res) / len(res)
    base_tf = k([r for r in res if not r["template"]]) / sum(1 for r in res if not r["template"])
    tin = [r for r in inv if r["template"]]
    tout = [r for r in inv if not r["template"]]
    tvis = [r for r in res if r["template"] and not r["invisible"]]
    nums = {"resolved": len(res), "base_rate_all": round(base_all, 4), "base_rate_template_free": round(base_tf, 4),
            "invisible": {"n": len(inv), "losses": k(inv), "rate": round(k(inv) / len(inv), 4),
                          "ci": wilson(k(inv), len(inv)), "lift_vs_all": round(k(inv) / len(inv) / base_all, 1)},
            "invisible_template": {"n": len(tin), "losses": k(tin), "rate": round(k(tin) / len(tin), 4)},
            "invisible_not_template": {"n": len(tout), "losses": k(tout)},
            "template_without_invisible": {"n": len(tvis), "losses": k(tvis), "rate": round(k(tvis) / len(tvis), 4)},
            "template_share": round(len(tin) / len(inv), 3)}

    with session_factory()() as s:
        q = s.execute(text(f"""select m.name, m.symbol, p.buyer_loss, p.price_6h_vs_cutoff, coalesce({FAMILY_V2_SQL}, false)
            from token_metadata m join live_prediction p using (chain, token_address)
            where p.buyer_loss is not null and p.scored_at <= p.launch_ts + interval '6 hours' and {rv.VALID_SQL}
              and m.symbol = any(:s) order by p.launch_ts"""), {**rv.VALID_PARAMS, "s": PICK}).all()
        count = dict(s.execute(text(f"""select m.symbol, count(*) from token_metadata m
            join live_prediction p using (chain, token_address)
            where p.buyer_loss is not null and p.scored_at <= p.launch_ts + interval '6 hours' and {rv.VALID_SQL}
              and m.symbol = any(:s) group by 1"""), {**rv.VALID_PARAMS, "s": PICK}).all())
    ex = {}
    for name, sym, loss, ratio, fam in q:
        ex.setdefault(sym, (name, sym, loss, ratio, fam))
    examples = [ex[p] for p in PICK if p in ex]

    fig = plt.figure(figsize=(7.6, 6.9))
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_axis_off()
    ax.text(0.03, 0.965, "The dominant scam operation hides characters in its token names",
            fontsize=12, fontweight="bold", va="top")
    ax.text(0.03, 0.915,
            f"{nums['invisible']['n']} resolved launches carry hidden characters: "
            f"{100 * nums['invisible']['rate']:.1f}% lost buyers half their money within 6 h "
            f"[95% CI {100 * nums['invisible']['ci'][0]:.1f} to {100 * nums['invisible']['ci'][1]:.1f}]",
            fontsize=9.2, va="top")
    ax.text(0.03, 0.878,
            f"against {100 * base_all:.1f}% for all {len(res):,} resolved launches: "
            f"{nums['invisible']['lift_vs_all']}× the base rate.",
            fontsize=9.2, va="top")
    # the honest centre of the finding, prominent: a marker of the operation, not an independent risk signal
    ax.text(0.03, 0.835,
            "A marker of the operation, not an independent risk signal",
            fontsize=10.5, fontweight="bold", va="top")
    ax.text(0.03, 0.800,
            f"Inside the template, disguised names lose {100 * nums['invisible_template']['rate']:.1f}% "
            f"(n = {len(tin)}) against {100 * nums['template_without_invisible']['rate']:.1f}% for its undisguised "
            f"names (n = {len(tvis):,}).",
            fontsize=9.2, va="top", fontweight="bold")
    ax.text(0.03, 0.765,
            "What it is evidence of is deliberate evasion: characters a reader cannot see, inserted to get "
            "past name filters.",
            fontsize=8.6, va="top")
    ax.text(0.03, 0.728,
            f"{100 * nums['template_share']:.0f}% of the {len(inv)} ({len(tin)}) are the template family: the claim "
            f"is that the dominant operation disguises its names,\nnot that scammers in general do. Only "
            f"{len(tout)} sit outside the template ({k(tout)} loss): too few to generalise from.",
            fontsize=7.9, va="top", linespacing=1.35,
            bbox=dict(boxstyle="round,pad=0.4", fc="#f2f2f2", ec="#222222", lw=0.8))

    cols = [0.03, 0.31, 0.56, 0.72, 0.81]
    y0 = 0.625
    heads = ["Symbol as a wallet shows it", "Same string\n(▮ = hidden character)", "Hidden characters",
             "Launches\nwith it", "Outcome at 6 h\n(one launch)"]
    for x, h in zip(cols, heads):
        ax.text(x, y0, h, fontsize=7.6, fontweight="bold", va="bottom")
    ax.plot([0.03, 0.97], [y0 - 0.008, y0 - 0.008], color="#222222", lw=0.8)
    dy = 0.066
    for i, (name, sym, loss, ratio, fam) in enumerate(examples):
        y = y0 - 0.04 - i * dy
        if i == 6:
            ax.plot([0.03, 0.97], [y + 0.034, y + 0.034], color="#222222", lw=0.6, linestyle=(0, (4, 2)))
            ax.text(0.97, y + 0.040, "outside the template", fontsize=6.8, ha="right", va="bottom", style="italic")
        nm = clean(name)
        ax.text(cols[0], y, clean(displayed(sym)), fontsize=9, family="DejaVu Sans Mono", va="center")
        ax.text(cols[0], y - 0.022, f"name: {nm[:26]}", fontsize=6.4, color="#555555", va="center")
        ax.text(cols[1], y, clean(marked(sym)), fontsize=9, family="DejaVu Sans Mono", va="center")
        ax.text(cols[2], y, codes(sym), fontsize=6.6, va="center")
        ax.text(cols[3], y, f"{count.get(sym, 0)}", fontsize=8.5, va="center")
        if ratio is None:
            out = "unpriced"
        elif loss:
            pct = 100 * ratio
            out = ("LOSS: price under 0.01%" if pct < 0.01 else
                   f"LOSS: price at {pct:.2f}%" if pct < 1 else f"LOSS: price at {pct:.0f}%") + "\nof the minute-5 price"
        elif abs(ratio - 1) < 0.01:
            out = "no loss: no trading\n(price unchanged)"
        else:
            out = f"no loss: price ×{ratio:.3g}"
        ax.text(cols[4], y, out, fontsize=7.2, va="center", fontweight="bold" if loss else "normal")
    yb = y0 - 0.04 - len(examples) * dy + 0.01
    ax.plot([0.03, 0.97], [yb, yb], color="#222222", lw=0.8)
    ax.text(0.03, yb - 0.02,
            f"n = {len(res):,} resolved Base launches scored live, 26 Oct to 25 Nov 2026 (exact 6 h labels; loss = price at 6 h "
            f"at most half the minute-5 price).\nCounted: U+200A to U+200F, U+2060, U+FEFF, U+00AD (the classifier's set); "
            f"bidirectional controls such as U+202E are also marked.\n"
            f"Evasion: a right-to-left override (U+202E) makes the stored bytes 'TDSU' display as 'USDT', "
            f"so a filter reading the bytes never sees 'USDT'.\n"
            f"Template family: v4 pools seeded with exactly 2.0e27 tokens (registered 2026-12-06). "
            f"Emoji in names are omitted from this figure. Sources: reports/category_disguise.json.",
            fontsize=6.4, color="#555555", va="top", linespacing=1.4)
    save(fig, "category_disguise")
    OUT.write_text(json.dumps({"numbers": nums, "examples": [
        {"name": n, "symbol": s, "symbol_codepoints": [f"U+{ord(c):04X}" for c in s], "buyer_loss": l,
         "price_6h_vs_cutoff": r, "template": f, "launches_with_symbol": count.get(s, 0)}
        for n, s, l, r, f in examples]}, indent=1, ensure_ascii=False), encoding="utf8")
    print(json.dumps(nums, indent=1))


if __name__ == "__main__":
    main()
