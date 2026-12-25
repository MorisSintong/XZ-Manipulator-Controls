"""Generate 12 focused, single-message 600 DPI Bab IV trial-result charts.

Design principle: ONE table / ONE clear finding per figure, zero cramped multi-panel
mashups, clean IEEE/ASME technical English labels matching docs/testing/records/*,
generous whitespace, 600 DPI PNG + vector PDF + SHA-256 provenance JSON.
"""

from __future__ import annotations

from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import polars as pl
from scipy.stats import gaussian_kde

from academic_style import (
    BRICK,
    CHARCOAL,
    GREY,
    HAIRLINE,
    NAVY,
    OCHRE,
    SLATE,
    STEEL,
    TEAL,
    TINT,
    WHITE,
    save_journal_figure,
    setup_journal_style,
    style_axes,
)

OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[3]
GEN = Path(__file__).resolve()

VIS_DIR = ROOT / "docs/testing/records/vision_system_full_qualification_20261219"
RTT_DIR = ROOT / "docs/testing/records/rtt_assembled_full_diagnostics_20261210"
LUT_DIR = ROOT / "docs/testing/records/as5600_post_lut_verified_20261208"
CAD_DIR = ROOT / "docs/testing/records/cad_redesign_comparison_20261221"


# ---------------------------------------------------------------------------
# 1. Subbab 4.1.1 (Table 4.2) — Camera SDK Sensor Profiles
# ---------------------------------------------------------------------------
def chart_cam_profiles() -> None:
    p_prof = VIS_DIR / "phase1_camera_sdk_profiles.csv"
    df = pl.read_csv(p_prof)

    order = [
        ("M2_5MP_BGR8",     "M2: 5 MP BGR8Packed (2592×1944)"),
        ("M1_5MP_BayerGR8", "M1: 5 MP BayerGR8 (2592×1944)"),
        ("M6_Prod_Bin2x2",  "M6*: Binning 2×2 BayerGR8 (1296×972)"),
        ("M3_Decim2x2",     "M3: Decimation 2×2 BayerGR8 (1296×972)"),
        ("M4_ROI_1280x960", "M4: Center ROI BayerGR8 (1280×960)"),
        ("M5_Bin2_720p",    "M5: Binning 2×2 + 720p (1280×720)"),
    ]
    y = np.arange(len(order))
    fps_v = [float(df.filter(pl.col("profile_id") == k)["measured_fps"][0]) for k, _ in order]
    mb_v = [float(df.filter(pl.col("profile_id") == k)["payload_mb"][0]) for k, _ in order]

    fig, ax = plt.subplots(figsize=(5.3, 2.55))
    style_axes(ax, "x")
    ax.axvline(25.0, color=BRICK, lw=0.95, linestyle="--", zorder=1)
    ax.text(25.6, 0.10, "Target ≥ 25 FPS", fontsize=6.4, color=BRICK, fontweight="bold")

    for yi, fv, mb, (k, _) in zip(y, fps_v, mb_v, order):
        is_prod = k == "M6_Prod_Bin2x2"
        col = TEAL if is_prod else (GREY if fv < 25 else STEEL)
        ax.plot([0, fv], [yi, yi], color=col, lw=2.2 if is_prod else 1.4, zorder=2)
        ax.scatter([fv], [yi], s=44 if is_prod else 30, color=col, edgecolor=CHARCOAL, lw=0.7, zorder=4)
        tag = f"{fv:.2f} FPS ({mb:.2f} MB/frame)" + (" — Selected" if is_prod else "")
        ax.text(fv + 1.0, yi, tag, va="center", ha="left", fontsize=6.4,
                color=TEAL if is_prod else CHARCOAL, fontweight="bold" if is_prod else "normal")

    ax.set_yticks(y)
    ax.set_yticklabels([lbl for _, lbl in order], fontsize=6.6)
    ax.set_xlim(0, 62)
    ax.set_ylim(-0.55, 5.55)
    ax.set_xlabel("Measured Frame Rate (FPS) over USB 2.0 High-Speed")

    save_journal_figure(fig, OUT, ROOT, "g4_cam_profiles", GEN, [p_prof], {"M6_fps": fps_v[2]})


