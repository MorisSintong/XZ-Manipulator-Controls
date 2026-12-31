"""Bab IV: Indonesian result charts at the A5 text width (100 mm, 600 dpi)."""

from __future__ import annotations

import os
from pathlib import Path
from typing import cast

import matplotlib.pyplot as plt
import numpy as np
import polars as pl
from academic_style import (
    NAVY,
    WHITE,
    comma_fmt,
    id_num,
    save_journal_figure,
    setup_journal_style,
    style_axes,
)
from matplotlib import font_manager
from matplotlib.axes import Axes
from matplotlib.figure import Figure
from matplotlib.projections.polar import PolarAxes
from matplotlib.transforms import blended_transform_factory
from scipy.stats import gaussian_kde

OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[3]
GEN = Path(__file__).resolve()

VIS_DIR = ROOT / "docs/testing/records/vision_system_full_qualification_20261219"
RTT_DIR = ROOT / "docs/testing/records/rtt_assembled_full_diagnostics_20261210"
LUT_DIR = ROOT / "docs/testing/records/as5600_post_lut_verified_20261208"
CAD_DIR = ROOT / "docs/testing/records/cad_redesign_comparison_20261221"

INK, SLATE, GREY = "#111827", "#374151", "#6B7280"
RULE, TINT = "#CBD5E1", "#F4F7FA"
TEAL, OCHRE, BRICK = "#1B6E6A", "#B45309", "#A63A2B"
WIDTH_MM = 100


def _setup() -> None:
    setup_journal_style()
    # The thesis's Tectonic bundle contains Heros even on machines where it
    # isn't registered as a system font. Register it for this process only.
    if local := os.getenv("LOCALAPPDATA"):
        cache = Path(local) / "TectonicProject/Tectonic/cache/bundles/data"
        for path in cache.glob("*/texgyreheros-*.otf"):
            font_manager.fontManager.addfont(path)
    plt.rcParams.update({
        "font.sans-serif": ["TeX Gyre Heros", "Arial", "DejaVu Sans"],
        "font.size": 7.5, "text.color": INK,
        "axes.labelsize": 8, "axes.labelcolor": INK, "axes.labelpad": 5,
        "xtick.labelsize": 7.5, "ytick.labelsize": 7.5,
        "xtick.minor.visible": False, "ytick.minor.visible": False,
        "legend.fontsize": 7.5, "legend.borderaxespad": 0,
        "legend.columnspacing": 1.4, "legend.labelspacing": 0.6,
        "hatch.linewidth": 0.5,
    })


def _plot(height: float, grid: str, *, left: float = 14, right: float = 4,
          bottom: float = 13, top: float = 4) -> tuple[Figure, Axes]:
    """Lay out a single chart in millimetres, including space for side columns."""
    fig, ax = plt.subplots(figsize=(WIDTH_MM / 25.4, height / 25.4))
    fig.subplots_adjust(left=left / WIDTH_MM, right=1 - right / WIDTH_MM,
                        bottom=bottom / height, top=1 - top / height)
    style_axes(ax, grid)
    ax.minorticks_off()
    ax.xaxis.set_major_formatter(comma_fmt(0))
    ax.yaxis.set_major_formatter(comma_fmt(0))
    if grid == "x":
        ax.tick_params(axis="y", length=0, pad=5)
    return fig, ax


def _save(fig: Figure, stem: str, source: Path, metrics: dict[str, float | str]) -> None:
    save_journal_figure(fig, OUT, ROOT, stem, GEN, [source], metrics, crop=False)


def _column(ax: Axes, x_mm: float, y: float, text: str, *, color: str = SLATE,
            bold: bool = False) -> None:
    """Right-align a numeric column at a fixed print position beside a data row."""
    transform = blended_transform_factory(ax.figure.transFigure, ax.transData)
    ax.text(x_mm / WIDTH_MM, y, text, transform=transform, color=color,
            va="center", ha="right", fontweight="bold" if bold else "normal")


