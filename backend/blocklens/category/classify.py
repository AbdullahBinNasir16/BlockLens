"""Declared-narrative classifier: name + symbol -> categories (multi-label).

A launch's name and symbol are a self label: what the deployer *claims* the
token is. The classifier reads only that claim. It never says what the token
is.

Matching rules (deliberately simple, so a reviewer can predict them):
- name and symbol are split on non-alphanumerics and camelCase boundaries,
  lower-cased; digits-only words are dropped;
- a `words` keyword matches a whole word only (`ai` matches "Sky AI", not
  "Said" or "Rain");
- a `prefix` keyword also matches the start of a word (`quantum` in
  "QuantumX", `doge` in "dogecat"); used only for keywords of 4+ letters,
  or where the data showed compounds;
- a `symbol_affix` keyword also matches the start or end of an all-caps
  symbol (`AI` in "AIXBT", "BASEAI");
- a subcategory implies its parent;
- invisible characters (zero-width and hair spaces, U+200A to U+200F,
  U+2060, U+FEFF) are removed before splitting. Their presence is reported
  separately as `invisible_chars`: a formatting signal, not a narrative;
- a word starting with "base" also contributes its remainder ("basecat" ->
  "cat"), a compound the data showed often.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

import yaml

TAXONOMY = Path(__file__).with_name("taxonomy_v1.yaml")


@dataclass
class Rule:
    category: str
    sub: str | None
    words: set[str] = field(default_factory=set)
    prefix: set[str] = field(default_factory=set)
    symbol_affix: set[str] = field(default_factory=set)


@lru_cache(maxsize=4)
def load(path: str = str(TAXONOMY)) -> tuple[dict, list[Rule]]:
    doc = yaml.safe_load(Path(path).read_text(encoding="utf8"))
    rules = []
    for cat, spec in doc["categories"].items():
        rules.append(Rule(cat, None, set(spec.get("words", [])), set(spec.get("prefix", [])),
                          set(spec.get("symbol_affix", []))))
        for sub, ss in (spec.get("subcategories") or {}).items():
            rules.append(Rule(cat, sub, set(ss.get("words", [])), set(ss.get("prefix", [])),
                              set(ss.get("symbol_affix", []))))
    return doc, rules


INVISIBLE = re.compile("[\u200a-\u200f\u2060\ufeff\u00ad]")


def words(s: str | None) -> list[str]:
    s = INVISIBLE.sub("", s or "")
    s = re.sub(r"([a-z])([A-Z])", r"\1 \2", s)
    out = [w for w in re.findall(r"[a-z0-9]+", s.lower()) if not w.isdigit()]
    return out + [w[4:] for w in out if w.startswith("base") and len(w) > 6]


def classify(name: str | None, symbol: str | None, path: str = str(TAXONOMY)) -> dict:
    """{'categories': sorted top-level, 'subcategories': sorted 'Cat/Sub', 'hits': keyword hits}."""
    _, rules = load(path)
    ws = set(words(name)) | set(words(symbol))
    sym = re.sub(r"[^A-Za-z0-9]", "", INVISIBLE.sub("", symbol or ""))
    caps = sym.lower() if sym.isupper() and len(sym) >= 3 else ""
    cats, subs, hits = set(), set(), set()
    for r in rules:
        hit = (ws & r.words) or {k for k in r.prefix if any(w.startswith(k) for w in ws)} \
            or {k for k in r.symbol_affix if caps and caps != k and (caps.startswith(k) or caps.endswith(k))}
        if hit:
            cats.add(r.category)
            if r.sub:
                subs.add(f"{r.category}/{r.sub}")
            hits |= set(hit)
    return {"categories": sorted(cats), "subcategories": sorted(subs), "hits": sorted(hits),
            "invisible_chars": bool(INVISIBLE.search((name or "") + (symbol or "")))}