# ---------------------------------------------------------------------------
# 2. Subbab 4.1.1 — Exposure Sweep (2–15 ms at 2×2 Binning)
# ---------------------------------------------------------------------------
def chart_exposure_sweep() -> None:
    p_exp = VIS_DIR / "phase1b_exposure_sweep.csv"
    df = pl.read_csv(p_exp)
    exp_ms = df["exposure_us"].to_numpy() / 1000.0
    fps = df["measured_fps"].to_numpy()
    bright = df["mean_brightness"].to_numpy()

    fig, ax = plt.subplots(figsize=(5.0, 2.55))
    style_axes(ax, "x")
    ax.axvspan(7.3, 8.7, color=TINT, zorder=0)
    ax.axvline(8.0, color=TEAL, lw=0.95, linestyle=":", zorder=1)

    l1 = ax.plot(exp_ms, fps, "-o", color=NAVY, lw=1.45, ms=4.8, mfc=WHITE, mew=1.2, label="Measured FPS")
    ax.set_xlabel("Exposure Time (ms)")
    ax.set_ylabel("Frame Rate (FPS)", color=NAVY)
    ax.set_ylim(24.5, 31.2)
    ax.set_xlim(1.2, 16.0)
    ax.set_xticks([2, 4, 6, 8, 10, 12, 14, 15])
    ax.tick_params(axis="y", labelcolor=NAVY)

    axb = ax.twinx()
    axb.spines["top"].set_visible(False)
    axb.spines["left"].set_visible(False)
    axb.spines["right"].set_linewidth(0.60)
    axb.spines["right"].set_color(OCHRE)
    axb.grid(False)
    l2 = axb.plot(exp_ms, bright, "--s", color=OCHRE, lw=1.3, ms=4.4, label="Mean Brightness (0–255)")
    axb.set_ylabel("Mean Brightness (0–255)", color=OCHRE)
    axb.set_ylim(0, 175)
    axb.tick_params(axis="y", labelcolor=OCHRE, direction="out", width=0.55)

    ax.text(8.3, 25.0, "Selected: 8 ms\n(29.55 FPS, brightness 82.0)",
            fontsize=6.4, color=TEAL, fontweight="bold")
    lines = l1 + l2
    ax.legend(lines, [ln.get_label() for ln in lines], loc="lower left", fontsize=6.4)

    save_journal_figure(fig, OUT, ROOT, "g4_exposure_sweep", GEN, [p_exp], {"selected_ms": 8.0})


# ---------------------------------------------------------------------------
# 3. Subbab 4.1.1 (Table 4.3) — 300-Frame Live Soak Latency Distribution
# ---------------------------------------------------------------------------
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
        ("Display & Overlay (disp_ms)", df["disp_ms"].to_numpy(), GREY),
        ("YOLO Inference (yolo_ms)", df["yolo_ms"].to_numpy(), STEEL),
        ("Total Active Compute", active_ms, TEAL),
        ("Frame-to-Frame Interval (dt_ms)", df["dt_ms"].to_numpy(), NAVY),
    ]

    fig, ax = plt.subplots(figsize=(5.5, 2.75))
    style_axes(ax, "x")
    rng = np.random.default_rng(42)
    x_grid = np.linspace(0, 52, 240)

    for i, (lbl, vals, col) in enumerate(series):
        core = vals[vals <= 52.0]
        kde = gaussian_kde(core, bw_method=0.28)
        dens = kde(x_grid)
        dens = dens / (dens.max() + 1e-12) * 0.34
        ax.fill_between(x_grid, i + 0.05, i + 0.05 + dens, color=col, alpha=0.22, lw=0)
        ax.plot(x_grid, i + 0.05 + dens, color=col, lw=0.9)
        jitter = rng.uniform(-0.22, -0.06, size=len(core))
        ax.scatter(core, i + jitter, s=4.0, color=col, alpha=0.35, edgecolor="none", rasterized=True)
        p5, p25, p50, p75, p95, p99 = np.percentile(vals, [5, 25, 50, 75, 95, 99])
        ax.plot([p5, min(p95, 51.5)], [i, i], color=CHARCOAL, lw=0.8, zorder=4)
        ax.plot([p25, p75], [i, i], color=col, lw=2.8, solid_capstyle="butt", zorder=5)
        ax.scatter([p50], [i], s=22, facecolor=WHITE, edgecolor=CHARCOAL, lw=0.85, zorder=6)
        ax.text(53.0, i, f"P50 {p50:.1f} · P95 {p95:.1f} · P99 {p99:.1f} ms",
                va="center", ha="left", fontsize=6.2, color=CHARCOAL)

    ax.axvline(40.0, color=BRICK, lw=0.95, linestyle="--", zorder=2)
    ax.text(40.6, 3.38, "25 FPS Budget (40 ms)", fontsize=6.2, color=BRICK, fontweight="bold")
    ax.set_yticks(range(len(series)))
    ax.set_yticklabels([s[0] for s in series], fontsize=6.7)
    ax.set_xlim(0, 79)
    ax.set_xticks([0, 10, 20, 30, 40, 50])
    ax.set_ylim(-0.45, 3.68)
    ax.set_xlabel("Time (ms) — 300 Live Frames (28.86 FPS Mean, 0 Dropped Packets)")

    save_journal_figure(fig, OUT, ROOT, "g4_soak_latency", GEN, [p_soak], {"n_frames": len(df)})