def chart_cam_profiles() -> None:
    p_prof = VIS_DIR / "phase1_camera_sdk_profiles.csv"
    df = pl.read_csv(p_prof)
    order = [
        ("M2_5MP_BGR8", "M2 · BGR8Packed\n2592×1944"),
        ("M1_5MP_BayerGR8", "M1 · BayerGR8\n2592×1944"),
        ("M6_Prod_Bin2x2", "M6 · Binning 2×2\n1296×972 · selected"),
        ("M3_Decim2x2", "M3 · Decimation 2×2\n1296×972"),
        ("M4_ROI_1280x960", "M4 · Center ROI\n1280×960"),
        ("M5_Bin2_720p", "M5 · Binning 2×2\n1280×720"),
    ]
    y = range(len(order))
    fps_v = [float(df.filter(pl.col("profile_id") == k)["measured_fps"][0]) for k, _ in order]
    mb_v = [float(df.filter(pl.col("profile_id") == k)["payload_mb"][0]) for k, _ in order]

    fig, ax = _plot(81, "x", left=29, right=28)
    ax.axvline(25.0, color=BRICK, lw=0.85, ls="--", zorder=1, ymax=0.90)
    ax.text(25, 5.94, "Target ≥ 25 FPS", ha="center", va="center", color=BRICK)
    _column(ax, 83, 5.94, "FPS", bold=True)
    _column(ax, 98, 5.94, "MB/frame", bold=True)
    ax.set_yticks(y, [label for _, label in order])
    for yi, fv, mb, (key, _), tick in zip(y, fps_v, mb_v, order, ax.get_yticklabels()):
        selected = key == "M6_Prod_Bin2x2"
        color = TEAL if selected else (GREY if fv < 25 else NAVY)
        if selected:
            tick.set_color(TEAL)
            tick.set_fontweight("bold")
        ax.hlines(yi, 0, fv, color=color, lw=2 if selected else 1.1)
        ax.scatter(fv, yi, marker="D" if selected else "o", s=26, color=color, zorder=3)
        _column(ax, 83, yi, id_num(fv), color=color, bold=selected)
        _column(ax, 98, yi, id_num(mb), color=color, bold=selected)
    ax.set_xticks([0, 10, 20, 30, 40])
    ax.set(xlim=(0, 42), ylim=(-0.55, 6.35), xlabel="Measured Frame Rate (FPS)")
    _save(fig, "g4_cam_profiles", p_prof, {"M6_fps": fps_v[2]})


def chart_exposure_sweep() -> None:
    p_exp = VIS_DIR / "phase1b_exposure_sweep.csv"
    df = pl.read_csv(p_exp)
    exp_ms = df["exposure_us"].to_numpy() / 1000.0
    fps = df["measured_fps"].to_numpy()
    bright = df["mean_brightness"].to_numpy()
    fig, ax = _plot(65, "x", right=15, top=10)
    ax.axvspan(7.3, 8.7, color=TINT, zorder=0)
    ax.axvline(8.0, color=TEAL, lw=0.85, ls=":", zorder=1)
    l1 = ax.plot(exp_ms, fps, "-o", color=NAVY, lw=1.3, ms=4.5, mfc=WHITE, mew=1.1,
                 label="Frame rate")
    ax.set_xlabel("Exposure Time (ms)")
    ax.set_ylabel("Frame Rate (FPS)", color=NAVY)
    ax.set(ylim=(24.5, 31.2), xlim=(1.2, 16.0), xticks=[2, 4, 6, 8, 10, 12, 14, 15])
    ax.tick_params(axis="y", labelcolor=NAVY, length=3, pad=3)

    axb = ax.twinx()
    axb.spines[["top", "left", "bottom"]].set_visible(False)
    axb.spines["right"].set_visible(True)
    axb.spines["right"].set_linewidth(0.60)
    axb.spines["right"].set_color(OCHRE)
    axb.grid(False)
    l2 = axb.plot(exp_ms, bright, "--s", color=OCHRE, lw=1.15, ms=4, label="Mean brightness")
    axb.set_ylabel("Mean Brightness (0–255)", color=OCHRE)
    axb.set_ylim(0, 175)
    axb.yaxis.set_major_formatter(comma_fmt(0))
    axb.tick_params(axis="y", labelcolor=OCHRE, direction="out", width=0.55)
    ax.text(8.6, 25.0, "Selected: 8 ms\n29,55 FPS\nBrightness 82,0", color=TEAL, fontweight="bold")
    ax.legend(handles=l1 + l2, loc="lower center", bbox_to_anchor=(0.5, 1.03), ncol=2)
    _save(fig, "g4_exposure_sweep", p_exp, {"selected_ms": 8.0})


