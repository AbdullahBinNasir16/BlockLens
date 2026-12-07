"""BlockLens house style for presentation figures. Every figure imports this;
no figure sets its own colours or fonts.

Rules (from the brief):
- Risk is diverging around the relevant base rate: green below, grey at it,
  red above. The base rate is printed on the figure and marked on the scale.
- Magnitude (counts, volumes) is one hue.
- Categorical series: at most five, distinguishable in greyscale, and always
  paired with a hatch or a direct label so colour is never the only cue.
- One sans for words, one mono (tabular) for every number.
- 16:9 canvas, sized so nothing is under about 11 pt on a 1920x1080 slide.
- Every figure: a finding as the title, n and date range as the subtitle,
  axis units, and a source note.
- Output: SVG, PDF, PNG at 200 dpi, and a greyscale PNG proof.
"""
from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.colors import LinearSegmentedColormap, TwoSlopeNorm  # noqa: E402
from PIL import Image  # noqa: E402

ROOT = Path(__file__).resolve().parent
FIG = ROOT / "figures"
GREY = FIG / "greyscale"

# ---- type ------------------------------------------------------------------
SANS = ["Segoe UI", "DejaVu Sans"]
MONO = ["Consolas", "DejaVu Sans Mono"]
W, H = 13.333, 7.5            # 16:9 inches; at full-slide width 1 pt here = 1 pt on the slide
T_TITLE, T_SUB, T_BODY, T_SMALL = 24, 16, 15, 13   # T_SMALL is the floor

# ---- colour ----------------------------------------------------------------
INK = "#1d1d1f"
MUTED = "#5f6368"
RULE = "#d0d0d0"
PAPER = "#ffffff"
GOOD = "#1b7837"              # below the base rate
NEUTRAL = "#bdbdbd"           # at the base rate
BAD = "#b2182b"               # above the base rate
MAG = "#2c5d8f"               # magnitude: the one hue for counts
MAG_LIGHT = "#a9c3dd"
# categorical, ordered dark to light so greyscale keeps them apart; each has a hatch
CAT = ["#1d1d1f", "#2c5d8f", "#d08c2e", "#8fb3d4", "#e6e6e6"]
HATCH = ["", "//", "..", "xx", "\\\\"]
ACCENT = "#b2182b"            # reference lines (decision point, label horizon)

RISK_CMAP = LinearSegmentedColormap.from_list("risk", [GOOD, "#a6d96a", NEUTRAL, "#f4a582", BAD])


def risk_norm(base: float, lo: float = 0.0, hi: float = 1.0) -> TwoSlopeNorm:
    """Diverging normalisation centred on the base rate."""
    return TwoSlopeNorm(vcenter=base, vmin=lo, vmax=hi)


def risk_colour(value: float, base: float, lo: float = 0.0, hi: float = 1.0):
    return RISK_CMAP(risk_norm(base, lo, hi)(value))


plt.rcParams.update({
    "font.family": "sans-serif", "font.sans-serif": SANS, "font.size": T_BODY,
    "axes.titlesize": T_SUB, "axes.labelsize": T_BODY, "axes.edgecolor": MUTED, "axes.labelcolor": INK,
    "axes.spines.top": False, "axes.spines.right": False, "axes.linewidth": 1.0,
    "axes.grid": True, "grid.color": "#ececec", "grid.linewidth": 0.8,
    "xtick.labelsize": T_SMALL + 1, "ytick.labelsize": T_SMALL + 1, "xtick.color": INK, "ytick.color": INK,
    "legend.fontsize": T_SMALL + 1, "legend.frameon": False,
    "figure.facecolor": PAPER, "savefig.facecolor": PAPER, "svg.fonttype": "none", "pdf.fonttype": 42,
    "hatch.linewidth": 1.2,          # hatch takes each artist's edge colour
})


def mono_ticks(ax) -> None:
    """Numbers on axes in the mono face."""
    for lab in ax.get_xticklabels() + ax.get_yticklabels():
        lab.set_fontfamily(MONO)


def num(ax_or_fig, x, y, s, size=T_BODY, **kw):
    """Place a number (or a short label that is mostly a number) in mono."""
    kw.setdefault("color", INK)
    return ax_or_fig.text(x, y, s, fontfamily=MONO, fontsize=size, **kw)


def fmt(n: float, d: int = 0) -> str:
    return f"{n:,.{d}f}"


def canvas(w: float = W, h: float = H, top: float = 0.80, bottom: float = 0.12, left: float = 0.07,
           right: float = 0.97, **subplot_kw):
    fig = plt.figure(figsize=(w, h))
    fig.subplots_adjust(top=top, bottom=bottom, left=left, right=right, **subplot_kw)
    return fig


def frame(fig, title: str, subtitle: str, source: str) -> None:
    """Finding as title, n and date range as subtitle, source note at the foot."""
    fig.text(0.04, 0.955, title, fontsize=T_TITLE, fontweight="bold", color=INK, va="top")
    fig.text(0.04, 0.885, subtitle, fontsize=T_SUB, color=MUTED, va="top")
    fig.text(0.04, 0.025, f"Source: {source}", fontsize=T_SMALL, color=MUTED, va="bottom")


def save(fig, name: str) -> list[Path]:
    FIG.mkdir(parents=True, exist_ok=True)
    GREY.mkdir(parents=True, exist_ok=True)
    out = []
    for ext in ("svg", "pdf"):
        p = FIG / f"{name}.{ext}"
        fig.savefig(p)
        out.append(p)
    png = FIG / f"{name}.png"
    fig.savefig(png, dpi=200)
    Image.open(png).convert("L").save(GREY / f"{name}.png")
    plt.close(fig)
    return out + [png, GREY / f"{name}.png"]