# ---------------------------------------------------------------------------
# 4. Subbab 4.1.3 (Table 4.5) — 8-Pose Real-Camera Re-Qualification Compass
# ---------------------------------------------------------------------------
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

    fig = plt.figure(figsize=(4.4, 3.2))
    ax = fig.add_subplot(111, projection="polar")
    ax.set_theta_zero_location("N")
    ax.set_theta_direction(-1)
    ax.set_ylim(0, 105)
    ax.set_yticks([25, 55, 75, 100])
    ax.set_yticklabels(["25%", "55%", "75%", "100%"], fontsize=6.2, color=SLATE)
    ax.set_rlabel_position(22.5)
    ax.set_xticks(np.deg2rad(np.arange(0, 360, 45)))
    ax.set_xticklabels(["0°", "45°", "90°", "135°", "180°", "225°", "270°", "315°"], fontsize=7.0)
    ax.spines["polar"].set_linewidth(0.6)
    ax.spines["polar"].set_color(GREY)
    ax.grid(color=HAIRLINE, lw=0.5)

    th_c = np.linspace(0, 2 * np.pi, 180)
    ax.plot(th_c, np.full_like(th_c, 55.0), ls="--", color=OCHRE, lw=0.95, label="Final design conf. threshold (55%)")

    diag_t = [np.deg2rad(t) for t, _, _, ok in poses if not ok]
    ax.scatter(diag_t, [20.0] * len(diag_t), marker="x", s=46, color=BRICK, lw=1.6, zorder=5,
               label="Baseline 2026-12-12 (0/4 diagonal failed)")

    new_t = [np.deg2rad(m) for _, m, _, _ in poses]
    new_r = [c for _, _, c, _ in poses]
    oi = np.argsort(new_t)
    pt = [new_t[i] for i in oi] + [new_t[oi[0]]]
    pr = [new_r[i] for i in oi] + [new_r[oi[0]]]
    ax.fill(pt, pr, color=TEAL, alpha=0.12)
    ax.plot(pt, pr, color=TEAL, lw=1.15)
    ax.scatter(new_t, new_r, s=36, color=TEAL, edgecolor=CHARCOAL, lw=0.7, zorder=6,
               label="New yolo26n 2026-12-19 (8/8 pass, mean 85.4%)")

    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.12), fontsize=6.4)

    save_journal_figure(fig, OUT, ROOT, "g4_8pose_compass", GEN, [p_pose], {"pass": "8/8"})