def chart_soak_latency() -> None:
    p_soak = VIS_DIR / "phase2_live_stream_soak_300f.csv"
    df = pl.read_csv(p_soak)
    active_ms = (
        df["yolo_ms"].to_numpy()
        + df["angle_ms"].to_numpy()
        + df["track_uart_ms"].to_numpy()
        + df["disp_ms"].to_numpy()
    )
    series = [
        ("Overlay &\ndisplay", df["disp_ms"].to_numpy(), GREY),
        ("YOLO\ninference", df["yolo_ms"].to_numpy(), SLATE),
        ("Total active\ncompute", active_ms, TEAL),
        ("Inter-frame\ninterval (dt)", df["dt_ms"].to_numpy(), NAVY),
    ]
    fig, ax = _plot(74, "x", left=19, right=31, bottom=19)
    rng = np.random.default_rng(42)
    x_grid = np.linspace(0, 52, 240)
    columns = [78, 88, 98]
    for x, label in zip(columns, ["P50", "P95", "P99"]):
        _column(ax, x, 3.88, label, bold=True)
    for i, (_, vals, col) in enumerate(series):
        core = vals[vals <= 52.0]
        kde = gaussian_kde(core, bw_method=0.28)
        dens = kde(x_grid)
        dens = dens / (dens.max() + 1e-12) * 0.34
        ax.fill_between(x_grid, i + 0.05, i + 0.05 + dens, color=col, alpha=0.18, lw=0)
        ax.plot(x_grid, i + 0.05 + dens, color=col, lw=0.8)
        jitter = rng.uniform(-0.22, -0.06, size=len(core))
        ax.scatter(core, i + jitter, s=2.6, color=col, alpha=0.35, edgecolor="none")
        p5, p25, p50, p75, p95, p99 = np.percentile(vals, [5, 25, 50, 75, 95, 99])
        ax.hlines(i, p5, min(p95, 51.5), color=INK, lw=0.8, zorder=4)
        ax.hlines(i, p25, p75, color=col, lw=2.7, zorder=5)
        ax.scatter(p50, i, s=18, facecolor=WHITE, edgecolor=INK, lw=0.8, zorder=6)
        for x, value in zip(columns, [p50, p95, p99]):
            _column(ax, x, i, id_num(value, 1), color=col, bold=i == 3)
    ax.axvline(40.0, color=BRICK, lw=0.85, ls="--", zorder=2, ymax=0.89)
    ax.text(51.5, 3.88, "25 FPS / 40 ms budget", va="center", ha="right", color=BRICK)
    ax.set_yticks(range(len(series)), [s[0] for s in series])
    ax.set(xlim=(0, 52), xticks=[0, 10, 20, 30, 40, 50], ylim=(-0.45, 4.2), xlabel="Latency (ms)")
    fig.text(0.5, 0.04, "300 frames · 28,86 FPS · 0 dropped · Plotted up to 52 ms",
             color=SLATE, ha="center")
    _save(fig, "g4_soak_latency", p_soak, {"n_frames": len(df)})


