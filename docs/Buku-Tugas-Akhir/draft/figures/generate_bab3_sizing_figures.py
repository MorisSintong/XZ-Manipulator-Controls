"""Generate 5 focused, single-message Bab III figures backed by CalculiX FEA & 500 Hz RTT.

Design principle: ONE clear engineering message per figure, zero cramped subplots,
zero floating insets, generous whitespace, legible typography at A5 thesis width.
"""

from __future__ import annotations

import csv
import json
from pathlib import Path

import matplotlib.gridspec as gridspec
import matplotlib.pyplot as plt
import numpy as np

from academic_style import (
    BRICK,
    CHARCOAL,
    GREY,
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

FEA_JSON = OUT / "boom_2020_fea_results.json"
RTT_DIR = ROOT / "docs/testing/records/rtt_assembled_full_diagnostics_20261210"
RTT_SUMMARY = RTT_DIR / "summary.json"
RTT_A2_CSV = RTT_DIR / "phase_a2_closed_loop_tracking.csv"
LUT_SUMMARY = ROOT / "docs/testing/records/as5600_post_lut_verified_20261208/summary.json"
CAD_RESULTS = ROOT / "docs/testing/records/cad_redesign_comparison_20261221/results.json"


# ---------------------------------------------------------------------------
# g3_5 — Subbab 3.5.1 (Eq. 3.6): 2020 V-Slot Cantilever Deflection vs Load
# ONE message: boom deflection under operating load is tiny (0.048 mm FEA)
# ---------------------------------------------------------------------------
def fig_boom_deflection_fea() -> None:
    fea = json.loads(FEA_JSON.read_text(encoding="utf-8"))
    E_mpa = fea["material"]["E_MPa"]
    Ixx = fea["geometry"]["Ixx_mm4"]
    F_op = fea["operating_load"]["F_op_N"]
    L_op = fea["operating_load"]["L_soft_max_mm"]
    fine_elems = fea["meshes"]["fine"]["elements"]
    cmap = {c["case"]: c for c in fea["cases"]}
    op_soft = cmap["op_softlimit_213p9_fine"]

    fig, ax = plt.subplots(figsize=(5.1, 2.9))
    style_axes(ax, "both")

    F = np.linspace(0.0, 50.0, 200)
    spans = [
        (150.0, GREY,  "L150_F20_fine", ":"),
        (200.0, STEEL, "L200_F20_fine", "-."),
        (250.0, OCHRE, "L250_F20_fine", "--"),
        (300.0, NAVY,  "L300_F20_fine", "-"),
    ]
    for L_mm, col, ck, ls in spans:
        d_eb = F * (L_mm**3) / (3.0 * E_mpa * Ixx)
        ax.plot(F, d_eb, color=col, lw=1.35, linestyle=ls)
        ax.text(50.8, d_eb[-1], f"L = {int(L_mm)} mm", va="center", ha="left",
                fontsize=6.8, color=col, fontweight="bold" if L_mm == 300 else "normal")
        c = cmap[ck]
        ax.scatter([c["force_N"]], [c["delta_at_load_mm"]], marker="D", s=30,
                   facecolor=WHITE, edgecolor=col, lw=1.2, zorder=5)

    ax.plot([], [], color=CHARCOAL, lw=1.2, label=r"Euler–Bernoulli ($I_{xx}=7084.1\ \mathrm{mm}^4$, $E=69$ GPa)")
    ax.scatter([], [], marker="D", s=26, facecolor=WHITE, edgecolor=CHARCOAL, lw=1.1,
               label=f"CalculiX C3D10 FEA ({fine_elems:,} elements)")
    ax.scatter([op_soft["force_N"]], [op_soft["delta_at_load_mm"]], s=48, color=TEAL,
               edgecolor=CHARCOAL, lw=0.8, zorder=6,
               label=f"Operating point ($F={F_op:.2f}$ N, $L={L_op:.1f}$ mm)")

    ax.annotate(
        f"Operating point (Table 3.18)\n$\\delta_{{\\mathrm{{FEA}}}} = {op_soft['delta_at_load_mm']:.3f}$ mm,  "
        f"$\\sigma_{{\\mathrm{{vM}}}} = {op_soft['vm_peak_MPa']:.2f}$ MPa ($SF = {op_soft['SF_yield_145MPa']:.1f}$)",
        xy=(op_soft["force_N"], op_soft["delta_at_load_mm"]),
        xytext=(2.5, 0.56),
        fontsize=6.5, color=CHARCOAL,
        arrowprops=dict(arrowstyle="-|>", color=SLATE, lw=0.75, connectionstyle="arc3,rad=0.14"),
    )

    ax.set_xlim(0, 60)
    ax.set_ylim(0, 1.02)
    ax.set_xticks([0, 10, 20, 30, 40, 50])
    ax.set_xlabel("Vertical Load $F$ (N)")
    ax.set_ylabel("Vertical Deflection $\\delta$ (mm)")
    ax.legend(loc="upper left", fontsize=6.5)

    save_journal_figure(
        fig, OUT, ROOT, "g3_5_boom2020_deflection_fea", GEN,
        [FEA_JSON, ROOT / "Hardware/CAD/COTS/20x20_aluminium_vslot_extrusion.stp"],
        {"Ixx_mm4": round(Ixx, 2), "op_softlimit_fea_mm": round(op_soft["delta_at_load_mm"], 4)},
    )


# ---------------------------------------------------------------------------
# g3_6 — Subbab 3.5.4 (Table 3.18): Static Torque Requirement vs Motor Rating
# ONE message: NEMA 17 motors have large static torque headroom on X and Z
# ---------------------------------------------------------------------------
def fig_motor_torque_margin() -> None:
    fig, ax = plt.subplots(figsize=(5.0, 2.35))
    style_axes(ax, "x")

    y = np.array([1.0, 0.0])
    req = [1.28, 9.62]
    nom = [52.0, 73.0]
    labels = [
        "X-Axis (NEMA 17 6627T91)\nGT2 20T belt — inertia only*",
        "Z-Axis (NEMA 17 6627T92)\nT8×8 leadscrew, $\\eta = 0.30$",
    ]

    for yi, r_v, n_v in zip(y, req, nom):
        ax.plot([r_v, n_v], [yi, yi], color=GREY, lw=2.0, zorder=2)
        ax.scatter([r_v], [yi], s=54, color=OCHRE, edgecolor=CHARCOAL, lw=0.8, zorder=4)
        ax.scatter([n_v], [yi], s=58, color=NAVY, edgecolor=CHARCOAL, lw=0.8, zorder=4)
        pct = 100.0 * r_v / n_v
        ax.text(r_v, yi + 0.17, f"{r_v:.2f} N·cm", ha="center", va="bottom",
                fontsize=6.8, color=OCHRE, fontweight="bold")
        ax.text(n_v, yi + 0.17, f"{n_v:.0f} N·cm", ha="center", va="bottom",
                fontsize=6.8, color=NAVY, fontweight="bold")
        mid = np.sqrt(r_v * n_v)
        ax.text(mid, yi - 0.17, f"{pct:.1f}% of nominal rating", ha="center", va="top",
                fontsize=6.4, color=SLATE)

    ax.scatter([], [], s=42, color=OCHRE, edgecolor=CHARCOAL, lw=0.7, label="Required torque (Table 3.18)")
    ax.scatter([], [], s=44, color=NAVY, edgecolor=CHARCOAL, lw=0.7, label="Nominal motor holding torque")
    ax.set_xscale("log")
    ax.set_xlim(0.65, 160)
    ax.set_ylim(-0.55, 1.55)
    ax.set_yticks(y)
    ax.set_yticklabels(labels, fontsize=7.0)
    ax.set_xlabel("Shaft Torque (N·cm, log scale)")
    ax.legend(loc="lower left", fontsize=6.4)
    ax.text(0.0, -0.32, "*X-axis value covers inertial load only ($m = 0.67$ kg, $a = 3\\ \\mathrm{m/s^2}$), excluding belt preload and guide friction.",
            transform=ax.transAxes, fontsize=5.9, color=SLATE)

    save_journal_figure(
        fig, OUT, ROOT, "g3_6_motor_torque_margin", GEN,
        [CAD_RESULTS],
        {"T_x_req_Ncm": 1.28, "T_x_nom_Ncm": 52.0, "T_z_req_Ncm": 9.62, "T_z_nom_Ncm": 73.0},
    )


# ---------------------------------------------------------------------------
# g3_7 — Subbab 3.5.4 (Eq. 3.8): Leadscrew T8x8 Torque vs Axial Load
# ONE message: at F = 22.67 N and η = 0.30, T_Z = 9.62 N·cm (well below 73 N·cm)
# ---------------------------------------------------------------------------
def fig_leadscrew_torque_curve() -> None:
    p_m = 0.008
    F_op = 22.67
    T_op = (F_op * p_m / (2.0 * np.pi * 0.30)) * 100.0
    F = np.linspace(0.0, 100.0, 200)

    fig, ax = plt.subplots(figsize=(5.1, 2.75))
    style_axes(ax, "both")

    t_lo = (F * p_m / (2.0 * np.pi * 0.40)) * 100.0
    t_hi = (F * p_m / (2.0 * np.pi * 0.25)) * 100.0
    ax.fill_between(F, t_lo, t_hi, color=TINT, edgecolor="none", zorder=1)

    for eta, col, lw, ls in [
        (0.25, BRICK, 1.1, "--"),
        (0.30, NAVY,  1.6, "-"),
        (0.35, STEEL, 1.1, "-."),
        (0.40, GREY,  1.0, ":"),
    ]:
        t_ncm = (F * p_m / (2.0 * np.pi * eta)) * 100.0
        ax.plot(F, t_ncm, color=col, lw=lw, linestyle=ls, zorder=3)
        lbl = f"$\\eta = {eta:.2f}$" + (" (Table 3.18)" if abs(eta - 0.30) < 1e-6 else "")
        ax.text(101.2, t_ncm[-1], lbl, va="center", ha="left", fontsize=6.5,
                color=col, fontweight="bold" if abs(eta - 0.30) < 1e-6 else "normal")

    ax.axhline(73.0, color=BRICK, lw=1.0, linestyle="--", zorder=2)
    ax.text(2.0, 75.0, "Nominal NEMA 17 6627T92 rating (73 N·cm)",
            fontsize=6.6, color=BRICK, fontweight="bold")

    ax.plot([F_op, F_op], [0, T_op], color=SLATE, lw=0.6, linestyle=":")
    ax.plot([0, F_op], [T_op, T_op], color=SLATE, lw=0.6, linestyle=":")
    ax.scatter([F_op], [T_op], s=50, color=TEAL, edgecolor=CHARCOAL, lw=0.8, zorder=6)
    ax.annotate(
        f"Operating point (Table 3.18)\n$F = {F_op:.2f}$ N,  $\\eta = 0.30$\n"
        f"$T_Z = {T_op:.2f}$ N·cm (13.2% of nominal)",
        xy=(F_op, T_op), xytext=(30.0, 44.0), fontsize=6.6, color=CHARCOAL,
        arrowprops=dict(arrowstyle="-|>", color=SLATE, lw=0.75, connectionstyle="arc3,rad=0.16"),
    )

    ax.set_xlim(0, 124)
    ax.set_xticks([0, 20, 40, 60, 80, 100])
    ax.set_ylim(0, 82)
    ax.set_xlabel("Axial Load $F$ (N)")
    ax.set_ylabel("Leadscrew Shaft Torque $T_Z$ (N·cm)")

    save_journal_figure(
        fig, OUT, ROOT, "g3_7_leadscrew_torque_curve", GEN,
        [CAD_RESULTS],
        {"F_op_N": F_op, "eta_ref": 0.30, "T_Z_op_Ncm": round(T_op, 3)},
    )


def load_rtt_a2() -> dict[str, np.ndarray]:
    xs, xc, zs, zc = [], [], [], []
    with RTT_A2_CSV.open(encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            xs.append(float(row["x_pos_ustep"]))
            xc.append(float(row["x_cnt"]))
            zs.append(float(row["z_pos_ustep"]))
            zc.append(float(row["z_cnt"]))
    return {"x_u": np.array(xs), "x_c": np.array(xc), "z_u": np.array(zs), "z_c": np.array(zc)}


# ---------------------------------------------------------------------------
# g3_8 — Subbab 3.5.2 (Eq. 3.5): Expected AS5600 Counts vs Step Pulses (M=16..128)
# ONE message: exact step-to-encoder ratio for final design M=128 vs diagnostic M=16
# ---------------------------------------------------------------------------
def fig_encoder_vs_steps() -> None:
    fig, ax = plt.subplots(figsize=(5.1, 2.75))
    style_axes(ax, "both")

    s_grid = np.linspace(0, 25600, 160)
    for M, col, lw, ls, tag in [
        (16,  STEEL, 1.15, "--", "$M = 16$ (RTT diag.: $1.28$ cnt/$\\mu$step)"),
        (32,  GREY,  0.95, ":",  "$M = 32$ ($0.64$ cnt/$\\mu$step)"),
        (64,  OCHRE, 1.05, "-.", "$M = 64$ ($0.32$ cnt/$\\mu$step)"),
        (128, TEAL,  1.85, "-",  "$M = 128$ (final design: $0.16$ cnt/$\\mu$step)\n1 rev: 25,600 $\\mu$step $\\rightarrow$ 4,096 cnt"),
    ]:
        e_k = (s_grid * 4096.0 / (200.0 * M)) / 1000.0
        ax.plot(s_grid / 1000.0, e_k, color=col, lw=lw, linestyle=ls)
        ax.text(26.3, e_k[-1], tag, va="center", ha="left", fontsize=6.1,
                color=col, fontweight="bold" if M == 128 else "normal")

    ax.scatter([25.6], [4.096], s=44, color=TEAL, edgecolor=CHARCOAL, lw=0.8, zorder=5)

    ax.set_xlim(0, 44.5)
    ax.set_xticks([0, 5, 10, 15, 20, 25])
    ax.set_ylim(0, 35.5)
    ax.set_xlabel(r"Step Pulses $\Delta S$ ($\times 10^3\ \mu\mathrm{step}$)")
    ax.set_ylabel(r"Expected AS5600 Counts $\Delta E$ ($\times 10^3$ cnt)")

    save_journal_figure(
        fig, OUT, ROOT, "g3_8_encoder_vs_steps_m128", GEN,
        [RTT_SUMMARY],
        {"final_design_M": 128, "final_design_cnt_per_ustep": 0.16, "diag_M": 16, "diag_cnt_per_ustep": 1.28},
    )


# ---------------------------------------------------------------------------
# g3_9 — Subbab 3.5.2 (Table 3.16): Linear Position Mapping Z & X vs AS5600
# ONE message: linear scaling & verified stroke on Z (1.95 µm/cnt) and X (9.77 µm/cnt)
# ---------------------------------------------------------------------------
def fig_axis_position_mapping(arr: dict[str, np.ndarray]) -> None:
    dz_c = arr["z_c"] - arr["z_c"].min()
    dz_mm = (arr["z_u"] - arr["z_u"].min()) * (8.0 / 3200.0)
    dx_c = arr["x_c"] - arr["x_c"].min()
    dx_mm = (arr["x_u"] - arr["x_u"].min()) * (40.0 / 3200.0)
    idx = np.linspace(0, len(dz_c) - 1, 90, dtype=int)

    fig = plt.figure(figsize=(5.5, 2.55))
    gs = gridspec.GridSpec(1, 2, wspace=0.30)

    specs = [
        (0, "(a) Z-Axis — T8×8 Leadscrew", dz_c, dz_mm, 8.0, 93.65, 48.0, 103, STEEL, "1.95 $\\mu$m/cnt"),
        (1, "(b) X-Axis — GT2 20T Belt",   dx_c, dx_mm, 40.0, 224.01, 23.0, 245, BRICK, "9.77 $\\mu$m/cnt"),
    ]
    for col_i, title, cnt_arr, mm_arr, lead, span_mm, cmax_k, ymax, col, res_txt in specs:
        ax = fig.add_subplot(gs[0, col_i])
        style_axes(ax, "both")
        cg = np.linspace(0, cmax_k * 1000.0, 100)
        ax.plot(cg / 1000.0, cg * (lead / 4096.0), color=CHARCOAL, lw=1.15,
                label=f"Kinematic model ({res_txt})")
        ax.scatter(cnt_arr[idx] / 1000.0, mm_arr[idx], s=12, color=col, alpha=0.80,
                   edgecolor="none", label="Measured RTT Phase A2")
        ax.axhline(span_mm, color=TEAL, lw=0.85, linestyle=":", label=f"Measured travel: {span_mm:.2f} mm")
        ax.set_xlim(0, cmax_k * 1.04)
        ax.set_ylim(0, ymax)
        ax.set_xlabel(r"Multi-Turn Encoder Counts ($\times 10^3$ cnt)")
        ax.set_ylabel("Linear Displacement (mm)")
        ax.legend(loc="upper left", fontsize=6.0)
        ax.set_title(title, loc="left", pad=6.0, fontsize=7.6, color=CHARCOAL, fontweight="bold")

    save_journal_figure(
        fig, OUT, ROOT, "g3_9_axis_position_mapping", GEN,
        [RTT_A2_CSV, RTT_SUMMARY, LUT_SUMMARY],
        {"Z_um_per_cnt": 1.9531, "X_um_per_cnt": 9.7656},
    )


def main() -> None:
    setup_journal_style()
    fig_boom_deflection_fea()
    fig_motor_torque_margin()
    fig_leadscrew_torque_curve()
    fig_encoder_vs_steps()
    fig_axis_position_mapping(load_rtt_a2())


if __name__ == "__main__":
    main()