# ---------------------------------------------------------------------------
# 5. Subbab 4.1.5 (Table 4.7) — 180° Polarity Flip Elimination (Padded ROI)
# ---------------------------------------------------------------------------
def chart_polarity_flip_fix() -> None:
    p_sum = VIS_DIR / "summary.json"
    fig, ax = plt.subplots(figsize=(4.6, 2.55))
    style_axes(ax, "none")
    ax.spines["left"].set_visible(False)
    ax.set_yticks([])
    ax.axhline(0, color=HAIRLINE, lw=0.65, zorder=0)

    rows = [
        ("S03 — Leads DOWN (180°, $n=50$)", 48.0, 0.0, BRICK, "24/50 (48%)"),
        ("Combined Vertical ($n=100$)",     28.0, 0.0, NAVY,  "28/100 (28%)"),
        ("S02 — Leads UP (0°, $n=50$)",      8.0, 0.0, STEEL, "4/50 (8%)"),
    ]
    for lbl, b_pct, a_pct, col, b_txt in rows:
        ax.plot([0, 1], [b_pct, a_pct], color=col, lw=1.8 if "Combined" in lbl else 1.25, zorder=3)
        ax.scatter([0], [b_pct], s=42, facecolor=WHITE, edgecolor=col, lw=1.35, zorder=5)
        ax.scatter([1], [a_pct], s=46, facecolor=TEAL, edgecolor=CHARCOAL, lw=0.8, zorder=6)
        ax.text(-0.07, b_pct, f"{lbl}\n{b_txt}", ha="right", va="center", fontsize=6.4,
                color=col, fontweight="bold" if "Combined" in lbl else "normal")

    ax.text(1.07, 3.0, "0/100 (0%)\nRepeatability $1\\sigma = 0.11^\\circ$–$0.21^\\circ$",
            ha="left", va="center", fontsize=6.5, color=TEAL, fontweight="bold")
    ax.text(0.84, 42.5, "Fix applied:\nextract_padded_roi (min_pad = 8 px)\nbg_border_frac < 0.72",
            ha="center", va="center", fontsize=6.2, color=SLATE)

    ax.set_xticks([0, 1])
    ax.set_xticklabels(["Before Padding", "After Padding"], fontsize=7.2, fontweight="bold")
    ax.set_xlim(-1.12, 1.85)
    ax.set_ylim(-5, 56)

    save_journal_figure(fig, OUT, ROOT, "g4_polarity_flip_fix", GEN, [p_sum], {"before": 28, "after": 0})


# ---------------------------------------------------------------------------
# 6. Subbab 4.2.1 (Table 4.14) — AS5600 3-Stage Air-Gap Trade-Off
# ---------------------------------------------------------------------------
def chart_airgap_tradeoff() -> None:
    p_lut = LUT_DIR / "summary.json"
    fig, ax = plt.subplots(figsize=(5.0, 2.75))
    style_axes(ax, "both")

    ax.axvspan(53, 68, color=TINT, zorder=0)
    ax.text(60.5, 1.98, "Optimal AGC\nwindow (60–75)", ha="center", va="top", fontsize=6.2, color=SLATE)

    ax.annotate("", xy=(89.5, 1.78), xytext=(7.5, 0.59),
                arrowprops=dict(arrowstyle="-|>", color=GREY, lw=1.0, ls="--", connectionstyle="arc3,rad=-0.16"))
    ax.annotate("", xy=(91.0, 0.27), xytext=(91.0, 1.73),
                arrowprops=dict(arrowstyle="-|>", color=TEAL, lw=1.55))
    ax.text(88.2, 1.02, "On-MCU Flash LUT\n−8.57× INL reduction", ha="right", va="center",
            fontsize=6.5, color=TEAL, fontweight="bold")

    pts = [
        ("Stage 1: Too far (ML=1 FAIL)", 0.0,  0.580, BRICK, "X", (7,   0.26)),
        ("Stage 2: Marginal gap",        6.0,  0.580, OCHRE, "s", (14,  0.88)),
        ("Stage 3: 3D enclosure",       91.0,  1.807, STEEL, "o", (54,  1.66)),
        ("Z-Axis reference",            55.0,  1.006, SLATE, "^", (22,  1.24)),
        ("Stage 3 + Flash LUT",         91.0,  0.211, TEAL,  "D", (46,  0.20)),
    ]
    for lbl, mx, inl, col, mk, txy in pts:
        ax.scatter([mx], [inl], s=48 if mk == "D" else 40, color=col, marker=mk,
                   edgecolor=CHARCOAL, lw=0.75, zorder=6)
        ax.annotate(lbl, xy=(mx, inl), xytext=txy, fontsize=6.4,
                    color=TEAL if mk == "D" else (BRICK if mk == "X" else CHARCOAL),
                    fontweight="bold" if mk in ("D", "X") else "normal",
                    arrowprops=dict(arrowstyle="-", color=GREY, lw=0.55))

    ax.set_xlim(-6, 100)
    ax.set_ylim(0, 2.08)
    ax.set_xlabel("AGC Thermal Margin ($128 - \\mathrm{AGC}$ counts)")
    ax.set_ylabel("360° Peak-to-Peak INL (°)")

    save_journal_figure(fig, OUT, ROOT, "g4_airgap_tradeoff", GEN, [p_lut], {"x_inl_post": 0.2109})