def chart_8pose_compass() -> None:
    p_pose = VIS_DIR / "phase4_real_8pose_requalification.csv"
    poses = [
        (180.0, 183.05, 86.1, True),
        (135.0, 141.30, 88.1, False),
        (90.0,  91.00,  84.4, True),
        (45.0,  55.68,  89.2, False),
        (0.0,   356.20, 76.4, True),
        (315.0, 312.66, 87.0, False),
        (270.0, 274.58, 89.6, True),
        (225.0, 220.21, 82.5, False),
    ]
    fig = plt.figure(figsize=(WIDTH_MM / 25.4, 96 / 25.4))
    ax = cast(PolarAxes, fig.add_axes((0.17, 0.235, 0.66, 66 / 96), projection="polar"))
    ax.set_theta_zero_location("N")
    ax.set_theta_direction(-1)
    ax.set_ylim(0, 100)
    ax.set_yticks([25, 55, 75, 100])
    ax.set_yticklabels([])
    ax.set_xticks(np.deg2rad(np.arange(0, 360, 45)))
    ax.set_xticklabels([f"{a}°" for a in range(0, 360, 45)], fontsize=8)
    ax.spines["polar"].set_linewidth(0.6)
    ax.spines["polar"].set_color(GREY)
    ax.grid(color=RULE, lw=0.5)
    ax.minorticks_off()
    th_c = np.linspace(0, 2 * np.pi, 180)
    threshold, = ax.plot(th_c, np.full_like(th_c, 55.0), ls="--", color=OCHRE, lw=0.95,
                         label="Confidence threshold: 55%")
    # Failure is a category, not a confidence score. Mark the nominal directions
    # on the rim rather than assigning them an artificial radius inside the plot.
    diag_t = [np.deg2rad(t) for t, _, _, ok in poses if not ok]
    failed = ax.scatter(diag_t, [100.0] * len(diag_t), marker="x", s=36, color=BRICK,
                        lw=1.35, zorder=5, clip_on=False,
                        label="Baseline (12 Dec): 4/4 diagonal poses failed")
    new_t = [np.deg2rad(m) for _, m, _, _ in poses]
    new_r = [c for _, _, c, _ in poses]
    oi = np.argsort(new_t)
    pt = [new_t[i] for i in oi] + [new_t[oi[0]]]
    pr = [new_r[i] for i in oi] + [new_r[oi[0]]]
    ax.fill(pt, pr, color=TEAL, alpha=0.08)
    ax.plot(pt, pr, color=TEAL, lw=1.15)
    passed = ax.scatter(new_t, new_r, s=30, color=TEAL, edgecolor=WHITE, lw=0.65, zorder=6,
                        label="YOLO26n (19 Dec): 8/8 poses passed · Mean 85,4%")
    for r in (25, 55, 75, 100):
        ax.text(np.deg2rad(294), r, f"{r}%", va="center", ha="center", color=SLATE,
                bbox={"edgecolor": "none", "facecolor": WHITE, "pad": 0.5}, zorder=7)
    fig.legend(handles=[passed, failed, threshold], loc="lower center", bbox_to_anchor=(0.5, 0.005))
    _save(fig, "g4_8pose_compass", p_pose, {"pass": "8/8"})


def chart_polarity_flip_fix() -> None:
    p_sum = VIS_DIR / "summary.json"
    fig, ax = _plot(58, "none", left=36, right=33, bottom=11)
    ax.spines[["left", "bottom"]].set_visible(False)
    ax.set_yticks([])
    ax.tick_params(axis="x", length=0)
    rows = [
        ("S03 · Leads down (180°)", 48.0, 0.0, BRICK, "24/50 (48%)"),
        ("Combined", 28.0, 0.0, NAVY, "28/100 (28%)"),
        ("S02 · Leads up (0°)", 8.0, 0.0, SLATE, "4/50 (8%)"),
    ]
    for label, before, after, col, count in rows:
        total = label == "Combined"
        ax.plot([0, 1], [before, after], color=col, lw=1.8 if total else 1.1)
        ax.scatter(0, before, s=32, facecolor=WHITE, edgecolor=col, lw=1.2, zorder=5, clip_on=False)
        ax.text(-0.08, before, f"{label}\n{count}", ha="right", va="center",
                color=col, fontweight="bold" if total else "normal")
    ax.scatter(1, 0, s=38, facecolor=TEAL, edgecolor=WHITE, lw=0.6, zorder=6, clip_on=False)
    ax.text(1.08, 2, "0/100 (0%)\nRepeatability\n1σ = 0,11°–0,21°", va="center", color=TEAL,
            fontweight="bold")
    ax.text(0.69, 48, "Padded ROI ≥ 8 px\nBorder bg < 0,72", va="center", color=SLATE)
    ax.set_xticks([0, 1], ["Before", "After"], fontweight="bold")
    ax.set(xlim=(-0.02, 1.02), ylim=(-6, 56))
    _save(fig, "g4_polarity_flip_fix", p_sum, {"before": 28, "after": 0})


