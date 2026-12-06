"""Category landscape: classifier validation on 150 launches.

    python -m scripts.category_validate sample   # -> reports/category_validation_sample.csv (name, symbol only)
    python -m scripts.category_validate score    # reads reports/category_validation_labels.csv

The sample is drawn with `SEEDS.phase12` from resolved launches with a fetched
name. The labeller sees name and symbol only, never the classifier's output,
and assigns top-level categories from the taxonomy's category list (or none),
judging what the name *claims*. Agreement is exact equality of the top-level
category sets; per-category precision and recall are reported beside it.
"""
from __future__ import annotations

import csv
import json
import random
import sys
from pathlib import Path

from sqlalchemy import text

from blocklens.category.classify import classify, load
from blocklens.config import SEEDS
from blocklens.store.db import session_factory

ROOT = Path(__file__).resolve().parents[1]
SAMPLE = ROOT / "reports" / "category_validation_sample.csv"
LABELS = ROOT / "reports" / "category_validation_labels.csv"
OUT = ROOT / "reports" / "category_validation.json"
N = 150


def sample() -> None:
    with session_factory()() as s:
        rows = s.execute(text("""select m.token_address, m.name, m.symbol from token_metadata m
            join live_prediction p using (chain, token_address) where p.buyer_loss is not null
            order by m.token_address""")).all()
    pick = random.Random(SEEDS.phase12).sample(rows, N)
    with SAMPLE.open("w", newline="", encoding="utf8") as f:
        w = csv.writer(f)
        w.writerow(["i", "token", "name", "symbol"])
        for i, (t, n, y) in enumerate(pick):
            w.writerow([i, t, n, y])
    print(f"{N} rows -> {SAMPLE}")


def score() -> None:
    doc, _ = load()
    cats = list(doc["categories"])
    with LABELS.open(encoding="utf8") as f:
        lab = list(csv.DictReader(f))
    agree, tp, fp, fn = 0, {c: 0 for c in cats}, {c: 0 for c in cats}, {c: 0 for c in cats}
    any_agree, rows = 0, []
    for r in lab:
        human = set(x.strip() for x in r["labels"].split(";") if x.strip())
        assert human <= set(cats), human - set(cats)
        auto = set(classify(r["name"], r["symbol"])["categories"])
        agree += human == auto
        any_agree += bool(human) == bool(auto)
        for c in cats:
            tp[c] += c in human and c in auto
            fp[c] += c not in human and c in auto
            fn[c] += c in human and c not in auto
        if human != auto:
            rows.append({"name": r["name"], "symbol": r["symbol"], "labeller": sorted(human), "classifier": sorted(auto)})
    n = len(lab)
    out = {"n": n, "exact_set_agreement": round(agree / n, 3),
           "any_category_agreement": round(any_agree / n, 3),
           "per_category": {c: {"tp": tp[c], "fp": fp[c], "fn": fn[c]} for c in cats if tp[c] + fp[c] + fn[c]},
           "disagreements": rows,
           "labeller": "Claude (the coding assistant), blind to the classifier output; not a human annotator"}
    OUT.write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf8")
    print(json.dumps({k: v for k, v in out.items() if k != "disagreements"}, indent=1))
    print(len(rows), "disagreements")


if __name__ == "__main__":
    {"sample": sample, "score": score}[sys.argv[1]]()