# ---------------------------------------------------------------------------
# 7. Subbab 4.2.2 (Table 4.14–4.15) — Harmonic Suppression Before vs After LUT
# ---------------------------------------------------------------------------
def chart_harmonic_spectrum() -> None:
    p_cmp = LUT_DIR / "comparison_pre_vs_post_lut.json"
    stages = ["Stage 1\n(Far)", "Stage 2\n(Marginal)", "Stage 3\n(3D Hsg)", "Z Ref.\n(Pre-LUT)", "X-Axis\n+ LUT", "Z-Axis\n+ LUT"]
    h1 = [0.144, 0.089, 0.288, 0.347, 0.0161, 0.0141]
    h2 = [0.174, 0.149, 0.414, 0.178, 0.0163, 0.0028]
    h4 = [0.068, 0.097, 0.396, 0.030, 0.0090, 0.0170]
    x = np.arange(len(stages))
    w = 0.25

    fig, ax = plt.subplots(figsize=(5.1, 2.65))
    style_axes(ax, "y")

    ax.axhline(0.02, color=TEAL, lw=0.95, linestyle="--", zorder=1)
    ax.text(4.5, 0.027, "All post-LUT harmonics < 0.02°", ha="center", va="bottom",
            fontsize=6.4, color=TEAL, fontweight="bold")
    ax.bar(x - w, h1, width=w, color=NAVY,  edgecolor=CHARCOAL, lw=0.45, label="H1 (eccentricity)")
    ax.bar(x,     h2, width=w, color=OCHRE, edgecolor=CHARCOAL, lw=0.45, label="H2 (tilt / ellipticity)")
    ax.bar(x + w, h4, width=w, color=STEEL, edgecolor=CHARCOAL, lw=0.45, label="H4 (Hall quadrant)")

    ax.set_yscale("log")
    ax.set_ylim(0.0018, 0.95)
    ax.set_xticks(x)
    ax.set_xticklabels(stages, fontsize=6.5)
    ax.set_ylabel("Harmonic Amplitude (°, log scale)")
    ax.legend(loc="upper right", ncol=3, fontsize=6.1, columnspacing=0.9)

    save_journal_figure(fig, OUT, ROOT, "g4_harmonic_spectrum", GEN, [p_cmp], {"post_lut_max_deg": 0.0170})