def chart_airgap_tradeoff() -> None:
    p_lut = LUT_DIR / "summary.json"
    fig, ax = _plot(78, "both", left=15, right=5)
    ax.axvspan(53, 68, color=TINT, zorder=0)
    ax.text(60.5, 2.17, "Optimal AGC: 60–75", ha="center", va="top", color=SLATE)
    ax.annotate("", xy=(89.5, 1.78), xytext=(7.5, 0.59),
                arrowprops={"arrowstyle": "-|>", "color": GREY, "lw": 0.85, "ls": "--",
                            "connectionstyle": "arc3,rad=-0.16"})
    ax.annotate("", xy=(91.0, 0.27), xytext=(91.0, 1.73),
                arrowprops={"arrowstyle": "-|>", "color": TEAL, "lw": 1.4})
    ax.text(88.0, 0.85, "On-MCU LUT\n8,57× INL drop", ha="right", va="center",
            color=TEAL, fontweight="bold")
    ax.annotate("", xy=(55.0, 0.23), xytext=(55.0, 0.94),
                arrowprops={"arrowstyle": "-|>", "color": TEAL, "lw": 1.2})
    ax.text(52.5, 0.58, "5,84×\nINL drop", ha="right", va="center",
            color=TEAL, fontweight="bold")
    pts = [
        ("X Stage 1: too far\nFAIL (ML = 1)", 0.0, 0.580, BRICK, "X", (3, 0.20)),
        ("X Stage 2:\nmarginal gap", 6.0, 0.580, OCHRE, "s", (-2, 1.55)),
        ("X Stage 3: 3D-printed housing", 91.0, 1.807, NAVY, "o", (31, 1.84)),
        ("Z-axis reference", 55.0, 1.006, SLATE, "^", (28, 1.01)),
        ("Z + LUT", 55.0, 0.172, TEAL, "D", (34, 0.17)),
        ("X Stage 3 + LUT", 91.0, 0.211, TEAL, "D", (60, 0.21)),
    ]
    for label, mx, inl, col, marker, txy in pts:
        ax.scatter(mx, inl, s=36, color=col, marker=marker, edgecolor=WHITE, lw=0.5, zorder=6)
        ax.annotate(label, xy=(mx, inl), xytext=txy, va="center", color=col,
                    fontweight="bold" if marker == "D" else "normal",
                    arrowprops={"arrowstyle": "-", "color": GREY, "lw": 0.55, "shrinkB": 4})
    ax.set(xlim=(-6, 100), ylim=(0, 2.24), yticks=[0, 0.5, 1, 1.5, 2],
           xlabel="AGC Thermal Margin (128 − AGC, counts)", ylabel="360° Peak-to-Peak INL (°)")
    ax.yaxis.set_major_formatter(comma_fmt(1))
    _save(fig, "g4_airgap_tradeoff", p_lut, {"x_inl_post": 0.2109, "z_inl_post": 0.1723})


def chart_harmonic_spectrum() -> None:
    p_cmp = LUT_DIR / "comparison_pre_vs_post_lut.json"
    stages = ["Stage 1\nFar", "Stage 2\nMarginal", "Stage 3\n3D Housing", "Z Ref\nPre-LUT", "X-Axis\n+ LUT", "Z-Axis\n+ LUT"]
    h1 = [0.144, 0.089, 0.288, 0.347, 0.0161, 0.0141]
    h2 = [0.174, 0.149, 0.414, 0.178, 0.0163, 0.0028]
    h4 = [0.068, 0.097, 0.396, 0.030, 0.0090, 0.0170]
    x = np.arange(len(stages))
    w = 0.25
    fig, ax = _plot(79, "y", left=16, right=2, top=16, bottom=14)
    ax.axhline(0.02, color=TEAL, lw=0.85, ls="--", zorder=1)
    ax.text(4.5, 0.031, "Post-LUT\n< 0,02°", ha="center", va="bottom", color=TEAL, fontweight="bold")
    ax.bar(x - w, h1, width=w, color=NAVY, edgecolor=NAVY, lw=0.45, label="H1 · Eccentricity")
    ax.bar(x, h2, width=w, color="#D7E1EA", edgecolor=SLATE, hatch="///", lw=0.5, label="H2 · Tilt / Ellipticity")
    ax.bar(x + w, h4, width=w, color=GREY, edgecolor=SLATE, lw=0.45, label="H4 · Hall Sensor Array")
    ax.set_yscale("log")
    ax.set(ylim=(0.0018, 0.95), xlim=(-0.52, 5.52), ylabel="Harmonic Amplitude (°, log scale)")
    ax.set_yticks([0.002, 0.01, 0.1, 0.5], ["0,002", "0,01", "0,1", "0,5"])
    ax.minorticks_off()
    ax.set_xticks(x, stages)
    fig.legend(loc="upper center", bbox_to_anchor=(0.5, 0.99), ncol=2)
    _save(fig, "g4_harmonic_spectrum", p_cmp, {"post_lut_max_deg": 0.0170})


