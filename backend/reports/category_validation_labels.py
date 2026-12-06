# Blind labels for reports/category_validation_sample.csv, assigned by Claude
# (the coding assistant) from name and symbol only, before seeing the
# classifier's output for these rows. Judged by what the name claims, using the
# category definitions, not the keyword lists. Ambiguous names are labelled by
# the most natural reading; an unreadable ticker (e.g. "UODF") claims nothing.
LABELS = {
    0: "RWA", 1: "", 2: "Meme", 3: "Meme", 4: "AI", 5: "AI", 6: "", 7: "", 8: "", 9: "AI;Privacy",
    10: "", 11: "Meme", 12: "Meme", 13: "AI;Meme", 14: "", 15: "", 16: "", 17: "", 18: "Meme", 19: "",
    20: "", 21: "", 22: "Infra;Majors", 23: "AI", 24: "Majors", 25: "Meme", 26: "", 27: "Meme", 28: "", 29: "Meme",
    30: "Infra", 31: "", 32: "", 33: "Meme", 34: "AI", 35: "", 36: "AI", 37: "", 38: "", 39: "AI",
    40: "", 41: "Gaming", 42: "", 43: "RWA", 44: "", 45: "AI", 46: "", 47: "DeFi", 48: "Infra", 49: "Gaming",
    50: "Infra", 51: "RWA", 52: "RWA", 53: "Meme", 54: "Majors", 55: "Meme", 56: "AI", 57: "Meme", 58: "RWA", 59: "",
    60: "", 61: "", 62: "", 63: "Majors", 64: "Majors", 65: "", 66: "", 67: "", 68: "", 69: "Majors",
    70: "Majors", 71: "", 72: "RWA", 73: "Infra", 74: "", 75: "Meme", 76: "Meme", 77: "", 78: "Meme", 79: "Majors",
    80: "RWA", 81: "", 82: "RWA", 83: "Meme", 84: "", 85: "", 86: "AI", 87: "", 88: "", 89: "Infra",
    90: "Meme", 91: "", 92: "", 93: "Infra", 94: "Gaming", 95: "Meme", 96: "Self-declared test or rug",
    97: "Majors;Infra", 98: "Infra", 99: "Meme",
    100: "Quantum;Infra", 101: "", 102: "Majors", 103: "RWA", 104: "Gaming", 105: "", 106: "", 107: "Meme", 108: "RWA",
    109: "Majors", 110: "DeFi", 111: "", 112: "", 113: "Meme", 114: "", 115: "", 116: "RWA", 117: "RWA", 118: "",
    119: "Gaming;Infra", 120: "Meme", 121: "RWA", 122: "", 123: "AI", 124: "AI", 125: "", 126: "", 127: "", 128: "DeFi",
    129: "", 130: "Meme", 131: "DeFi", 132: "RWA", 133: "RWA", 134: "Privacy;Majors", 135: "Majors;DeFi", 136: "",
    137: "", 138: "Self-declared test or rug", 139: "", 140: "Meme", 141: "", 142: "Meme", 143: "", 144: "RWA",
    145: "", 146: "", 147: "RWA", 148: "Gaming", 149: "Meme",
}

if __name__ == "__main__":
    import csv
    from pathlib import Path
    here = Path(__file__).parent
    rows = list(csv.DictReader((here / "category_validation_sample.csv").open(encoding="utf8")))
    assert len(rows) == len(LABELS) == 150
    with (here / "category_validation_labels.csv").open("w", newline="", encoding="utf8") as f:
        w = csv.writer(f)
        w.writerow(["i", "token", "name", "symbol", "labels"])
        for r in rows:
            w.writerow([r["i"], r["token"], r["name"], r["symbol"], LABELS[int(r["i"])]])