# ---------------------------------------------------------------------------
# 8. Subbab 4.2.3 (Table 4.16) — Dual-Axis I²C Read Latency Benchmark
# ---------------------------------------------------------------------------
def chart_i2c_latency() -> None:
    p_lut = LUT_DIR / "summary.json"
    modes = [
        "Mode A: Blocking Mem_Read (baseline)",
        "Mode B: Blocking Master_Receive + cache",
        "Mode C: Concurrent Mem_Read_IT",
        "Mode D: Concurrent Master_Receive_IT (active)",
    ]
    us = [1006.0, 604.0, 507.0, 304.0]
    sp = [1.00, 1.67, 1.98, 3.31]
    pct_cycle = [100.0 * v / 2000.0 for v in us]
    y = np.arange(len(modes))[::-1]
    cols = [GREY, STEEL, OCHRE, TEAL]

    fig, ax = plt.subplots(figsize=(5.3, 2.35))
    style_axes(ax, "x")

    for yi, v, s, p, c in zip(y, us, sp, pct_cycle, cols):
        is_d = v == 304.0
        ax.plot([0, v], [yi, yi], color=c, lw=2.4 if is_d else 1.6, zorder=2)
        ax.scatter([v], [yi], s=46 if is_d else 34, color=c, edgecolor=CHARCOAL, lw=0.7, zorder=4)
        lbl = f"{v:,.0f} $\\mu$s ({p:.1f}% of 2 ms)" if s == 1.0 else f"{v:,.0f} $\\mu$s ({s:.2f}$\\times$, {p:.1f}% of 2 ms)"
        ax.text(v + 28, yi, lbl, va="center", ha="left", fontsize=6.4,
                color=TEAL if is_d else CHARCOAL, fontweight="bold" if is_d else "normal")

    ax.set_yticks(y)
    ax.set_yticklabels(modes, fontsize=6.6)
    ax.set_xlim(0, 1680)
    ax.set_ylim(-0.55, 3.55)
    ax.set_xlabel("Dual-Axis I²C Read Time ($\\mu$s, DWT CYCCNT @ 400 MHz, 100 kHz bus)")

    save_journal_figure(fig, OUT, ROOT, "g4_i2c_latency", GEN, [p_lut], {"mode_d_us": 304, "speedup": 3.31})


# ---------------------------------------------------------------------------
# 9. Subbab 4.3.2 (Table 4.21) — In-Assembly Z-Axis LUT Re-Calibration
# ---------------------------------------------------------------------------
def chart_zlut_reassembly() -> None:
    p_sum = RTT_DIR / "summary.json"
    cats = ["Old Bench LUT\n(0x9ED869BB)\nFalse STEP_LOSS", "Uncalibrated\n(Assembled)", "cal_lut z 8\n(0x42CEDC00)\n0 Faults"]
    p2p = [44.4, 33.9, 2.35]
    rms = [11.2, 9.4, 0.98]
    x = np.arange(len(cats))
    w = 0.30

    fig, ax = plt.subplots(figsize=(4.6, 2.55))
    style_axes(ax, "y")

    ax.bar(x - w / 2, p2p, width=w, color=[BRICK, OCHRE, TEAL], edgecolor=CHARCOAL, lw=0.5, label="INL Peak-to-Peak ($\\mu$m)")
    ax.bar(x + w / 2, rms, width=w, color=TINT, edgecolor=CHARCOAL, lw=0.5, hatch="///", label="INL RMS ($\\mu$m)")
    for xi, v in zip(x - w / 2, p2p):
        ax.text(xi, v * 1.15, f"{v:.2f}" if v < 5 else f"{v:.1f}", ha="center", va="bottom",
                fontsize=6.5, color=CHARCOAL, fontweight="bold")
    for xi, v in zip(x + w / 2, rms):
        ax.text(xi, v * 1.15, f"{v:.2f}" if v < 5 else f"{v:.1f}", ha="center", va="bottom", fontsize=6.1, color=SLATE)

    ax.annotate("18.9× reduction\n(0.106° P2P)", xy=(2 - w / 2, 3.6), xytext=(1.32, 16.5),
                fontsize=6.5, color=TEAL, fontweight="bold",
                arrowprops=dict(arrowstyle="-|>", color=TEAL, lw=0.85))
    ax.set_yscale("log")
    ax.set_ylim(0.5, 115)
    ax.set_xticks(x)
    ax.set_xticklabels(cats, fontsize=6.6)
    ax.set_ylabel("Z-Axis 360° INL ($\\mu$m, log scale)")
    ax.legend(loc="upper right", fontsize=6.2)

    save_journal_figure(fig, OUT, ROOT, "g4_zlut_reassembly", GEN, [p_sum], {"reduction_x": 18.9})