def chart_i2c_latency() -> None:
    p_lut = LUT_DIR / "summary.json"
    modes = ["A · Sequential\nMem_Read", "B · Cached\nMaster_Receive",
             "C · Concurrent\nMem_Read_IT", "D · Concurrent Active\nMaster_Receive_IT"]
    us = [1006.0, 604.0, 507.0, 304.0]
    sp = [1.00, 1.67, 1.98, 3.31]
    pct_cycle = [100.0 * v / 2000.0 for v in us]
    y = np.arange(len(modes))[::-1]
    fig, ax = _plot(67, "x", left=31, right=29, bottom=18)
    _column(ax, 83, 3.85, "Speedup", bold=True)
    _column(ax, 98, 3.85, "2 ms Loop", bold=True)
    ax.set_yticks(y, modes)
    for yi, v, s, p, tick in zip(y, us, sp, pct_cycle, ax.get_yticklabels()):
        active = v == 304.0
        color = TEAL if active else NAVY
        if active:
            tick.set_color(TEAL)
            tick.set_fontweight("bold")
        ax.hlines(yi, 0, v, color=color, lw=2 if active else 1.2)
        ax.scatter(v, yi, s=23, marker="D" if active else "o", color=color, zorder=4)
        ax.text(v - 5, yi + 0.13, id_num(v, 0), va="bottom", ha="right", color=color)
        _column(ax, 83, yi, f"{id_num(s)}×", color=color, bold=active)
        _column(ax, 98, yi, f"{id_num(p, 1)} %", color=color, bold=active)
    ax.set(xlim=(0, 1060), xticks=[0, 250, 500, 750, 1000], ylim=(-0.52, 4.18),
           xlabel="Dual-Axis I²C Read Time (µs)")
    fig.text(0.5, 0.035, "I2C1 + I2C4 · 100 kHz Bus · DWT 400 MHz · 2 ms Superloop", ha="center", color=SLATE)
    _save(fig, "g4_i2c_latency", p_lut, {"mode_d_us": 304, "speedup": 3.31})


def chart_zlut_reassembly() -> None:
    p_sum = RTT_DIR / "summary.json"
    cats = ["Stale LUT\n0x9ED869BB\nFalse STEP_LOSS", "Uncalibrated\nIn-Assembly",
            "Fresh LUT\n0x42CEDC00\n0 Errors"]
    p2p = [44.4, 33.9, 2.35]
    rms = [11.2, 9.4, 0.98]
    x = np.arange(len(cats))
    w = 0.30
    fig, ax = _plot(79, "y", left=13, top=10, bottom=16)
    ax.bar(x - w / 2, p2p, width=w, color=[NAVY, NAVY, TEAL], edgecolor=INK, lw=0.45,
           label="Peak-to-Peak")
    ax.bar(x + w / 2, rms, width=w, color=TINT, edgecolor=SLATE, lw=0.5, hatch="///", label="RMS")
    for offset, values in [(-w / 2, p2p), (w / 2, rms)]:
        for xi, v in zip(x + offset, values):
            ax.text(xi, v * 1.11, id_num(v, 2 if v < 5 else 1), ha="center", va="bottom",
                    color=INK if offset < 0 else SLATE, fontweight="bold" if offset < 0 else "normal")
    ax.annotate("18,9× reduction\nvs. stale LUT\n(0,106°)", xy=(2 - w / 2, 3.6), xytext=(2, 16.5),
                ha="center", color=TEAL, fontweight="bold",
                arrowprops={"arrowstyle": "-|>", "color": TEAL, "lw": 0.85})
    ax.set_yscale("log")
    ax.set(ylim=(0.5, 115), xlim=(-0.5, 2.5), ylabel="Z-Axis 360° INL (µm, log scale)")
    ax.set_yticks([0.5, 1, 2, 5, 10, 20, 50, 100], ["0,5", "1", "2", "5", "10", "20", "50", "100"])
    ax.minorticks_off()
    ax.set_xticks(x, cats)
    ax.legend(loc="lower center", bbox_to_anchor=(0.5, 1.03), ncol=2)
    _save(fig, "g4_zlut_reassembly", p_sum, {"reduction_x": 18.9})


