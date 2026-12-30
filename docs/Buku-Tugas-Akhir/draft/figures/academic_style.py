"""Shared IEEE Transactions / Nature / ASME editorial matplotlib styling.

Enforces clean journal-grade visual discipline:
- SciencePlots base + crisp Carlito/IBM Plex Sans labels with STIX math symbols
- Despined top/right axes, 0.6 pt charcoal spines, outward major/minor ticks
- Restrained Paul Tol / NPG muted scientific palette (zero cartoon pastel boxes)
- No PowerPoint suptitles (thesis caption serves as title; clean panel tags a, b, c)
- 600 DPI raster PNG + true vector PDF masters with SHA-256 provenance JSON
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import scienceplots  # noqa: F401
from matplotlib.ticker import FuncFormatter

# Restrained Nature / Paul Tol scientific palette
CHARCOAL = "#1F2933"
NAVY     = "#1E3A5F"
STEEL    = "#2B5B84"
TEAL     = "#1B7F79"
OCHRE    = "#C87D20"
BRICK    = "#B63B2E"
SLATE    = "#52606D"
GREY     = "#9AA5B1"
HAIRLINE = "#E4E7EB"
TINT     = "#F5F7FA"
WHITE    = "#FFFFFF"

DPI_PNG = 600


def id_num(val: float, digits: int = 2) -> str:
    """Format number using Indonesian conventions: dot thousands, comma decimal."""
    if digits == 0:
        return f"{round(val):,}".replace(",", ".")
    return f"{val:,.{digits}f}".replace(",", "_").replace(".", ",").replace("_", ".")


def comma_fmt(digits: int = 1) -> FuncFormatter:
    return FuncFormatter(lambda x, _pos: id_num(x, digits))


def setup_journal_style() -> None:
    plt.style.use(["science", "no-latex"])
    plt.rcParams.update({
        "font.family": "sans-serif",
        "font.sans-serif": ["Calibri", "Segoe UI", "Arial", "DejaVu Sans"],
        "mathtext.fontset": "stix",
        "font.size": 7.5,
        "axes.titlesize": 7.8,
        "axes.titleweight": "bold",
        "axes.titlecolor": CHARCOAL,
        "axes.labelsize": 7.5,
        "axes.labelcolor": CHARCOAL,
        "axes.edgecolor": CHARCOAL,
        "axes.linewidth": 0.60,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "xtick.direction": "out",
        "ytick.direction": "out",
        "xtick.major.size": 3.0,
        "ytick.major.size": 3.0,
        "xtick.minor.size": 1.6,
        "ytick.minor.size": 1.6,
        "xtick.major.width": 0.55,
        "ytick.major.width": 0.55,
        "xtick.minor.width": 0.40,
        "ytick.minor.width": 0.40,
        "xtick.top": False,
        "ytick.right": False,
        "xtick.labelsize": 6.9,
        "ytick.labelsize": 6.9,
        "xtick.color": CHARCOAL,
        "ytick.color": CHARCOAL,
        "grid.color": HAIRLINE,
        "grid.linewidth": 0.45,
        "grid.linestyle": "-",
        "legend.frameon": False,
        "legend.fontsize": 6.5,
        "legend.handlelength": 1.6,
        "legend.handletextpad": 0.45,
        "legend.labelspacing": 0.30,
        "figure.facecolor": WHITE,
        "axes.facecolor": WHITE,
        "savefig.facecolor": WHITE,
        "pdf.fonttype": 42,
        "ps.fonttype": 42,
    })


def style_axes(ax: plt.Axes, grid_axis: str = "both") -> None:
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.spines["left"].set_linewidth(0.60)
    ax.spines["bottom"].set_linewidth(0.60)
    ax.spines["left"].set_color(CHARCOAL)
    ax.spines["bottom"].set_color(CHARCOAL)
    ax.tick_params(which="both", top=False, right=False, direction="out")
    if grid_axis in ("x", "y", "both"):
        ax.grid(True, axis=grid_axis, color=HAIRLINE, lw=0.45, linestyle="-")
        ax.set_axisbelow(True)
    else:
        ax.grid(False)


def panel_tag(ax: plt.Axes, letter: str, subtitle: str = "", x: float = 0.0, y: float = 1.04) -> None:
    """Place a Nature/IEEE-style bold panel tag (a) with zero-collision subtitle."""
    lbl = rf"$\mathbf{{({letter})}}$  {subtitle}" if subtitle else rf"$\mathbf{{({letter})}}$"
    ax.set_title(lbl, loc="left", pad=6.0, fontsize=7.5, fontweight="normal", color=SLATE)


def save_journal_figure(
    fig: plt.Figure,
    out_dir: Path,
    root_dir: Path,
    stem: str,
    generator_file: Path,
    sources: list[Path],
    metrics: dict[str, float | str],
    *,
    crop: bool = True,
) -> None:
    png_p = out_dir / f"{stem}.png"
    pdf_p = out_dir / f"{stem}.pdf"
    prov_p = out_dir / f"{stem}.provenance.json"
    # Preserve the authored page size when the layout already includes print margins.
    bounds = "tight" if crop else fig.bbox_inches
    fig.savefig(png_p, dpi=DPI_PNG, bbox_inches=bounds, pad_inches=0.04)
    fig.savefig(pdf_p, bbox_inches=bounds, pad_inches=0.04)
    plt.close(fig)
    prov = {
        "figure": stem,
        "generator": generator_file.relative_to(root_dir).as_posix(),
        "dpi_png": DPI_PNG,
        "style": "IEEE/Nature journal editorial (scienceplots + STIX math)",
        "sources_sha256": {
            p.relative_to(root_dir).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sources
            if p.exists()
        },
        "metrics": metrics,
    }
    prov_p.write_text(json.dumps(prov, indent=2) + "\n", encoding="utf-8")
    print(f"Saved {stem}.png (600 DPI) + {stem}.pdf")