# ---------------------------------------------------------------------------
# 10. Subbab 4.3.4 (Table 4.23) — Power-Loss HOLD -> OFF Gravity Self-Locking
# ---------------------------------------------------------------------------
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

    fig, ax = plt.subplots(figsize=(5.3, 2.55))
    style_axes(ax, "both")

    ax.axvspan(t_off, t.max(), color=TINT, zorder=0)
    ax.axvline(t_off, color=BRICK, lw=0.95, linestyle="--", zorder=2)
    ax.plot(t, dx_um, color=OCHRE, lw=1.1, alpha=0.9, label="X-Axis (GT2 belt: −29.30 $\\mu$m)")
    ax.plot(t, dz_um, color=NAVY,  lw=1.45, label="Z-Axis (T8×8 leadscrew: −11.72 $\\mu$m)")

    ax.text(t_off - 0.20, 4.8, "HOLD (CS = 15)", ha="right", va="bottom", fontsize=6.5, color=SLATE)
    ax.text(t_off + 0.20, 4.8, "Power Cut — OFF (CS = 0)", ha="left", va="bottom",
            fontsize=6.5, color=BRICK, fontweight="bold")
    ax.text(9.95, -40.5, "Post-OFF Z jitter: $1\\sigma = 0.00\\ \\mu$m (zero creep)\nSelf-locking limit: 250 $\\mu$m (>21× margin)",
            ha="right", va="bottom", fontsize=6.3, color=TEAL, fontweight="bold")

    ax.set_xlim(0, t.max())
    ax.set_ylim(-44, 11)
    ax.set_xlabel("500 Hz RTT Time (s) — $n = 5{,}091$ samples")
    ax.set_ylabel("Linear Displacement Shift $\\Delta d$ ($\\mu$m)")
    ax.legend(loc="center left", bbox_to_anchor=(0.01, 0.36), fontsize=6.4)

    save_journal_figure(fig, OUT, ROOT, "g4_powerloss_hold", GEN, [p_a6], {"z_shift_um": -11.72, "x_shift_um": -29.30})


# ---------------------------------------------------------------------------
# 11. Subbab 4.4.2 (Table 4.27) — Paired FEA Displacement (Prior -> After)
# ---------------------------------------------------------------------------
def chart_fea_displacement() -> None:
    p_res = CAD_DIR / "results.json"
    rows = [
        ("ZaxisTopMount",     2695.0,  156.0, "17.3× stiffer"),
        ("Bridge + Yoke",       93.75,  18.19, "5.15× stiffer"),
        ("ZGantry",            376.0,  226.0, "−40% deflection"),
        ("Z-StepperMount",    1664.0, 1364.0, "−18% deflection"),
        ("Rack (vs. 2 tabs)",    7.62,   7.73, "+1.5% (within mesh Δ)"),
        ("X-StepperMount",    1676.0, 1893.0, "+13% deflection"),
        ("Encoder-Housing X",    1.85,  18.56, "rim mount fixture"),
        ("Encoder-Housing Z",    1.83,  26.42, "rim mount fixture"),
    ]
    y = np.arange(len(rows))[::-1]

    fig, ax = plt.subplots(figsize=(5.3, 2.95))
    style_axes(ax, "x")

    for yi, (name, p, a, nt) in zip(y, rows):
        better = a < p * 0.95
        col = TEAL if better else (GREY if abs(a - p) / p < 0.05 else OCHRE)
        ax.annotate("", xy=(a, yi), xytext=(p, yi),
                    arrowprops=dict(arrowstyle="-|>", color=col, lw=1.45, shrinkA=3, shrinkB=3))
        ax.scatter([p], [yi], s=32, facecolor=WHITE, edgecolor=SLATE, lw=1.05, zorder=5)
        ax.scatter([a], [yi], s=36, facecolor=col, edgecolor=CHARCOAL, lw=0.65, zorder=6)
        ax.text(max(p, a) * 1.25, yi, nt, va="center", ha="left", fontsize=6.3,
                color=col, fontweight="bold" if better else "normal")

    ax.scatter([], [], s=28, facecolor=WHITE, edgecolor=SLATE, lw=1.0, label="Prior (baseline)")
    ax.scatter([], [], s=30, facecolor=TEAL, edgecolor=CHARCOAL, lw=0.6, label="After (stiffer)")
    ax.scatter([], [], s=30, facecolor=OCHRE, edgecolor=CHARCOAL, lw=0.6, label="After (more compliant)")
    ax.set_xscale("log")
    ax.set_xlim(1.0, 35000)
    ax.set_yticks(y)
    ax.set_yticklabels([r[0] for r in rows], fontsize=6.8)
    ax.set_xlabel("Maximum FEA Displacement ($\\mu$m, log scale — CalculiX C3D10 fine mesh)")
    ax.legend(loc="upper center", bbox_to_anchor=(0.48, -0.19), ncol=3, fontsize=6.3)

    save_journal_figure(fig, OUT, ROOT, "g4_fea_displacement", GEN, [p_res], {"zaxistopmount_gain": 17.3})


