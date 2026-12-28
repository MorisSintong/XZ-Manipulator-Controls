# /// script
# requires-python = ">=3.10"
# dependencies = [
#   "rerun-sdk==0.39.0",
#   "numpy>=2.0",
#   "opencv-python-headless>=4.8",
#   "pyserial>=3.5",
# ]
# ///
"""Interactive 3D CAD Rerun UI for the native C11 xz_firmware SIL virtual UART testbench.

Spawns `xz_firmware_sim` (exact production C11 `xz_core` library), drives it with
`VisionSystem`'s real `ConveyorTracker` + `XSafetyGuard` + `KoneksiUART` +
`DiagnosticReceiver` over `socket://127.0.0.1:<port>`, records synchronized 3D CAD
kinematics (X/Z/R + vacuum + J64 relays), conveyor camera frames, FSM state, and
`stm32_diag.csv` results into a Rerun `.rrd`, and opens it in the local Rerun viewer.

Usage:
  uv run MotorControls/MotionFirmware/tools/sil_to_rerun.py
  uv run MotorControls/MotionFirmware/tools/sil_to_rerun.py --speed-scale 2.5 --no-spawn
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path
from typing import Any

import cv2
import numpy as np
import rerun as rr
import rerun.blueprint as rrb

REPO_ROOT = Path(__file__).resolve().parents[3]
VISION_SRC = REPO_ROOT / "VisionSystem" / "04_Source_Code"
DIAG_PKG_SRC = REPO_ROOT / "packages" / "motion_diagnostics" / "src"
FULL_SYSTEM_GLB_DIR = REPO_ROOT / "Hardware" / "CAD" / "Full_System" / "rerun_glb"
DEFAULT_SIM_BIN = (
    REPO_ROOT
    / "MotorControls"
    / "MotionFirmware"
    / "build"
    / "host-xz-tests"
    / ("xz_firmware_sim.exe" if os.name == "nt" else "xz_firmware_sim")
)
DEFAULT_OUT_RRD = (
    REPO_ROOT
    / "MotorControls"
    / "MotionFirmware"
    / "build"
    / "host-xz-tests"
    / "xz_sil_demo.rrd"
)

for _p in (str(VISION_SRC), str(DIAG_PKG_SRC)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from motion_diagnostics.status_bits import command_succeeded
from utils.conveyor_tracker import ConveyorTracker
from utils.uart_handler import KoneksiUART
from utils.uart_protocol import XSafetyGuard

# Production xz_core step scaling (128 ustep: 25600 usteps/rev)
X_STEPS_PER_MM = 25600.0 / 40.0   # 640 steps/mm (GT2 20T)
Z_STEPS_PER_MM = 25600.0 / 8.0    # 3200 steps/mm (T8x8)
R_STEPS_PER_DEG = 25600.0 / 360.0  # 71.111 steps/deg
Z_MM_PER_REV = 8.0

FULL_GLB_FILES = (
    "static_system.glb",
    "z_leadscrew.glb",
    "z_boom.glb",
    "x_saddle.glb",
    "r_pinion.glb",
    "r_nozzle.glb",
    "pivots.json",
)

STATE_NAMES = {
    0: "BOOT",
    1: "UNHOMED",
    2: "HOMING_Z",
    3: "HOMING_X",
    4: "READY",
    5: "WAIT_PLC",
    6: "MOVE_X_PICK",
    7: "MOVE_Z_PICK_DOWN",
    8: "VACUUM_GRIP",
    9: "MOVE_Z_PICK_UP",
    10: "ROTATE_R",
    11: "MOVE_X_PLACE",
    12: "MOVE_Z_PLACE_DOWN",
    13: "VACUUM_RELEASE",
    14: "MOVE_Z_PLACE_UP",
    15: "RETURN_STANDBY",
    16: "FAULT",
    17: "ESTOP",
}

COL_X = [56, 189, 248]
COL_Z = [16, 185, 129]
COL_R = [167, 139, 250]
COL_AMBER = [251, 191, 36]
COL_CYAN = [34, 211, 238]
COL_RED = [244, 63, 94]
COL_OFF = [51, 65, 85]


def build_blueprint() -> rrb.Blueprint:
    return rrb.Blueprint(
        rrb.Horizontal(
            rrb.Vertical(
                rrb.Spatial3DView(
                    origin="/gantry3d",
                    name="Full Hardware 3D CAD Digital Twin (Conveyor + Optimal XZ-Manipulator)",
                    background=rrb.Background(color=[16, 20, 30]),
                    eye_controls=rrb.EyeControls3D(
                        position=[-1.35, 1.15, 0.92],
                        look_target=[-0.42, 0.14, 0.18],
                        eye_up=[0.0, 0.0, 1.0],
                    ),
                ),
                rrb.Tabs(
                    rrb.TextDocumentView(origin="/summary", name="SIL Run Scorecard"),
                    rrb.TextLogView(origin="/events", name="UART & FSM Event Timeline"),
                    active_tab=0,
                ),
                row_shares=[0.66, 0.34],
            ),
            rrb.Vertical(
                rrb.Spatial2DView(
                    origin="/camera",
                    name="Conveyor Camera & Tracker (Synthetic Frames)",
                ),
                rrb.TimeSeriesView(
                    origin="/plots/kinematics",
                    name="C11 Plant Positions — X / Z (mm) & R (deg)",
                ),
                rrb.TimeSeriesView(
                    origin="/plots/fsm",
                    name="xz_sequencer FSM State (0..17)",
                ),
                rrb.TimeSeriesView(
                    origin="/plots/io",
                    name="J64 Relays (VAC / CAP / NON_CAP / PLC_READY) & PLC PG11",
                ),
                row_shares=[0.34, 0.24, 0.20, 0.22],
            ),
            column_shares=[0.52, 0.48],
        ),
        collapse_panels=True,
    )


def log_static_cad(cad_dir: Path) -> dict[str, Any] | None:
    rr.log("/gantry3d", rr.ViewCoordinates.RIGHT_HAND_Z_UP, static=True)
    if not all((cad_dir / name).exists() for name in FULL_GLB_FILES):
        return None
    meta = json.loads((cad_dir / "pivots.json").read_text(encoding="utf-8"))
    rr.log("/gantry3d/static_system", rr.Asset3D(path=cad_dir / "static_system.glb"), static=True)
    rr.log("/gantry3d/z_leadscrew/mesh", rr.Asset3D(path=cad_dir / "z_leadscrew.glb"), static=True)
    rr.log("/gantry3d/z_boom/mesh", rr.Asset3D(path=cad_dir / "z_boom.glb"), static=True)
    rr.log("/gantry3d/x_saddle/mesh", rr.Asset3D(path=cad_dir / "x_saddle.glb"), static=True)
    rr.log("/gantry3d/x_saddle/r_pinion/mesh", rr.Asset3D(path=cad_dir / "r_pinion.glb"), static=True)
    rr.log("/gantry3d/x_saddle/r_nozzle/mesh", rr.Asset3D(path=cad_dir / "r_nozzle.glb"), static=True)

    # Soft-limit workspace box at the exact nozzle tip pick plane (X = -0.450 m)
    tip = meta["nozzle_tip_ref_m"]
    x_ref = float(meta["x_ref_mm"])
    z_ref = float(meta["z_ref_mm"])
    nx = tip[0]
    y0 = tip[1] + (10.0 - x_ref) * 1e-3
    y1 = tip[1] + (213.5 - x_ref) * 1e-3
    z_top = tip[2] - (104.6 - z_ref) * 1e-3  # safe_z (35 mm above belt)
    z_bot = tip[2] - (139.6 - z_ref) * 1e-3  # pick_depth (0 mm belt top = 53.5 mm)
    rr.log(
        "/gantry3d/static/soft_limits",
        rr.LineStrips3D(
            [[[nx, y0, z_bot], [nx, y1, z_bot], [nx, y1, z_top], [nx, y0, z_top], [nx, y0, z_bot]]],
            colors=[[52, 211, 153]],
            radii=[0.002],
        ),
        static=True,
    )
    # Place SKR Octopus Pro V1.1 relay-status board on the acrylic table deck beside the manipulator
    rr.log(
        "/gantry3d/static/octopus_pcb",
        rr.Boxes3D(
            centers=[[-0.78, 0.14, -0.095]],
            sizes=[[0.10, 0.16, 0.008]],
            colors=[[24, 34, 48]],
            labels=["SKR Octopus Pro V1.1 (C11 xz_core SIL)"],
            fill_mode="solid",
        ),
        static=True,
    )
    return meta


def _log_series_styles() -> None:
    rr.log("/plots/kinematics/X_mm", rr.SeriesLines(colors=[COL_X], names=["X (mm)"]), static=True)
    rr.log("/plots/kinematics/Z_mm", rr.SeriesLines(colors=[COL_Z], names=["Z depth (mm)"]), static=True)
    rr.log("/plots/kinematics/R_deg", rr.SeriesLines(colors=[COL_R], names=["R angle (deg)"]), static=True)
    rr.log("/plots/fsm/state", rr.SeriesLines(colors=[COL_AMBER], names=["xz_state_t"]), static=True)
    rr.log("/plots/io/vacuum", rr.SeriesLines(colors=[COL_CYAN], names=["Vacuum (J64)"]), static=True)
    rr.log("/plots/io/cap_relay", rr.SeriesLines(colors=[COL_Z], names=["CAP Relay"]), static=True)
    rr.log("/plots/io/noncap_relay", rr.SeriesLines(colors=[COL_RED], names=["NON_CAP Relay"]), static=True)
    rr.log("/plots/io/plc_in", rr.SeriesLines(colors=[COL_AMBER], names=["PLC PG11 IN"]), static=True)
    rr.log("/plots/io/plc_ready", rr.SeriesLines(colors=[COL_X], names=["PLC_READY OUT"]), static=True)


def run_sil_demo(sim_bin: Path, out_rrd: Path, speed_scale: float, spawn: bool) -> None:
    if not sim_bin.is_file():
        raise FileNotFoundError(
            f"SIL binary not found at {sim_bin}. Build it first with:\n"
            "  cmake -S MotorControls/MotionFirmware/Apps/xz_firmware/tests "
            "-B MotorControls/MotionFirmware/build/host-xz-tests -G Ninja -DCMAKE_C_COMPILER=clang\n"
            "  cmake --build MotorControls/MotionFirmware/build/host-xz-tests --target xz_firmware_sim"
        )

    out_rrd.parent.mkdir(parents=True, exist_ok=True)
    rr.init("xz_manipulator_c11_sil", spawn=False)
    rr.save(str(out_rrd))
    rr.send_blueprint(build_blueprint())

    cad_meta = log_static_cad(FULL_SYSTEM_GLB_DIR)
    if cad_meta is None:
        raise RuntimeError(
            f"Required 3D CAD assets missing in {FULL_SYSTEM_GLB_DIR}; run export_rerun_glbs.py first"
        )
    _log_series_styles()

    cmd = [
        str(sim_bin),
        "--port",
        "0",
        "--speed-scale",
        f"{speed_scale:.2f}",
        "--auto-plc-ms",
        "1400",
        "--telemetry-ms",
        "25",
    ]
    proc = subprocess.Popen(
        cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        bufsize=1,
    )
    assert proc.stdout is not None and proc.stderr is not None

    rr_lock = threading.Lock()
    t0_wall = time.monotonic()
    tel_samples = 0
    last_sim_t_s = 0.0
    min_tip_z_m = float("inf")
    he2_saw_high = False
    he2_saw_fall = False
    reader_err: list[Exception] = []
    trail: list[list[float]] = []
    # Real-time 3D workpieces tracked across camera -> belt -> suction nozzle -> drop zone.
    workpieces: list[dict[str, Any]] = []
    wp_lock = threading.Lock()
    prev_vac = 0
    gripped_wp: dict[str, Any] | None = None
    cam_x_m = -0.0345
    # Physical conveyor belt speed in simulation-time (0.25 m/s -> 1.66 s transit over the
    # 0.415 m camera->pick span), synchronized with --auto-plc-ms 1400 so Sensor 2 triggers
    # right as the capacitor reaches the pick plane at any --speed-scale.
    belt_speed_mps = 0.25

    def log_workpieces_3d(now_s: float, tip: list[float], r_deg: float, vac: int, belt_z: float) -> None:
        nonlocal prev_vac, gripped_wp
        pick_x_m = tip[0]
        part_half_h = 0.006
        part_z_belt = belt_z + part_half_h
        centers: list[list[float]] = []
        half_sizes: list[list[float]] = []
        rotations: list[rr.RotationAxisAngle] = []
        colors: list[list[int]] = []
        labels: list[str] = []
        stripe_centers: list[list[float]] = []
        stripe_half_sizes: list[list[float]] = []
        stripe_rotations: list[rr.RotationAxisAngle] = []

        with wp_lock:
            # Advance belt-riding and released/pass-through parts
            for wp in workpieces:
                if wp["state"] == "ON_BELT":
                    dt = max(0.0, now_s - wp["t_last"])
                    wp["t_last"] = now_s
                    wp["x_m"] = max(pick_x_m, wp["x_m"] - belt_speed_mps * dt)
                    wp["z_m"] = part_z_belt
                elif wp["state"] in ("PLACED", "PASS_THROUGH"):
                    dt = max(0.0, now_s - wp["t_last"])
                    wp["t_last"] = now_s
                    wp["x_m"] = max(-1.18, wp["x_m"] - belt_speed_mps * dt)
                    wp["z_m"] = part_z_belt

            # Vacuum rising edge -> attach ON_BELT part that has arrived at the pick plane
            if vac == 1 and prev_vac == 0 and gripped_wp is None:
                candidates = [
                    w
                    for w in workpieces
                    if w["state"] == "ON_BELT" and abs(w["x_m"] - pick_x_m) <= 0.06
                ]
                if candidates:
                    gripped_wp = candidates[0]
                    gripped_wp["state"] = "GRIPPED"
                    gripped_wp["r_grab_deg"] = r_deg
            # Vacuum falling edge -> release part onto belt at current nozzle X/Y
            elif vac == 0 and prev_vac == 1 and gripped_wp is not None:
                gripped_wp["state"] = "PLACED"
                gripped_wp["x_m"] = tip[0]
                gripped_wp["y_m"] = tip[1]
                gripped_wp["z_m"] = part_z_belt
                gripped_wp["angle_deg"] = gripped_wp["base_angle_deg"] - (r_deg - gripped_wp["r_grab_deg"])
                gripped_wp["t_last"] = now_s
                gripped_wp = None
            prev_vac = vac

            if gripped_wp is not None:
                gripped_wp["x_m"] = tip[0]
                gripped_wp["y_m"] = tip[1]
                # Visualization clamp: keep 12 mm tall proxy box resting on/above the bare belt plane
                gripped_wp["z_m"] = max(part_z_belt, tip[2] - part_half_h)
                gripped_wp["angle_deg"] = gripped_wp["base_angle_deg"] - (r_deg - gripped_wp["r_grab_deg"])

            for wp in workpieces:
                cx, cy, cz = wp["x_m"], wp["y_m"], wp["z_m"]
                ang = wp["angle_deg"]
                cls_id = wp["cls"]
                centers.append([cx, cy, cz])
                # Electrolytic capacitor: 24 x 12 x 12 mm; NON_ELCO reject block: 18 x 18 x 12 mm
                half_sizes.append([0.009, 0.009, 0.006] if cls_id == 0 else [0.012, 0.006, 0.006])
                rotations.append(rr.RotationAxisAngle(axis=[0.0, 0.0, 1.0], degrees=ang))
                colors.append(
                    COL_Z if cls_id == 1 else (COL_AMBER if cls_id == 2 else COL_RED)
                )
                labels.append(f"#{wp['id']} {wp['label']} ({ang % 360:.0f}°)")
                if cls_id in (1, 2):
                    # Bright white cathode polarity stripe at +X local end of the capacitor
                    rad = math.radians(ang)
                    sx = cx + 0.009 * math.cos(rad)
                    sy = cy + 0.009 * math.sin(rad)
                    stripe_centers.append([sx, sy, cz + 0.0005])
                    stripe_half_sizes.append([0.0032, 0.0062, 0.0062])
                    stripe_rotations.append(rr.RotationAxisAngle(axis=[0.0, 0.0, 1.0], degrees=ang))

        if centers:
            rr.log(
                "/gantry3d/moving/capacitors",
                rr.Boxes3D(
                    centers=centers,
                    half_sizes=half_sizes,
                    rotations=rotations,
                    colors=colors,
                    labels=labels,
                    fill_mode="solid",
                ),
            )
        if stripe_centers:
            rr.log(
                "/gantry3d/moving/capacitor_stripes",
                rr.Boxes3D(
                    centers=stripe_centers,
                    half_sizes=stripe_half_sizes,
                    rotations=stripe_rotations,
                    colors=[[248, 250, 252]] * len(stripe_centers),
                    fill_mode="solid",
                ),
            )

    def stderr_reader() -> None:
        nonlocal tel_samples, last_sim_t_s, min_tip_z_m, he2_saw_high, he2_saw_fall, trail
        assert proc.stderr is not None
        try:
            for raw in proc.stderr:
                line = raw.strip()
                if not line:
                    continue
                if line.startswith("SIL_TEL,"):
                    parts = line.split(",")
                    if len(parts) < 13:
                        continue
                    t_s = int(parts[1]) / 1000.0
                    st = int(parts[2])
                    x_mm = int(parts[3]) / X_STEPS_PER_MM
                    z_mm = int(parts[4]) / Z_STEPS_PER_MM
                    r_deg = int(parts[5]) / R_STEPS_PER_DEG
                    vac = int(parts[6])
                    plc_rdy = int(parts[7])
                    cap = int(parts[8])
                    noncap = int(parts[9])
                    plc_in = int(parts[10])
                    if noncap == 1:
                        he2_saw_high = True
                    elif he2_saw_high and noncap == 0:
                        he2_saw_fall = True
                    last_sim_t_s = t_s
                    tel_samples += 1

                    with rr_lock:
                        rr.set_time("sil_time", duration=t_s)
                        rr.log("/plots/kinematics/X_mm", rr.Scalars(x_mm))
                        rr.log("/plots/kinematics/Z_mm", rr.Scalars(z_mm))
                        rr.log("/plots/kinematics/R_deg", rr.Scalars(r_deg))
                        rr.log("/plots/fsm/state", rr.Scalars(float(st)))
                        rr.log("/plots/io/vacuum", rr.Scalars(float(vac)))
                        rr.log("/plots/io/cap_relay", rr.Scalars(float(cap)))
                        rr.log("/plots/io/noncap_relay", rr.Scalars(float(noncap)))
                        rr.log("/plots/io/plc_in", rr.Scalars(float(plc_in)))
                        rr.log("/plots/io/plc_ready", rr.Scalars(float(plc_rdy)))

                        x_ref = float(cad_meta["x_ref_mm"])
                        z_ref = float(cad_meta["z_ref_mm"])
                        piv = cad_meta["pivots_m"]
                        tip_ref = cad_meta["nozzle_tip_ref_m"]

                        dy_m = (x_mm - x_ref) * 1e-3
                        dz_m = -(z_mm - z_ref) * 1e-3
                        lead_rad = -(z_mm / Z_MM_PER_REV) * 2.0 * math.pi

                        rr.log(
                            "/gantry3d/z_leadscrew",
                            rr.Transform3D(
                                translation=piv["z_leadscrew"],
                                rotation=rr.RotationAxisAngle(axis=[0.0, 0.0, 1.0], radians=lead_rad),
                            ),
                        )
                        rr.log("/gantry3d/z_boom", rr.Transform3D(translation=[0.0, 0.0, dz_m]))
                        rr.log("/gantry3d/x_saddle", rr.Transform3D(translation=[0.0, dy_m, dz_m]))
                        rr.log(
                            "/gantry3d/x_saddle/r_pinion",
                            rr.Transform3D(
                                translation=piv["r_pinion"],
                                rotation=rr.RotationAxisAngle(axis=[0.0, 0.0, 1.0], degrees=r_deg),
                            ),
                        )
                        rr.log(
                            "/gantry3d/x_saddle/r_nozzle",
                            rr.Transform3D(
                                translation=piv["r_nozzle"],
                                rotation=rr.RotationAxisAngle(axis=[0.0, 0.0, 1.0], degrees=-r_deg),
                            ),
                        )

                        tip = [tip_ref[0], tip_ref[1] + dy_m, tip_ref[2] + dz_m]
                        if tip[2] < min_tip_z_m:
                            min_tip_z_m = tip[2]
                        log_workpieces_3d(
                            t_s,
                            tip,
                            r_deg,
                            vac,
                            float(cad_meta["belt_bounds_m"]["max"][2]),
                        )
                        trail.append(tip)
                        if len(trail) > 120:
                            trail = trail[-120:]
                        if len(trail) >= 2:
                            rr.log(
                                "/gantry3d/moving/trail",
                                rr.LineStrips3D([trail], colors=[COL_CYAN if vac else COL_AMBER], radii=[0.0022]),
                            )
                        rr.log(
                            "/gantry3d/moving/nozzle_tip",
                            rr.Points3D(
                                [tip],
                                colors=[COL_CYAN if vac else COL_AMBER],
                                radii=[0.006 if vac else 0.004],
                                labels=[f"{STATE_NAMES.get(st, str(st))} | X={x_mm:.1f} Z={z_mm:.1f} R={r_deg:.0f}°"],
                            ),
                        )
                        rr.log(
                            "/gantry3d/moving/relays",
                            rr.Boxes3D(
                                centers=[
                                    [-0.78, 0.08, -0.084],
                                    [-0.78, 0.12, -0.084],
                                    [-0.78, 0.16, -0.084],
                                    [-0.78, 0.20, -0.084],
                                ],
                                sizes=[[0.020, 0.026, 0.014]] * 4,
                                colors=[
                                    COL_CYAN if vac else COL_OFF,
                                    COL_Z if cap else COL_OFF,
                                    COL_RED if noncap else COL_OFF,
                                    COL_X if plc_rdy else COL_OFF,
                                ],
                                labels=["VAC", "CAP", "NON_CAP", "PLC_RDY"],
                                fill_mode="solid",
                            ),
                        )
                else:
                    with rr_lock:
                        rr.set_time("sil_time", duration=time.monotonic() - t0_wall)
                        rr.log("/events", rr.TextLog(line))
        except Exception as exc:  # noqa: BLE001 - propagate any reader-thread error to main thread
            reader_err.append(exc)

    reader_t: threading.Thread | None = None
    results_summary: list[tuple[int, str, float, float, int, bool]] = []
    with tempfile.TemporaryDirectory() as td:
        csv_path = Path(td) / "stm32_diag.csv"
        guard = XSafetyGuard(belt_x_min_mm=2.4, belt_x_max_mm=191.9, belt_margin_mm=5.0, x_offset_mm=10.0)
        tracker = ConveyorTracker(inspection_line_y=0.5, flow_dir="down")
        uart: KoneksiUART | None = None
        try:
            ready_line = proc.stdout.readline().strip()
            if not ready_line.startswith("SIL_READY port="):
                raise RuntimeError(f"xz_firmware_sim failed to start: {ready_line!r}")
            port = int(ready_line.split("=", 1)[1])
            url = f"socket://127.0.0.1:{port}"
            print(f"[SIL-UI] Connected to {sim_bin.name} on {url} (speed_scale={speed_scale}x)")

            reader_t = threading.Thread(target=stderr_reader, daemon=True)
            reader_t.start()
            uart = KoneksiUART(port=url, csv_path=csv_path, timeout=20.0)
            # Wait for UNHOMED heartbeat, then HOME
            deadline = time.monotonic() + 5.0
            while uart.receiver is None or uart.receiver.last_status_bits is None:
                if proc.poll() is not None or time.monotonic() >= deadline:
                    raise RuntimeError("Timed out or simulator exited waiting for startup STATUS heartbeat")
                time.sleep(0.05)
            with rr_lock:
                rr.set_time("sil_time", duration=time.monotonic() - t0_wall)
                rr.log("/events", rr.TextLog("[HOST] Boot UNHOMED -> sending binary HOME (0x04)"))
            if not uart.kirim_home():
                raise RuntimeError("HOME command admission rejected by UART link")
            deadline = time.monotonic() + 12.0
            while not uart.is_ready:
                if proc.poll() is not None or time.monotonic() >= deadline:
                    raise RuntimeError("Timed out or simulator exited waiting for READY after HOME")
                time.sleep(0.05)
            with rr_lock:
                rr.set_time("sil_time", duration=time.monotonic() - t0_wall)
                rr.log("/events", rr.TextLog("[HOST] STM32 READY (HOMED X+Z)"))

            objs = [
                (0, 200, 85.0, 1, 1.5, 0.0, "GOOD"),
                (30, 320, 115.0, 2, 180.0, 180.0, "REVERSED"),
                (60, 440, 145.0, 0, 45.0, 0.0, "NON_ELCO"),
            ]
            sent_meta: list[tuple[int, str, float, float]] = []

            for f in range(90):
                frame = np.full((480, 640, 3), 22, dtype=np.uint8)
                cv2.line(frame, (0, 240), (640, 240), (255, 200, 0), 2)
                cv2.putText(frame, "INSPECTION LINE (y=0.5)", (12, 232), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (255, 200, 0), 1)
                dets = []
                for sf, cx, gx, cls_id, ang, corr, label in objs:
                    if sf <= f < sf + 25:
                        cy = 140 + (f - sf) * 10
                        bgr = (60, 210, 90) if cls_id == 1 else ((30, 175, 255) if cls_id == 2 else (60, 70, 245))
                        cv2.rectangle(frame, (cx - 22, cy - 28), (cx + 22, cy + 28), bgr, -1)
                        cv2.putText(frame, f"{label} {ang:.0f}d", (cx - 45, cy - 34), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (240, 240, 240), 1)
                        dets.append({
                            "bbox": (cx - 22, cy - 28, cx + 22, cy + 28),
                            "class_id": cls_id,
                            "class_name": label,
                            "angle": ang,
                            "deviation": 0.0 if cls_id != 2 else 180.0,
                            "servo_correction": corr,
                            "uart_msg": "",
                        })
                with rr_lock:
                    rr.set_time("sil_time", duration=time.monotonic() - t0_wall)
                    rr.log("/camera/frame", rr.Image(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)))

                for item in tracker.update(dets, frame_height=480):
                    gx = next(o[2] for o in objs if o[6] == item["class_name"])
                    dec = guard.evaluate(gx)
                    assert dec.allowed and dec.x_machine_mm is not None
                    wait_dl = time.monotonic() + 15.0
                    while uart.has_inflight_pick:
                        if proc.poll() is not None or time.monotonic() >= wait_dl:
                            raise RuntimeError("Timed out or simulator exited while waiting for in-flight pick")
                        time.sleep(0.05)
                    oid = 900 + len(sent_meta) + 1
                    is_non_elco = item["class_id"] == 0
                    x_ref_m = float(cad_meta["x_ref_mm"])
                    tip_y_ref = float(cad_meta["nozzle_tip_ref_m"][1])
                    belt_z_top = float(cad_meta["belt_bounds_m"]["max"][2])
                    part_y_m = tip_y_ref + (dec.x_machine_mm - x_ref_m) * 1e-3
                    wp_rec: dict[str, Any] = {
                        "id": oid,
                        "label": item["class_name"],
                        "cls": item["class_id"],
                        "x_m": cam_x_m,
                        "y_m": part_y_m,
                        "z_m": belt_z_top + 0.006,
                        "base_angle_deg": float(item["angle"]),
                        "angle_deg": float(item["angle"]),
                        "r_grab_deg": 0.0,
                        "state": "PASS_THROUGH" if is_non_elco else "ON_BELT",
                        "t_last": last_sim_t_s,
                    }
                    with wp_lock:
                        workpieces.append(wp_rec)
                    admitted = uart.kirim_deteksi(
                        oid, item["class_id"], dec.x_machine_mm, 50.0, item["angle"], item["servo_correction"], force=True
                    )
                    if not admitted:
                        with wp_lock:
                            workpieces.remove(wp_rec)
                        raise RuntimeError(f"UART admission rejected for obj={oid} ({item['class_name']})")
                    sent_meta.append((oid, item["class_name"], dec.x_machine_mm, item["servo_correction"]))
                    with rr_lock:
                        rr.set_time("sil_time", duration=time.monotonic() - t0_wall)
                        if is_non_elco:
                            rr.log("/events", rr.TextLog(
                                f"[HOST] NON_ELCO obj={oid} X={dec.x_machine_mm:.1f}mm -> pulse HE2 (non_cap), pass-through"
                            ))
                        else:
                            rr.log("/events", rr.TextLog(
                                f"[HOST] PICK obj={oid} {item['class_name']} X={dec.x_machine_mm:.1f}mm corr={item['servo_correction']:.1f}°"
                            ))
                time.sleep(0.03)

            deadline = time.monotonic() + 15.0
            while uart.has_inflight_pick:
                if proc.poll() is not None or time.monotonic() >= deadline:
                    raise RuntimeError("Timed out or simulator exited before final pick completed")
                time.sleep(0.05)
            # Keep recording until PASS_THROUGH parts clear the pick station and HE2 rises & falls
            pass_dl = time.monotonic() + 6.0
            passed = False
            while time.monotonic() < pass_dl:
                with wp_lock:
                    pass_wps = [w for w in workpieces if w["state"] == "PASS_THROUGH"]
                    passed = bool(pass_wps) and all(w["x_m"] < -0.58 for w in pass_wps)
                if passed and he2_saw_high and he2_saw_fall:
                    break
                time.sleep(0.05)
            if not (passed and he2_saw_high and he2_saw_fall):
                raise RuntimeError(
                    f"Incomplete NON_ELCO pass-through capture (passed={passed}, "
                    f"he2_high={he2_saw_high}, he2_fall={he2_saw_fall})"
                )
            with wp_lock:
                cap_wps = [w for w in workpieces if w["cls"] in (1, 2)]
                unplaced = [w["id"] for w in cap_wps if w["state"] != "PLACED"]
            if len(cap_wps) != 2 or unplaced:
                raise RuntimeError(
                    f"Capacitor workpieces did not complete grip+place in viewer "
                    f"(count={len(cap_wps)}, unplaced={unplaced})"
                )
            time.sleep(0.15)
        finally:
            if uart is not None:
                uart.tutup()
            proc.terminate()
            try:
                proc.wait(timeout=3.0)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait(timeout=3.0)
            if reader_t is not None:
                reader_t.join(timeout=5.0)
                if reader_t.is_alive():
                    raise RuntimeError("Telemetry reader thread did not stop before finalizing recording")
            if reader_err:
                raise reader_err[0]

        with csv_path.open("r", encoding="utf-8") as fh:
            rows = list(csv.DictReader(fh))
        seen = {int(r["obj_id"]): int(r["status_bits"]) for r in rows if r.get("record_type") == "129"}
        for oid, label, xm, corr in sent_meta:
            if oid not in seen:
                raise RuntimeError(f"Missing COMMAND_RESULT diagnostic record for obj_id={oid} ({label})")
            bits = seen[oid]
            ok = command_succeeded(bits)
            if not ok:
                raise RuntimeError(f"COMMAND_RESULT failed for obj_id={oid} ({label}): status_bits=0x{bits:08X}")
            results_summary.append((oid, label, xm, corr, bits, ok))

    md_lines = [
        "# C11 `xz_firmware` SIL End-to-End Scorecard\n",
        f"- **Telemetry Samples Logged:** `{tel_samples}` @ `40 Hz` (`speed_scale={speed_scale:.1f}x`)",
        "- **3D CAD Digital Twin:** `Full Hardware (Conveyor + Optimal Manipulator, 6 GLBs)`",
        "- **Camera Source:** Synthetic 90-frame conveyor sequence (no YOLO weights)\n",
        "| `obj_id` | Class | `X_machine` | `corr` | `status_bits` | Result |",
        "|---:|---|---:|---:|---|---|",
    ]
    for oid, label, xm, corr, bits, _ok in results_summary:
        tag = "HE2 PASS-THROUGH" if label == "NON_ELCO" else "PASS"
        md_lines.append(f"| `{oid}` | `{label}` | `{xm:.1f} mm` | `{corr:.1f}°` | `0x{bits:08X}` | **{tag}** |")
    rr.log("/summary", rr.TextDocument("\n".join(md_lines), media_type=rr.MediaType.MARKDOWN), static=True)
    rr.disconnect()
    belt_z = float(cad_meta["belt_bounds_m"]["max"][2])
    print(
        f"[SIL-UI] Saved Rerun recording: {out_rrd} ({tel_samples} telemetry frames, "
        f"min_nozzle_tip_z={min_tip_z_m:.5f} m vs belt_top_z={belt_z:.5f} m)"
    )

    if spawn:
        rerun_exe = shutil.which("rerun")
        if rerun_exe:
            subprocess.Popen([rerun_exe, str(out_rrd)])
            print(f"[SIL-UI] Launched Rerun viewer: {rerun_exe} {out_rrd}")
        else:
            print("[SIL-UI] `rerun` binary not found on PATH; open the .rrd file manually.")


def main() -> None:
    ap = argparse.ArgumentParser(description="Run C11 xz_firmware SIL and open 3D CAD Rerun UI.")
    ap.add_argument("--sim-bin", type=Path, default=DEFAULT_SIM_BIN, help="Path to xz_firmware_sim executable")
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT_RRD, help="Output .rrd path")
    ap.add_argument("--speed-scale", type=float, default=3.0, help="Simulated axis speed multiplier (default: 3.0)")
    ap.add_argument("--no-spawn", action="store_true", help="Do not launch the Rerun GUI automatically")
    args = ap.parse_args()
    run_sil_demo(args.sim_bin, args.out, args.speed_scale, spawn=not args.no_spawn)


if __name__ == "__main__":
    main()
