"""Verdicts on stated claims, by fixed rules (DECISIONS.md, 2026-12-04).

No model is involved here. Each verdict names the rule that produced it and
the measured figure it was compared with, so a reader can redo it by hand.
A missing measurement is `cannot_check`, never a guess.
"""
from __future__ import annotations

from typing import Any

from .extract import Claim

# Addresses that hold LP tokens nobody can withdraw.
BURN = {"0x0000000000000000000000000000000000000000",
        "0x000000000000000000000000000000000000dead",
        "0xdead000000000000000042069420694206942069"}

SUPPLY_TOLERANCE = 0.01        # relative
TAX_TOLERANCE_PTS = 0.5        # percentage points
LOCK_TOLERANCE_PTS = 5.0       # percentage points
LOCK_DEFAULT_PCT = 95.0        # "liquidity is locked", no percent given


def _num(v: Any) -> float | None:
    if v in (None, ""):
        return None
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    return f if f == f and abs(f) != float("inf") else None


def _flag(v: Any) -> bool | None:
    return True if str(v) == "1" else False if str(v) == "0" else None


def facts(record: dict | None) -> dict:
    """The figures the rules use, from one GoPlus token_security record."""
    r = record or {}
    buy, sell = _num(r.get("buy_tax")), _num(r.get("sell_tax"))
    lp = r.get("lp_holders") if isinstance(r.get("lp_holders"), list) else []
    locked = None
    if lp:
        locked = 100.0 * sum(_num(h.get("percent")) or 0.0 for h in lp
                             if _flag(h.get("is_locked")) or str(h.get("address", "")).lower() in BURN)
        locked = min(100.0, locked)
    owner = r.get("owner_address")
    return {
        "total_supply": _num(r.get("total_supply")),
        "buy_tax_pct": None if buy is None else buy * 100,
        "sell_tax_pct": None if sell is None else sell * 100,
        "lp_locked_pct": locked,
        # "" is GoPlus for "unknown", not for "no owner"
        "owner": str(owner).lower() if owner not in (None, "") else None,
        "can_take_back": _flag(r.get("can_take_back_ownership")),
        "mintable": _flag(r.get("is_mintable")),
    }


def _fmt_n(x: float) -> str:
    return f"{x:,.0f}" if abs(x) >= 1000 else f"{x:g}"


def judge(c: Claim, f: dict) -> dict:
    """{verdict, measured, rule} for one claim."""
    def out(verdict: str, measured: str | None, rule: str) -> dict:
        return {"verdict": verdict, "measured": measured, "rule": rule}

    if c.kind == "total_supply":
        m = f.get("total_supply")
        rule = "matches within 1% of GoPlus total supply"
        if m is None or c.stated is None or m <= 0:
            return out("cannot_check", None if m is None else _fmt_n(m), rule)
        ok = abs(c.stated - m) / m <= SUPPLY_TOLERANCE
        return out("matches" if ok else "contradicts", f"{_fmt_n(m)} tokens", rule)

    if c.kind in ("buy_tax", "sell_tax"):
        m = f.get(f"{c.kind}_pct")
        side = c.kind.split("_")[0]
        rule = f"matches within 0.5 points of GoPlus {side} tax"
        if m is None or c.stated is None:
            return out("cannot_check", None if m is None else f"{m:g}%", rule)
        ok = abs(c.stated - m) <= TAX_TOLERANCE_PTS
        return out("matches" if ok else "contradicts", f"{m:.4g}%", rule)

    if c.kind == "liquidity_locked":
        m = f.get("lp_locked_pct")
        need = LOCK_DEFAULT_PCT if c.stated is None else max(0.0, c.stated - LOCK_TOLERANCE_PTS)
        rule = (f"matches when at least {need:g}% of LP tokens are locked or burned"
                + (" (no percent stated)" if c.stated is None else ""))
        if m is None:
            return out("cannot_check", None, rule + "; GoPlus lists no LP holders")
        return out("matches" if m >= need else "contradicts", f"{m:.1f}% locked or burned", rule)

    if c.kind == "ownership_renounced":
        owner, back = f.get("owner"), f.get("can_take_back")
        rule = "matches when the owner is the zero or dead address and ownership cannot be taken back"
        if back:
            return out("contradicts", "ownership can be taken back", rule)
        if owner is None:
            return out("cannot_check", None, rule + "; GoPlus does not know the owner")
        if owner in BURN:
            return out("matches" if back is False else "cannot_check",
                       "owner renounced" + ("" if back is False else "; take-back unknown"), rule)
        return out("contradicts", f"owner {owner[:6]}…{owner[-4:]}", rule)

    if c.kind == "no_mint":
        m = f.get("mintable")
        rule = "matches when GoPlus reports the token is not mintable"
        if m is None:
            return out("cannot_check", None, rule)
        return out("contradicts" if m else "matches", "mintable" if m else "not mintable", rule)

    return out("cannot_check", None, "no rule for this kind of claim")