def chart_powerloss_hold() -> None:
    p_a6 = RTT_DIR / "phase_a6_standstill_gravity_hold.csv"
    df = pl.read_csv(p_a6)
    t = df["t_s"].to_numpy()
    z_cnt = df["z_cnt"].to_numpy()
    x_cnt = df["x_cnt"].to_numpy()
    z_cs = df["z_cs"].to_numpy()
    hold_m = (t >= 0.2) & (t <= 4.9)
    dz_um = (z_cnt - float(np.median(z_cnt[hold_m]))) * (8000.0 / 4096.0)
    dx_um = (x_cnt - float(np.median(x_cnt[hold_m]))) * (40000.0 / 4096.0)
    t_off = float(t[np.argmax(z_cs == 0)])
    fig, ax = _plot(82, "both", left=14, right=4, top=10, bottom=24)
    ax.axvspan(t_off, t.max(), color=TINT, zorder=0)
    ax.axvline(t_off, color=BRICK, lw=0.85, ls="--", zorder=2)
    ax.plot(t, dx_um, color=OCHRE, lw=0.95, label="X · GT2 Belt")
    ax.plot(t, dz_um, color=NAVY, lw=1.25, label="Z · T8×8 Leadscrew")
    ax.text(2.5, 13, "HOLD (CS = 15)", ha="center", color=SLATE)
    ax.text(7.65, 13, "OFF (CS = 0)", ha="center", color=BRICK, fontweight="bold")
    ax.text(0.3, -17, "Z post-cutoff\n1σ = 0,00 µm", color=NAVY)
    ax.text(0.3, -34, "Self-locking limit\n250 µm (> 21× margin)", color=SLATE)
    ax.text(9.85, -7, "Z-Axis", ha="right", color=NAVY, fontweight="bold")
    ax.text(9.85, -35.5, "X-Axis", ha="right", color=OCHRE, fontweight="bold")
    ax.set(xlim=(0, t.max()), ylim=(-40, 18), xlabel="Time (s)", ylabel="Shift from HOLD Median (µm)")
    ax.legend(loc="lower center", bbox_to_anchor=(0.5, 1.03), ncol=2)
    fig.text(0.5, 0.1, "Table 4.21 shift: Z −11,72 µm · X −29,30 µm", ha="center", color=SLATE)
    fig.text(0.5, 0.04, f"RTT 500 Hz · {id_num(len(t), 0)} samples · Unloaded (no 2 kg mass)", ha="center", color=SLATE)
    _save(fig, "g4_powerloss_hold", p_a6, {"z_shift_um": -11.72, "x_shift_um": -29.30})


def chart_fea_displacement() -> None:
    p_res = CAD_DIR / "results.json"
    rows = [
        ("Z Top Mount", 2695.0, 156.0, "17,3× stiffer"),
        ("Saddle", 93.75, 18.19, "5,15× stiffer"),
        ("Z Gantry", 376.0, 226.0, "−40% deflection"),
        ("Z Motor Mount", 1664.0, 1364.0, "−18% deflection"),
        ("Rack vs. Two-Tab", 7.62, 7.73, "+1,5%"),
        ("X Motor Mount", 1676.0, 1893.0, "+13% deflection"),
        ("X Encoder Housing", 1.85, 18.56, "Edge-mount"),
        ("Z Encoder Housing", 1.83, 26.42, "Edge-mount"),
    ]
    y = np.arange(len(rows))[::-1]
    fig, ax = _plot(85, "x", left=28, right=26, top=10, bottom=15)
    for yi, (_, prior, after, note) in zip(y, rows):
        better = after < prior * 0.95
        col = TEAL if better else (GREY if abs(after - prior) / prior < 0.05 else OCHRE)
        # Offset the paired markers vertically so close values remain visible.
        ax.plot([prior, after], [yi + 0.14, yi - 0.14], color=col, lw=1.1)
        ax.scatter(prior, yi + 0.14, s=22, facecolor=WHITE, edgecolor=SLATE, lw=0.95, zorder=5)
        ax.scatter(after, yi - 0.14, s=24, facecolor=col, edgecolor=WHITE, lw=0.4, zorder=6)
        _column(ax, 98, yi, note, color=col, bold=better)
    ax.scatter([], [], s=22, facecolor=WHITE, edgecolor=SLATE, lw=0.95, label="Prior (baseline)")
    ax.scatter([], [], s=24, facecolor=SLATE, edgecolor=WHITE, lw=0.4, label="Redesigned")
    ax.set_xscale("log")
    ax.set_xlim(1.0, 4000)
    ax.set_xticks([1, 10, 100, 1000])
    ax.xaxis.set_major_formatter(comma_fmt(0))
    ax.minorticks_off()
    ax.set_yticks(y, [r[0] for r in rows])
    ax.set_ylim(-0.6, 7.6)
    ax.set_xlabel("FEA Peak Displacement (µm, log scale)")
    fig.legend(loc="upper center", bbox_to_anchor=(0.5, 0.99), ncol=2)
    _save(fig, "g4_fea_displacement", p_res, {"zaxistopmount_gain": 17.3})