# ---------------------------------------------------------------------------
# 12. Subbab 4.4.3 (Table 4.28) — After von Mises Stress vs. 25/50 MPa Screens
# ---------------------------------------------------------------------------
def chart_fea_stress_screen() -> None:
    p_res = CAD_DIR / "results.json"
    rows = [
        ("Z-StepperMount",    25.27, 74.09),
        ("X-StepperMount",    14.30, 53.79),
        ("ZGantry",            6.87, 27.85),
        ("ZaxisTopMount",      2.61, 10.24),
        ("Rack",               1.70,  4.80),
        ("Encoder-Housing Z",  1.22,  3.58),
        ("Encoder-Housing X",  0.82,  2.44),
        ("Bridge + Yoke",      0.76,  1.68),
    ]
    y = np.arange(len(rows))[::-1]

    fig, ax = plt.subplots(figsize=(5.3, 2.85))
    style_axes(ax, "x")
    ax.axvspan(25, 50, color="#FEF8EC", zorder=0)
    ax.axvspan(50, 90, color="#FDECEC", zorder=0)
    ax.axvline(25.0, color=OCHRE, lw=0.95, linestyle="--", zorder=1)
    ax.axvline(50.0, color=BRICK, lw=0.95, linestyle="--", zorder=1)
    ax.text(26.2, 0.35, "Z Interlayer Screen\n(25 MPa)", fontsize=6.2, color=OCHRE, va="bottom")
    ax.text(51.2, 0.35, "XY In-Plane Screen\n(50 MPa)", fontsize=6.2, color=BRICK, va="bottom")

    for yi, (name, p99, pk) in zip(y, rows):
        col = BRICK if pk > 50 else (OCHRE if pk > 25 else TEAL)
        ax.plot([p99, pk], [yi, yi], color=col, lw=1.65, zorder=3)
        ax.scatter([p99], [yi], s=30, facecolor=WHITE, edgecolor=col, lw=1.0, zorder=5)
        ax.scatter([pk],  [yi], s=40, marker="D", facecolor=col, edgecolor=CHARCOAL, lw=0.65, zorder=6)
        ax.text(pk + 1.8, yi, f"{pk:.1f} MPa", va="center", ha="left", fontsize=6.4,
                color=col, fontweight="bold" if pk > 25 else "normal")

    ax.scatter([], [], s=26, facecolor=WHITE, edgecolor=SLATE, lw=1.0, label="P99 von Mises stress")
    ax.scatter([], [], s=32, marker="D", facecolor=CHARCOAL, edgecolor=CHARCOAL, lw=0.5, label="Peak von Mises stress")
    ax.set_yticks(y)
    ax.set_yticklabels([r[0] for r in rows], fontsize=6.8)
    ax.set_xlim(0, 88)
    ax.set_xlabel("After Configuration von Mises Stress (MPa — PLA+ Linear Elastic Screen)")
    ax.legend(loc="upper center", bbox_to_anchor=(0.48, -0.19), ncol=2, fontsize=6.3)

    save_journal_figure(fig, OUT, ROOT, "g4_fea_stress_screen", GEN, [p_res], {"flagged": 3})


def main() -> None:
    setup_journal_style()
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