def chart_fea_stress_screen() -> None:
    p_res = CAD_DIR / "results.json"
    rows = [
        ("Z Motor Mount", 25.27, 74.09),
        ("X Motor Mount", 14.30, 53.79),
        ("Z Gantry", 6.87, 27.85),
        ("Z Top Mount", 2.61, 10.24),
        ("Rack", 1.70, 4.80),
        ("Z Encoder Housing", 1.22, 3.58),
        ("X Encoder Housing", 0.82, 2.44),
        ("Saddle", 0.76, 1.68),
    ]
    y = np.arange(len(rows))[::-1]
    fig, ax = _plot(84, "x", left=28, right=4, top=10)
    ax.axvspan(25, 50, color="#FEF8EC", zorder=0)
    ax.axvspan(50, 90, color="#FDF4F2", zorder=0)
    ax.axvline(25.0, color=OCHRE, lw=0.85, ls="--", zorder=1)
    ax.axvline(50.0, color=BRICK, lw=0.85, ls="--", zorder=1)
    ax.text(37.5, 0.75, "Z-layer\n25 MPa", ha="center", va="center", color=OCHRE)
    ax.text(69, 0.75, "XY-plane\n50 MPa", ha="center", va="center", color=BRICK)
    for yi, (_, p99, peak) in zip(y, rows):
        col = BRICK if peak > 50 else (OCHRE if peak > 25 else NAVY)
        offset = 0.16 if peak - p99 < 3 else 0
        ax.plot([p99, peak], [yi + offset, yi - offset], color=col, lw=1.2, zorder=3)
        ax.scatter(p99, yi + offset, s=18, facecolor=WHITE, edgecolor=col, lw=0.85, zorder=5)
        ax.scatter(peak, yi - offset, s=20, marker="D", facecolor=col, edgecolor=WHITE, lw=0.4, zorder=6)
        ax.text(peak + 2.5, yi, id_num(peak), va="center", color=col,
                fontweight="bold" if peak > 25 else "normal")
    ax.scatter([], [], s=18, facecolor=WHITE, edgecolor=SLATE, lw=0.85, label="99th Percentile (P99)")
    ax.scatter([], [], s=20, marker="D", color=SLATE, label="Peak")
    ax.set_yticks(y, [r[0] for r in rows])
    ax.set(xlim=(-1, 88), ylim=(-0.6, 7.6), xticks=[0, 25, 50, 75],
           xlabel="Redesigned von Mises Stress (MPa)")
    fig.legend(loc="upper center", bbox_to_anchor=(0.5, 0.99), ncol=2)
    _save(fig, "g4_fea_stress_screen", p_res, {"flagged": 3})


def main() -> None:
    _setup()
    chart_cam_profiles()
    chart_exposure_sweep()
    chart_soak_latency()
    chart_8pose_compass()
    chart_polarity_flip_fix()
    chart_airgap_tradeoff()
    chart_harmonic_spectrum()
    chart_i2c_latency()
    chart_zlut_reassembly()
    chart_powerloss_hold()
    chart_fea_displacement()
    chart_fea_stress_screen()


if __name__ == "__main__":
    main()
