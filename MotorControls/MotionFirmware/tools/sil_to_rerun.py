# /// script
# requires-python = ">=3.10"
# dependencies = [
#   "rerun-sdk==0.39.0",
#   "numpy>=2.0",
#   "opencv-python-headless>=4.8",
#   "pyserial>=3.5",
# ]
# ///
"""Interactive 3D CAD Rerun UI for the closed-loop C11 xz_firmware + FP0H PLC SIL.

Spawns `xz_firmware_sim` with `--external-plc` (exact production C11 `xz_core`
library), steps the exact 17-rung Panasonic FP0H-C32T ladder simulator
(`fp0h_ladder_sim.py`) in lockstep with `SIL_TEL`, drives conveyor motion
strictly from `O_Conv` (`Y003`), animates 3D pneumatic sorting Cylinders A
(`Y001` Non-Cap) & B (`Y002` Cap), and logs synchronized kinematics, camera
frames, PLC I/O, cylinder strokes, and sorting scorecard to a Rerun `.rrd`.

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
from typing import Any, TypedDict


class VisionScenario(TypedDict):
    start_frame: int
    scenario_id: str
    label: str
    cls_id: int
    x_mm: float
    cx_px: int
    angle_deg: float
    corr_deg: float
    yolo_conf: float
    yolo_ms: float
    angle_ms: float
    total_ms: float
    snap_path: Path | None

import cv2
import numpy as np
import rerun as rr
import rerun.blueprint as rrb

REPO_ROOT = Path(__file__).resolve().parents[3]
TOOLS_DIR = Path(__file__).resolve().parent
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
DEFAULT_VISION_QUAL_DIR = (
    REPO_ROOT
    / "docs"
    / "testing"
    / "records"
    / "vision_system_full_qualification_20261219"
)

for _p in (str(VISION_SRC), str(DIAG_PKG_SRC), str(TOOLS_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from fp0h_ladder_sim import FP0HLadderSim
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

DEFAULT_PNEU_CFG: dict[str, Any] = {
    "belt_speed_mps": 0.16,
    "sensor2_x_m": -0.450,
    "cyl_a": {
        "label": "Cylinder A (Y001 Non-Cap)",
        "x_m": -0.850,
        "push_axis": [0.0, 1.0, 0.0],
        "stroke_m": 0.180,
        "paddle_face_y_retracted_m": 0.045,
        "paddle_z_center_m": 0.071,
    },
    "cyl_b": {
        "label": "Cylinder B (Y002 Cap)",
        "x_m": -1.010,
        "push_axis": [0.0, 1.0, 0.0],
        "stroke_m": 0.180,
        "paddle_face_y_retracted_m": 0.045,
        "paddle_z_center_m": 0.071,
    },
}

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
COL_GREEN_DIM = [34, 120, 74]
COL_OFF = [51, 65, 85]
COL_SLATE = [71, 85, 105]


def get_pneumatic_cfg(cad_meta: dict[str, Any]) -> dict[str, Any]:
    """Read pneumatic cylinder contract from pivots.json with locked defaults."""
    raw = cad_meta.get("pneumatic_cylinders")
    if not isinstance(raw, dict):
        return DEFAULT_PNEU_CFG
    cfg = {
        "belt_speed_mps": float(raw.get("belt_speed_mps", DEFAULT_PNEU_CFG["belt_speed_mps"])),
        "sensor2_x_m": float(raw.get("sensor2_x_m", DEFAULT_PNEU_CFG["sensor2_x_m"])),
        "cyl_a": {**DEFAULT_PNEU_CFG["cyl_a"], **raw.get("cyl_a", {})},
        "cyl_b": {**DEFAULT_PNEU_CFG["cyl_b"], **raw.get("cyl_b", {})},
    }
    return cfg


def build_blueprint(vision_source: str = "replay-20261219") -> rrb.Blueprint:
    cam_title = (
        "Conveyor Camera (Real 20261219 Live Qualification Replay)"
        if vision_source == "replay-20261219"
        else "Conveyor Camera & Tracker (Synthetic Frames)"
    )
    return rrb.Blueprint(
        rrb.Horizontal(
            rrb.Vertical(
                rrb.Spatial3DView(
                    origin="/gantry3d",
                    name="Full Hardware 3D CAD Digital Twin (Conveyor + XZ + Pneumatic Cylinders A/B)",
                    background=rrb.Background(color=[16, 20, 30]),
                    eye_controls=rrb.EyeControls3D(
                        position=[-1.55, 1.25, 0.96],
                        look_target=[-0.62, 0.16, 0.12],
                        eye_up=[0.0, 0.0, 1.0],
                    ),
                ),
                rrb.Tabs(
                    rrb.TextDocumentView(origin="/summary", name="SIL Run Scorecard"),
                    rrb.TextLogView(origin="/events", name="UART, PLC Ladder & FSM Timeline"),
                    active_tab=0,
                ),
                row_shares=[0.66, 0.34],
            ),
            rrb.Vertical(
                rrb.Spatial2DView(
                    origin="/camera",
                    name=cam_title,
                ),
                rrb.Tabs(
                    rrb.TimeSeriesView(
                        origin="/plots/plc",
                        name="FP0H-C32T PLC I/O (O_Conv, O_PG11, I_Sens2, O_SilA, O_SilB)",
                    ),
                    rrb.TimeSeriesView(
                        origin="/plots/cylinders",
                        name="Pneumatic Cylinder Strokes (mm)",
                    ),
                    active_tab=0,
                ),
                rrb.Tabs(
                    rrb.TimeSeriesView(
                        origin="/plots/kinematics",
                        name="C11 Plant Positions — X / Z (mm) & R (deg)",
                    ),
                    rrb.TimeSeriesView(
                        origin="/plots/rtt_vel",
                        name="RTT-20261210 Bench Velocity (mm/s)",
                    ),
                    rrb.TimeSeriesView(
                        origin="/plots/rtt_err",
                        name="RTT-20261210 AS5600 Tracking Error (µm)",
                    ),
                    rrb.TimeSeriesView(
                        origin="/plots/rtt_sg4",
                        name="RTT-20261210 StallGuard4 Load",
                    ),
                    active_tab=0,
                ),
                rrb.TimeSeriesView(
                    origin="/plots/fsm",
                    name="xz_sequencer FSM State (0..17)",
                ),
                rrb.TimeSeriesView(
                    origin="/plots/io",
                    name="J64 Relays (VAC / CAP / NON_CAP / PLC_READY) & PG11",
                ),
                row_shares=[0.28, 0.20, 0.18, 0.16, 0.18],
            ),
            column_shares=[0.54, 0.46],
        ),
        collapse_panels=True,
    )


def load_vision_replay_scenarios(vision_dir: Path) -> list[VisionScenario]:
    """Load real recorded VisionSystem scenarios from poses_live_rc/*.csv + snapshots_live_rc/*.png."""
    poses_dir = vision_dir / "poses_live_rc"
    snaps_dir = vision_dir / "snapshots_live_rc"
    if not poses_dir.is_dir():
        raise FileNotFoundError(f"Vision qualification directory missing: {poses_dir}")

    scenarios: list[VisionScenario] = []
    for idx, csv_file in enumerate(sorted(poses_dir.glob("S*.csv"))):
        with csv_file.open("r", encoding="utf-8") as fh:
            rows = list(csv.DictReader(fh))
        det_rows = [r for r in rows if r.get("detected") == "1"]
        if not det_rows:
            continue
        # Use a steady mid-capture sample where the 5-frame circular median filter has settled
        row = det_rows[len(det_rows) // 2]
        scenario_id = row["scenario_id"]
        cls_id = int(row["yolo_class_id"])
        x_mm = float(row["x_mm"])
        ang = float(row["angle_cmed5_deg"]) % 360.0
        if cls_id in (0, 1):
            corr = 0.0
        else:
            # Qualification reference orientation is 180 deg (S02_Benar_180deg);
            # shortest-arc CCW correction so (ang - corr) % 360 == 180 deg.
            corr = ((ang - 180.0 + 180.0) % 360.0) - 180.0
        snap_path = snaps_dir / f"{scenario_id}_annotated.png"
        if not snap_path.is_file():
            snap_path = snaps_dir / f"{scenario_id}_raw.png"
        scenarios.append({
            "start_frame": idx * 30,
            "scenario_id": scenario_id,
            "label": scenario_id,
            "cls_id": cls_id,
            "x_mm": x_mm,
            "cx_px": round(max(30.0, min(610.0, (x_mm / 195.0) * 600.0 + 20.0))),
            "angle_deg": ang,
            "corr_deg": round(corr, 2),
            "yolo_conf": float(row["yolo_conf"]),
            "yolo_ms": float(row["yolo_ms"]),
            "angle_ms": float(row["angle_ms"]),
            "total_ms": float(row["total_ms"]),
            "snap_path": snap_path if snap_path.is_file() else None,
        })
    if not scenarios:
        raise RuntimeError(f"No detected scenarios found in {poses_dir}")
    return scenarios


def get_bin_target(cad_meta: dict[str, Any], key: str, cylinder_x: float) -> tuple[float, float, float, float]:
    """Landing X/Y, floor Z and inner lip Y in meters; support pre-bin CAD exports."""
    bins = cad_meta.get("sorting_bins")
    target = bins.get(key) if isinstance(bins, dict) else None
    if not isinstance(target, dict):
        target = {}

    def datum(name: str, default: float) -> float:
        value = target.get(name)
        return float(value) if isinstance(value, (int, float)) and math.isfinite(value) else default

    return (datum("x_m", cylinder_x), datum("y_center_m", 0.345),
            datum("floor_z_m", -0.0285), datum("entry_y_m", 0.274))


def log_static_cad(cad_dir: Path) -> tuple[dict[str, Any] | None, bool, bool]:
    """Log static Full_System CAD assets, bins, PLC chassis, and check piston GLBs."""
    rr.log("/gantry3d", rr.ViewCoordinates.RIGHT_HAND_Z_UP, static=True)
    if not all((cad_dir / name).exists() for name in FULL_GLB_FILES):
        return None, False, False
    meta = json.loads((cad_dir / "pivots.json").read_text(encoding="utf-8"))

    rr.log("/gantry3d/static_system", rr.Asset3D(path=cad_dir / "static_system.glb"), static=True)
    rr.log("/gantry3d/z_leadscrew/mesh", rr.Asset3D(path=cad_dir / "z_leadscrew.glb"), static=True)
    rr.log("/gantry3d/z_boom/mesh", rr.Asset3D(path=cad_dir / "z_boom.glb"), static=True)
    rr.log("/gantry3d/x_saddle/mesh", rr.Asset3D(path=cad_dir / "x_saddle.glb"), static=True)
    rr.log("/gantry3d/x_saddle/r_pinion/mesh", rr.Asset3D(path=cad_dir / "r_pinion.glb"), static=True)
    rr.log("/gantry3d/x_saddle/r_nozzle/mesh", rr.Asset3D(path=cad_dir / "r_nozzle.glb"), static=True)

    has_cyl_a_glb = (cad_dir / "cyl_a_piston.glb").is_file()
    has_cyl_b_glb = (cad_dir / "cyl_b_piston.glb").is_file()
    if has_cyl_a_glb:
        rr.log("/gantry3d/cyl_a_piston/mesh", rr.Asset3D(path=cad_dir / "cyl_a_piston.glb"), static=True)
    else:
        print(f"[SIL-UI] WARNING: {cad_dir / 'cyl_a_piston.glb'} missing; using proxy paddle for Cyl A")
    if has_cyl_b_glb:
        rr.log("/gantry3d/cyl_b_piston/mesh", rr.Asset3D(path=cad_dir / "cyl_b_piston.glb"), static=True)
    else:
        print(f"[SIL-UI] WARNING: {cad_dir / 'cyl_b_piston.glb'} missing; using proxy paddle for Cyl B")

    # Soft-limit workspace box at the exact nozzle tip pick plane (X = -0.450 m)
    tip = meta["nozzle_tip_ref_m"]
    x_ref = float(meta["x_ref_mm"])
    z_ref = float(meta["z_ref_mm"])
    nx = tip[0]
    y0 = tip[1] + (10.0 - x_ref) * 1e-3
    y1 = tip[1] + (213.5 - x_ref) * 1e-3
    z_top = tip[2] - (104.6 - z_ref) * 1e-3
    z_bot = tip[2] - (139.6 - z_ref) * 1e-3
    rr.log(
        "/gantry3d/static/soft_limits",
        rr.LineStrips3D(
            [[[nx, y0, z_bot], [nx, y1, z_bot], [nx, y1, z_top], [nx, y0, z_top], [nx, y0, z_bot]]],
            colors=[[52, 211, 153]],
            radii=[0.002],
        ),
        static=True,
    )

    # SKR Octopus Pro V1.1 relay-status board on the deck beside the manipulator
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
    # Panasonic FP0H-C32T PLC chassis block alongside the SKR Octopus PCB
    rr.log(
        "/gantry3d/static/fp0h_plc",
        rr.Boxes3D(
            centers=[[-0.95, 0.14, -0.088]],
            sizes=[[0.12, 0.16, 0.024]],
            colors=[[30, 41, 59]],
            labels=["Panasonic FP0H-C32T PLC (17-Rung Ladder)"],
            fill_mode="solid",
        ),
        static=True,
    )
    return meta, has_cyl_a_glb, has_cyl_b_glb


def _log_series_styles() -> None:
    rr.log("/plots/kinematics/X_mm", rr.SeriesLines(colors=[COL_X], names=["X (mm)"]), static=True)
    rr.log("/plots/kinematics/Z_mm", rr.SeriesLines(colors=[COL_Z], names=["Z depth (mm)"]), static=True)
    rr.log("/plots/kinematics/R_deg", rr.SeriesLines(colors=[COL_R], names=["R angle (deg)"]), static=True)
    rr.log("/plots/fsm/state", rr.SeriesLines(colors=[COL_AMBER], names=["xz_state_t"]), static=True)

    rr.log("/plots/io/vacuum", rr.SeriesLines(colors=[COL_CYAN], names=["Vacuum (J64)"]), static=True)
    rr.log("/plots/io/cap_relay", rr.SeriesLines(colors=[COL_Z], names=["CAP Relay (HE0)"]), static=True)
    rr.log("/plots/io/noncap_relay", rr.SeriesLines(colors=[COL_RED], names=["NON_CAP Relay (HE2)"]), static=True)
    rr.log("/plots/io/plc_in", rr.SeriesLines(colors=[COL_AMBER], names=["PLC PG11 IN"]), static=True)
    rr.log("/plots/io/plc_ready", rr.SeriesLines(colors=[COL_X], names=["PLC_READY OUT (HE3)"]), static=True)

    rr.log("/plots/plc/O_Conv_Y003", rr.SeriesLines(colors=[COL_Z], names=["O_Conv (Y003)"]), static=True)
    rr.log("/plots/plc/O_PG11_Y004", rr.SeriesLines(colors=[COL_AMBER], names=["O_PG11 (Y004)"]), static=True)
    rr.log("/plots/plc/I_Sens2_X1", rr.SeriesLines(colors=[COL_CYAN], names=["I_Sens2 (X1)"]), static=True)
    rr.log("/plots/plc/O_SilA_Y001", rr.SeriesLines(colors=[COL_RED], names=["O_SilA (Y001 NonCap)"]), static=True)
    rr.log("/plots/plc/O_SilB_Y002", rr.SeriesLines(colors=[COL_X], names=["O_SilB (Y002 Cap)"]), static=True)

    rr.log("/plots/cylinders/cyl_a_mm", rr.SeriesLines(colors=[COL_RED], names=["Cyl A Stroke (mm)"]), static=True)
    rr.log("/plots/cylinders/cyl_b_mm", rr.SeriesLines(colors=[COL_X], names=["Cyl B Stroke (mm)"]), static=True)

    rr.log("/plots/rtt_vel/X_vel_mm_s", rr.SeriesLines(colors=[COL_X], names=["X vel (mm/s)"]), static=True)
    rr.log("/plots/rtt_vel/Z_vel_mm_s", rr.SeriesLines(colors=[COL_Z], names=["Z vel (mm/s)"]), static=True)
    rr.log("/plots/rtt_err/X_err_um", rr.SeriesLines(colors=[COL_X], names=["X AS5600 err (µm)"]), static=True)
    rr.log("/plots/rtt_err/Z_err_um", rr.SeriesLines(colors=[COL_Z], names=["Z AS5600 err (µm)"]), static=True)
    rr.log("/plots/rtt_sg4/X_sg4", rr.SeriesLines(colors=[COL_X], names=["X SG4"]), static=True)
    rr.log("/plots/rtt_sg4/Z_sg4", rr.SeriesLines(colors=[COL_Z], names=["Z SG4"]), static=True)


def run_sil_demo(
    sim_bin: Path,
    out_rrd: Path,
    speed_scale: float,
    spawn: bool,
    plant_profile: str = "rtt-20261210",
    vision_source: str = "replay-20261219",
    vision_dir: Path = DEFAULT_VISION_QUAL_DIR,
) -> None:
    if not sim_bin.is_file():
        raise FileNotFoundError(
            f"SIL binary not found at {sim_bin}. Build it first with:\n"
            "  cmake -S MotorControls/MotionFirmware/Apps/xz_firmware/tests "
            "-B MotorControls/MotionFirmware/build/host-xz-tests -G Ninja -DCMAKE_C_COMPILER=clang\n"
            "  cmake --build MotorControls/MotionFirmware/build/host-xz-tests --target xz_firmware_sim"
        )

    out_rrd.parent.mkdir(parents=True, exist_ok=True)
    rr.init("xz_manipulator_c11_plc_sil", spawn=False)
    rr.save(str(out_rrd))
    rr.send_blueprint(build_blueprint(vision_source=vision_source))

    cad_meta, has_cyl_a_glb, has_cyl_b_glb = log_static_cad(FULL_SYSTEM_GLB_DIR)
    if cad_meta is None:
        raise RuntimeError(
            f"Required 3D CAD assets missing in {FULL_SYSTEM_GLB_DIR}; run export_rerun_glbs.py first"
        )
    pneu = get_pneumatic_cfg(cad_meta)
    belt_speed_mps = float(pneu["belt_speed_mps"])
    sensor2_x_m = float(pneu["sensor2_x_m"])
    cyl_a_cfg = pneu["cyl_a"]
    cyl_b_cfg = pneu["cyl_b"]
    cyl_a_x_m = float(cyl_a_cfg["x_m"])
    cyl_b_x_m = float(cyl_b_cfg["x_m"])
    bin_a = get_bin_target(cad_meta, "bin_a", cyl_a_x_m)
    bin_b = get_bin_target(cad_meta, "bin_b", cyl_b_x_m)
    part_half_h = 0.006
    cyl_a_stroke_max = float(cyl_a_cfg["stroke_m"])
    cyl_b_stroke_max = float(cyl_b_cfg["stroke_m"])
    cyl_a_face0_y = float(cyl_a_cfg["paddle_face_y_retracted_m"])
    cyl_b_face0_y = float(cyl_b_cfg["paddle_face_y_retracted_m"])
    cyl_a_z = float(cyl_a_cfg["paddle_z_center_m"])
    cyl_b_z = float(cyl_b_cfg["paddle_z_center_m"])
    belt_y_min = float(cad_meta["belt_bounds_m"]["min"][1])
    belt_y_max = float(cad_meta["belt_bounds_m"]["max"][1])
    belt_z_top = float(cad_meta["belt_bounds_m"]["max"][2])

    _log_series_styles()

    cmd = [
        str(sim_bin),
        "--port",
        "0",
        "--speed-scale",
        f"{speed_scale:.2f}",
        "--plant-profile",
        plant_profile,
        "--external-plc",
        "--plc-trigger-timeout-ms",
        "30000",
        "--telemetry-ms",
        "25",
    ]
    proc = subprocess.Popen(
        cmd,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        bufsize=1,
    )
    assert proc.stdin is not None and proc.stdout is not None and proc.stderr is not None

    rr_lock = threading.Lock()
    stdin_lock = threading.Lock()
    plc = FP0HLadderSim()
    plc_lock = threading.Lock()

    prev_pg11_sent: bool | None = None
    last_sim_t_ms: int | None = None
    plc_accum_ms = 0.0
    plc_time_s = 0.0
    tel_samples = 0
    min_tip_z_m = float("inf")
    reader_err: list[Exception] = []
    trail: list[list[float]] = []

    workpieces: list[dict[str, Any]] = []
    wp_lock = threading.Lock()
    prev_vac = 0
    gripped_wp: dict[str, Any] | None = None
    cam_x_m = -0.0345
    cyl_a_stroke_m = 0.0
    cyl_b_stroke_m = 0.0
    cyl_speed_mps = 0.45  # realistic pneumatic cylinder speed (~0.40 s for 180 mm stroke)

    def send_plc_level(level: bool) -> None:
        nonlocal prev_pg11_sent
        if prev_pg11_sent is level:
            return
        prev_pg11_sent = level
        with stdin_lock:
            if proc.poll() is None and proc.stdin is not None:
                try:
                    proc.stdin.write(f"PLC {1 if level else 0}\n")
                    proc.stdin.flush()
                except OSError:
                    pass

    def step_workpieces_and_cylinders(
        dt_s: float, tip: list[float], r_deg: float, vac: int, emit_rr: bool = True
    ) -> bool:
        """Advance belt (gated by O_Conv), cylinders, collisions, and bin drops.

        Returns True if any ON_BELT workpiece is currently tripping Sensor 2 (X1).
        """
        nonlocal prev_vac, gripped_wp, cyl_a_stroke_m, cyl_b_stroke_m
        part_half_y = 0.009
        paddle_half_x = 0.020  # 40 mm wide paddle face along X
        part_z_belt = belt_z_top + part_half_h

        with plc_lock:
            conv_on = plc.O_Conv
            sil_a_on = plc.O_SilA
            sil_b_on = plc.O_SilB

        # Smooth pneumatic piston strokes (0 -> stroke_m)
        if sil_a_on:
            cyl_a_stroke_m = min(cyl_a_stroke_max, cyl_a_stroke_m + cyl_speed_mps * dt_s)
        else:
            cyl_a_stroke_m = max(0.0, cyl_a_stroke_m - cyl_speed_mps * dt_s)

        if sil_b_on:
            cyl_b_stroke_m = min(cyl_b_stroke_max, cyl_b_stroke_m + cyl_speed_mps * dt_s)
        else:
            cyl_b_stroke_m = max(0.0, cyl_b_stroke_m - cyl_speed_mps * dt_s)

        paddle_a_y = cyl_a_face0_y + cyl_a_stroke_m
        paddle_b_y = cyl_b_face0_y + cyl_b_stroke_m

        centers: list[list[float]] = []
        half_sizes: list[list[float]] = []
        rotations: list[rr.RotationAxisAngle] = []
        colors: list[list[int]] = []
        labels: list[str] = []
        stripe_centers: list[list[float]] = []
        stripe_half_sizes: list[list[float]] = []
        stripe_rotations: list[rr.RotationAxisAngle] = []
        sens2_hit = False

        with wp_lock:
            # 1. Advance parts on belt ONLY when O_Conv (Y003) is ON
            for wp in workpieces:
                st = wp["state"]
                if st in ("ON_BELT", "PLACED"):
                    if conv_on:
                        wp["x_m"] = max(-1.18, wp["x_m"] - belt_speed_mps * dt_s)
                    wp["z_m"] = part_z_belt
                    if st == "ON_BELT" and abs(wp["x_m"] - sensor2_x_m) <= 0.018:
                        sens2_hit = True
                elif st in ("PUSHED_BY_A", "PUSHED_BY_B"):
                    py = paddle_a_y if st == "PUSHED_BY_A" else paddle_b_y
                    if wp["y_m"] < belt_y_max - 0.010:
                        wp["y_m"] = max(wp["y_m"], py + part_half_y)
                        continue
                    # Model inertial travel across the pan before the part clears
                    # the inner lip. Only then can it descend into the CAD bin.
                    x, y, floor_z, entry_y = bin_a if st == "PUSHED_BY_A" else bin_b
                    step = 0.38 * dt_s
                    wp["x_m"] += max(-step, min(step, x - wp["x_m"]))
                    wp["y_m"] = min(y, wp["y_m"] + step)
                    if wp["y_m"] >= entry_y + part_half_y:
                        wp["z_m"] = max(floor_z + part_half_h, wp["z_m"] - 0.55 * dt_s)
                    if wp["y_m"] == y and wp["z_m"] == floor_z + part_half_h:
                        wp["state"] = "IN_BIN_A" if st == "PUSHED_BY_A" else "IN_BIN_B"

            # 2. Vacuum grip/release by boom nozzle
            if vac == 1 and prev_vac == 0 and gripped_wp is None:
                candidates = [
                    w
                    for w in workpieces
                    if w["state"] == "ON_BELT" and abs(w["x_m"] - tip[0]) <= 0.06
                ]
                if candidates:
                    gripped_wp = candidates[0]
                    gripped_wp["state"] = "GRIPPED"
                    gripped_wp["r_grab_deg"] = r_deg
            elif vac == 0 and prev_vac == 1 and gripped_wp is not None:
                gripped_wp["state"] = "PLACED"
                gripped_wp["x_m"] = tip[0]
                gripped_wp["y_m"] = tip[1]
                gripped_wp["z_m"] = part_z_belt
                gripped_wp["angle_deg"] = gripped_wp["base_angle_deg"] - (r_deg - gripped_wp["r_grab_deg"])
                gripped_wp = None
            prev_vac = vac

            if gripped_wp is not None:
                gripped_wp["x_m"] = tip[0]
                gripped_wp["y_m"] = tip[1]
                gripped_wp["z_m"] = max(part_z_belt, tip[2] - part_half_h)
                gripped_wp["angle_deg"] = gripped_wp["base_angle_deg"] - (r_deg - gripped_wp["r_grab_deg"])

            # 3. Check cylinder paddle contact with aligned belt parts (actual half-width overlap)
            for wp in workpieces:
                if wp["state"] not in ("ON_BELT", "PLACED"):
                    continue
                part_half_x = 0.009 if wp["cls"] == 0 else 0.012
                reach_x = paddle_half_x + part_half_x
                if sil_a_on and abs(wp["x_m"] - cyl_a_x_m) <= reach_x and paddle_a_y >= (wp["y_m"] - part_half_y):
                    wp["state"] = "PUSHED_BY_A"
                    wp["sorted_by"] = "Cyl A (Y001)"
                elif sil_b_on and abs(wp["x_m"] - cyl_b_x_m) <= reach_x and paddle_b_y >= (wp["y_m"] - part_half_y):
                    wp["state"] = "PUSHED_BY_B"
                    wp["sorted_by"] = "Cyl B (Y002)"

            for wp in workpieces:
                cx, cy, cz = wp["x_m"], wp["y_m"], wp["z_m"]
                ang = wp["angle_deg"]
                cls_id = wp["cls"]
                centers.append([cx, cy, cz])
                half_sizes.append([0.009, 0.009, part_half_h] if cls_id == 0 else [0.012, 0.006, part_half_h])
                rotations.append(rr.RotationAxisAngle(axis=[0.0, 0.0, 1.0], degrees=ang))
                colors.append(
                    COL_Z if cls_id == 1 else (COL_AMBER if cls_id == 2 else COL_RED)
                )
                labels.append(f"#{wp['id']} {wp['label']} [{wp['state']}] ({ang % 360:.0f}°)")
                if cls_id in (1, 2):
                    rad = math.radians(ang)
                    sx = cx + 0.009 * math.cos(rad)
                    sy = cy + 0.009 * math.sin(rad)
                    stripe_centers.append([sx, sy, cz + 0.0005])
                    stripe_half_sizes.append([0.0032, 0.0062, 0.0062])
                    stripe_rotations.append(rr.RotationAxisAngle(axis=[0.0, 0.0, 1.0], degrees=ang))

        if not emit_rr:
            return sens2_hit

        # Animate 3D pneumatic pistons
        if has_cyl_a_glb:
            rr.log("/gantry3d/cyl_a_piston", rr.Transform3D(translation=[0.0, cyl_a_stroke_m, 0.0]))
        else:
            rr.log(
                "/gantry3d/moving/cyl_a_proxy",
                rr.Boxes3D(
                    centers=[[cyl_a_x_m, paddle_a_y - 0.008, cyl_a_z]],
                    sizes=[[0.040, 0.016, 0.030]],
                    colors=[COL_RED if sil_a_on else COL_SLATE],
                    labels=[f"Cyl A Paddle ({cyl_a_stroke_m*1e3:.0f}mm)"],
                    fill_mode="solid",
                ),
            )

        if has_cyl_b_glb:
            rr.log("/gantry3d/cyl_b_piston", rr.Transform3D(translation=[0.0, cyl_b_stroke_m, 0.0]))
        else:
            rr.log(
                "/gantry3d/moving/cyl_b_proxy",
                rr.Boxes3D(
                    centers=[[cyl_b_x_m, paddle_b_y - 0.008, cyl_b_z]],
                    sizes=[[0.040, 0.016, 0.030]],
                    colors=[COL_X if sil_b_on else COL_SLATE],
                    labels=[f"Cyl B Paddle ({cyl_b_stroke_m*1e3:.0f}mm)"],
                    fill_mode="solid",
                ),
            )

        # Sensor 2 photoelectric beam across belt at X = -0.450 m
        rr.log(
            "/gantry3d/moving/sensor2_beam",
            rr.LineStrips3D(
                [[[sensor2_x_m, belt_y_min, belt_z_top + 0.012], [sensor2_x_m, belt_y_max, belt_z_top + 0.012]]],
                colors=[COL_RED if sens2_hit else COL_GREEN_DIM],
                radii=[0.003 if sens2_hit else 0.0015],
            ),
        )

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
        return sens2_hit

    def stderr_reader() -> None:
        nonlocal tel_samples, last_sim_t_ms, plc_accum_ms, plc_time_s, min_tip_z_m, trail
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
                    t_ms = int(parts[1])
                    if last_sim_t_ms is None:
                        dt_wall_ms = 0.0
                    else:
                        dt_wall_ms = max(0.0, float(t_ms - last_sim_t_ms))
                    last_sim_t_ms = t_ms
                    # Scale ladder & conveyor time by speed_scale, then execute exact 10 ms
                    # fixed PLC scan substeps to match FP0H_Conveyor_Fixed.ldtest verbatim.
                    plc_accum_ms += dt_wall_ms * speed_scale

                    st = int(parts[2])
                    x_mm = int(parts[3]) / X_STEPS_PER_MM
                    z_mm = int(parts[4]) / Z_STEPS_PER_MM
                    r_deg = int(parts[5]) / R_STEPS_PER_DEG
                    vac = int(parts[6])
                    plc_rdy = int(parts[7])
                    cap = int(parts[8])
                    noncap = int(parts[9])
                    plc_in = int(parts[10])
                    xv_mms = float(parts[13]) if len(parts) >= 19 else 0.0
                    zv_mms = float(parts[14]) if len(parts) >= 19 else 0.0
                    x_err_um = float(parts[15]) if len(parts) >= 19 else 0.0
                    z_err_um = float(parts[16]) if len(parts) >= 19 else 0.0
                    x_sg4 = float(parts[17]) if len(parts) >= 19 else 0.0
                    z_sg4 = float(parts[18]) if len(parts) >= 19 else 0.0
                    tel_samples += 1

                    x_ref = float(cad_meta["x_ref_mm"])
                    z_ref = float(cad_meta["z_ref_mm"])
                    piv = cad_meta["pivots_m"]
                    tip_ref = cad_meta["nozzle_tip_ref_m"]
                    dy_m = (x_mm - x_ref) * 1e-3
                    dz_m = -(z_mm - z_ref) * 1e-3
                    lead_rad = -(z_mm / Z_MM_PER_REV) * 2.0 * math.pi
                    tip = [tip_ref[0], tip_ref[1] + dy_m, tip_ref[2] + dz_m]
                    if tip[2] < min_tip_z_m:
                        min_tip_z_m = tip[2]

                    with rr_lock:
                        snap: dict[str, bool] | None = None
                        while plc_accum_ms >= 10.0:
                            plc_accum_ms -= 10.0
                            plc_time_s += 0.010
                            sens2_hit = step_workpieces_and_cylinders(
                                0.010, tip, r_deg, vac, emit_rr=False
                            )
                            with plc_lock:
                                plc.I_Cap = bool(cap)
                                plc.I_NonCap = bool(noncap)
                                plc.I_MCU_Rdy = bool(plc_rdy)
                                plc.I_Vac = bool(vac)
                                plc.I_Sens2 = sens2_hit
                                plc.step(10.0)
                                snap = plc.snapshot()
                            send_plc_level(snap["O_PG11"])

                        if snap is None:
                            with plc_lock:
                                snap = plc.snapshot()

                        rr.set_time("sil_time", duration=plc_time_s)
                        step_workpieces_and_cylinders(0.0, tip, r_deg, vac, emit_rr=True)

                        # Log telemetry & PLC plots
                        rr.log("/plots/kinematics/X_mm", rr.Scalars(x_mm))
                        rr.log("/plots/kinematics/Z_mm", rr.Scalars(z_mm))
                        rr.log("/plots/kinematics/R_deg", rr.Scalars(r_deg))
                        rr.log("/plots/fsm/state", rr.Scalars(float(st)))

                        rr.log("/plots/io/vacuum", rr.Scalars(float(vac)))
                        rr.log("/plots/io/cap_relay", rr.Scalars(float(cap)))
                        rr.log("/plots/io/noncap_relay", rr.Scalars(float(noncap)))
                        rr.log("/plots/io/plc_in", rr.Scalars(float(plc_in)))
                        rr.log("/plots/io/plc_ready", rr.Scalars(float(plc_rdy)))

                        rr.log("/plots/plc/O_Conv_Y003", rr.Scalars(1.0 if snap["O_Conv"] else 0.0))
                        rr.log("/plots/plc/O_PG11_Y004", rr.Scalars(1.0 if snap["O_PG11"] else 0.0))
                        rr.log("/plots/plc/I_Sens2_X1", rr.Scalars(1.0 if snap["I_Sens2"] else 0.0))
                        rr.log("/plots/plc/O_SilA_Y001", rr.Scalars(1.0 if snap["O_SilA"] else 0.0))
                        rr.log("/plots/plc/O_SilB_Y002", rr.Scalars(1.0 if snap["O_SilB"] else 0.0))

                        rr.log("/plots/cylinders/cyl_a_mm", rr.Scalars(cyl_a_stroke_m * 1e3))
                        rr.log("/plots/cylinders/cyl_b_mm", rr.Scalars(cyl_b_stroke_m * 1e3))

                        if len(parts) >= 19:
                            rr.log("/plots/rtt_vel/X_vel_mm_s", rr.Scalars(xv_mms))
                            rr.log("/plots/rtt_vel/Z_vel_mm_s", rr.Scalars(zv_mms))
                            rr.log("/plots/rtt_err/X_err_um", rr.Scalars(x_err_um))
                            rr.log("/plots/rtt_err/Z_err_um", rr.Scalars(z_err_um))
                            rr.log("/plots/rtt_sg4/X_sg4", rr.Scalars(x_sg4))
                            rr.log("/plots/rtt_sg4/Z_sg4", rr.Scalars(z_sg4))

                        # Log 3D CAD manipulator transforms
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
                        # SKR Octopus J64 relay LEDs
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
                        # Panasonic FP0H-C32T PLC I/O LEDs (X0..X4 left column, Y000..Y004 right column)
                        plc_y_slots = [0.08, 0.11, 0.14, 0.17, 0.20]
                        x_states = [
                            ("X0:Cap", snap["I_Cap"], COL_Z),
                            ("X1:S2", snap["I_Sens2"], COL_CYAN),
                            ("X2:NCap", snap["I_NonCap"], COL_RED),
                            ("X3:Rdy", snap["I_MCU_Rdy"], COL_X),
                            ("X4:Vac", snap["I_Vac"], COL_CYAN),
                        ]
                        y_states = [
                            ("Y0:Vac", snap["O_Vac"], COL_CYAN),
                            ("Y1:SilA", snap["O_SilA"], COL_RED),
                            ("Y2:SilB", snap["O_SilB"], COL_X),
                            ("Y3:Conv", snap["O_Conv"], COL_Z),
                            ("Y4:PG11", snap["O_PG11"], COL_AMBER),
                        ]
                        led_centers = [[-0.92, yy, -0.070] for yy in plc_y_slots] + [
                            [-0.98, yy, -0.070] for yy in plc_y_slots
                        ]
                        led_colors = [c if on else COL_OFF for _, on, c in x_states] + [
                            c if on else COL_OFF for _, on, c in y_states
                        ]
                        led_labels = [lbl for lbl, _, _ in x_states] + [lbl for lbl, _, _ in y_states]
                        rr.log(
                            "/gantry3d/moving/plc_leds",
                            rr.Boxes3D(
                                centers=led_centers,
                                sizes=[[0.016, 0.016, 0.010]] * len(led_centers),
                                colors=led_colors,
                                labels=led_labels,
                                fill_mode="solid",
                            ),
                        )
                else:
                    with rr_lock:
                        rr.set_time("sil_time", duration=plc_time_s)
                        rr.log("/events", rr.TextLog(line))
        except Exception as exc:  # noqa: BLE001 - propagate any reader-thread error to main thread
            reader_err.append(exc)

    def wait_for_plc_idle(timeout_s: float = 25.0) -> None:
        dl = time.monotonic() + timeout_s
        while time.monotonic() < dl:
            if proc.poll() is not None:
                raise RuntimeError("Simulator exited unexpectedly while waiting for PLC cycle completion")
            with plc_lock:
                idle = (not plc.M_Active) and (not plc.M_Cap) and (not plc.M_NonCap) and plc.O_Conv
            if idle:
                return
            time.sleep(0.04)
        raise RuntimeError("Timed out waiting for FP0H ladder cycle to clear (M_Active/M_Cap/M_NonCap)")

    reader_t: threading.Thread | None = None
    results_summary: list[tuple[int, str, int, float, float, float, float, float, float, float, int, bool, str]] = []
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
            print(
                f"[SIL-UI] Connected to {sim_bin.name} (--external-plc, plant={plant_profile}, "
                f"vision={vision_source}) on {url} (speed_scale={speed_scale}x)"
            )

            reader_t = threading.Thread(target=stderr_reader, daemon=True)
            reader_t.start()
            uart = KoneksiUART(port=url, csv_path=csv_path, timeout=20.0)

            deadline = time.monotonic() + 5.0
            while uart.receiver is None or uart.receiver.last_status_bits is None:
                if proc.poll() is not None or time.monotonic() >= deadline:
                    raise RuntimeError("Timed out or simulator exited waiting for startup STATUS heartbeat")
                time.sleep(0.05)
            with rr_lock:
                rr.set_time("sil_time", duration=plc_time_s)
                rr.log("/events", rr.TextLog("[HOST] Boot UNHOMED -> sending binary HOME (0x04)"))
            if not uart.kirim_home():
                raise RuntimeError("HOME command admission rejected by UART link")
            home_timeout_s = max(15.0, 26.0 / max(0.2, speed_scale) + 5.0)
            deadline = time.monotonic() + home_timeout_s
            while not uart.is_ready:
                if proc.poll() is not None or time.monotonic() >= deadline:
                    raise RuntimeError("Timed out or simulator exited waiting for READY after HOME")
                time.sleep(0.05)
            with rr_lock:
                rr.set_time("sil_time", duration=plc_time_s)
                rr.log("/events", rr.TextLog("[HOST] STM32 READY (HOMED X+Z); FP0H PLC continuous feed running"))

            scenarios: list[VisionScenario]
            if vision_source == "replay-20261219":
                scenarios = load_vision_replay_scenarios(vision_dir)
            else:
                # Synthetic multi-quadrant benchmark sequence
                synth_objs = [
                    (0,   317,  95.0, 1,   2.0,    0.0, "GOOD"),
                    (30,  120,  22.0, 2,  37.0,  +37.0, "SKEW_+37"),
                    (60,  526, 172.0, 2, 128.5, +128.5, "DIAG_+128"),
                    (90,  453, 145.0, 0,  54.0,    0.0, "NON_ELCO"),
                    (120, 371, 115.0, 2, 180.0, +180.0, "REVERSED"),
                    (150, 174,  42.0, 2, 222.0, -138.0, "OBLIQ_-138"),
                    (180, 499, 162.0, 2, 294.5,  -65.5, "TILT_-65"),
                ]
                scenarios = [
                    {
                        "start_frame": sf,
                        "scenario_id": lbl,
                        "label": lbl,
                        "cls_id": cls_id,
                        "x_mm": gx,
                        "cx_px": cx,
                        "angle_deg": ang,
                        "corr_deg": corr,
                        "yolo_conf": 1.0,
                        "yolo_ms": 0.0,
                        "angle_ms": 0.0,
                        "total_ms": 0.0,
                        "snap_path": None,
                    }
                    for sf, cx, gx, cls_id, ang, corr, lbl in synth_objs
                ]

            snap_cache: dict[str, np.ndarray] = {}
            for sc in scenarios:
                sp = sc["snap_path"]
                if sp is not None:
                    img = cv2.imread(str(sp))
                    if img is not None:
                        snap_cache[sc["label"]] = cv2.resize(img, (640, 480), interpolation=cv2.INTER_AREA)

            sc_by_label = {sc["label"]: sc for sc in scenarios}
            sent_meta: list[tuple[int, str, int, float, float, float, float, float]] = []
            guard_rejected: list[tuple[str, float, str]] = []

            for f in range(len(scenarios) * 30):
                active_sc = next(
                    (sc for sc in scenarios if sc["start_frame"] <= f < sc["start_frame"] + 25),
                    None,
                )
                if active_sc is not None and active_sc["label"] in snap_cache:
                    frame = snap_cache[active_sc["label"]].copy()
                    cv2.rectangle(frame, (0, 0), (640, 34), (16, 20, 30), -1)
                    hud = (
                        f"REAL 20261219 | {active_sc['label']} | conf={active_sc['yolo_conf']:.2f} "
                        f"| cmed5={active_sc['angle_deg']:.1f}d | lat={active_sc['total_ms']:.1f}ms"
                    )
                    cv2.putText(frame, hud, (8, 22), cv2.FONT_HERSHEY_SIMPLEX, 0.44, (56, 189, 248), 1)
                else:
                    frame = np.full((480, 640, 3), 22, dtype=np.uint8)
                cv2.line(frame, (0, 240), (640, 240), (255, 200, 0), 2)
                cv2.putText(frame, "INSPECTION LINE (y=0.5)", (12, 232), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (255, 200, 0), 1)
                dets = []
                for sc in scenarios:
                    sf = sc["start_frame"]
                    if sf <= f < sf + 25:
                        cx = sc["cx_px"]
                        cls_id = sc["cls_id"]
                        ang = sc["angle_deg"]
                        corr = sc["corr_deg"]
                        label = sc["label"]
                        cy = 140 + (f - sf) * 10
                        if label not in snap_cache:
                            bgr = (60, 210, 90) if cls_id == 1 else ((30, 175, 255) if cls_id == 2 else (60, 70, 245))
                            if cls_id == 0:
                                box = cv2.boxPoints(((float(cx), float(cy)), (36.0, 36.0), float(ang)))
                                cv2.fillConvexPoly(frame, np.asarray(box, dtype=np.int32), bgr)
                            else:
                                box = cv2.boxPoints(((float(cx), float(cy)), (52.0, 26.0), float(ang)))
                                cv2.fillConvexPoly(frame, np.asarray(box, dtype=np.int32), bgr)
                                rad = math.radians(ang)
                                scx = cx + 19.0 * math.cos(rad)
                                scy = cy + 19.0 * math.sin(rad)
                                sbox = cv2.boxPoints(((scx, scy), (12.0, 26.0), float(ang)))
                                cv2.fillConvexPoly(frame, np.asarray(sbox, dtype=np.int32), (248, 250, 252))
                            cv2.putText(
                                frame,
                                f"{label} {ang:.1f}d (R{corr:+.1f}d)",
                                (max(4, cx - 65), cy - 34),
                                cv2.FONT_HERSHEY_SIMPLEX,
                                0.44,
                                (240, 240, 240),
                                1,
                            )
                        dets.append({
                            "bbox": (cx - 26, cy - 26, cx + 26, cy + 26),
                            "class_id": cls_id,
                            "class_name": label,
                            "angle": ang,
                            "deviation": abs(corr),
                            "servo_correction": corr,
                            "uart_msg": "",
                        })
                with rr_lock:
                    rr.set_time("sil_time", duration=plc_time_s)
                    rr.log("/camera/frame", rr.Image(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)))

                for item in tracker.update(dets, frame_height=480):
                    sc = sc_by_label[item["class_name"]]
                    gx = float(sc["x_mm"])
                    dec = guard.evaluate(gx)
                    if not dec.allowed or dec.x_machine_mm is None:
                        guard_rejected.append((item["class_name"], gx, dec.reason))
                        with rr_lock:
                            rr.set_time("sil_time", duration=plc_time_s)
                            rr.log(
                                "/events",
                                rr.TextLog(
                                    f"[HOST] XSafetyGuard REJECTED {item['class_name']} "
                                    f"(belt X={gx:.2f} mm: {dec.reason})"
                                ),
                            )
                        continue

                    # Model real measured Vision inference latency (scaled by speed_scale)
                    if sc["total_ms"] > 0.0:
                        time.sleep((sc["total_ms"] * 1e-3) / max(0.2, speed_scale))

                    # Pace parts so each completes its full closed-loop PLC + Cylinder cycle cleanly
                    wait_dl = time.monotonic() + 25.0
                    while uart.has_inflight_pick:
                        if proc.poll() is not None or time.monotonic() >= wait_dl:
                            raise RuntimeError("Timed out or simulator exited while waiting for in-flight pick")
                        time.sleep(0.05)
                    wait_for_plc_idle(timeout_s=25.0)

                    oid = 900 + len(sent_meta) + 1
                    is_non_elco = item["class_id"] == 0
                    x_ref_m = float(cad_meta["x_ref_mm"])
                    tip_y_ref = float(cad_meta["nozzle_tip_ref_m"][1])
                    part_y_m = tip_y_ref + (dec.x_machine_mm - x_ref_m) * 1e-3
                    wp_rec: dict[str, Any] = {
                        "id": oid,
                        "label": item["class_name"],
                        "cls": item["class_id"],
                        "x_m": cam_x_m,
                        "y_m": part_y_m,
                        "z_m": belt_z_top + part_half_h,
                        "base_angle_deg": float(item["angle"]),
                        "angle_deg": float(item["angle"]),
                        "r_grab_deg": 0.0,
                        "state": "ON_BELT",
                        "sorted_by": "pending",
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
                    sent_meta.append((
                        oid,
                        item["class_name"],
                        int(item["class_id"]),
                        dec.x_machine_mm,
                        float(item["angle"]),
                        float(item["servo_correction"]),
                        float(sc["yolo_conf"]),
                        float(sc["total_ms"]),
                    ))
                    with rr_lock:
                        rr.set_time("sil_time", duration=plc_time_s)
                        if is_non_elco:
                            rr.log("/events", rr.TextLog(
                                f"[HOST] NON_ELCO obj={oid} {item['class_name']} X={dec.x_machine_mm:.1f}mm -> HE2 (X2) -> Cyl A (Y001) Bin A"
                            ))
                        else:
                            rr.log("/events", rr.TextLog(
                                f"[HOST] PICK obj={oid} {item['class_name']} X={dec.x_machine_mm:.1f}mm corr={item['servo_correction']:.1f}° -> Cyl B (Y002) Bin B"
                            ))
                time.sleep(0.025)

            # Wait for final part's STM32 pick + full FP0H ladder cycle + bin drop
            deadline = time.monotonic() + 25.0
            while uart.has_inflight_pick:
                if proc.poll() is not None or time.monotonic() >= deadline:
                    raise RuntimeError("Timed out or simulator exited before final pick completed")
                time.sleep(0.05)
            wait_for_plc_idle(timeout_s=25.0)
            # Let last pushed part settle in bin
            settle_dl = time.monotonic() + 3.0
            while time.monotonic() < settle_dl:
                with wp_lock:
                    if all(w["state"] in ("IN_BIN_A", "IN_BIN_B") for w in workpieces):
                        break
                time.sleep(0.05)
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
        with wp_lock:
            wp_by_id = {w["id"]: w for w in workpieces}
        bin_failures: list[str] = []
        for oid, label, cls_id, xm, init_ang, corr, conf, lat_ms in sent_meta:
            if oid not in seen:
                raise RuntimeError(f"Missing COMMAND_RESULT diagnostic record for obj_id={oid} ({label})")
            bits = seen[oid]
            cmd_ok = command_succeeded(bits)
            if not cmd_ok:
                raise RuntimeError(f"COMMAND_RESULT failed for obj_id={oid} ({label}): status_bits=0x{bits:08X}")
            wp = wp_by_id[oid]
            final_ang = float(wp["angle_deg"]) % 360.0
            expected_ang = (init_ang - corr) % 360.0
            ang_err = ((final_ang - expected_ang + 180.0) % 360.0) - 180.0
            final_disp = 0.0 if abs(final_ang - 360.0) < 0.05 else final_ang
            is_non_cap = cls_id == 0
            expected_bin = "IN_BIN_A" if is_non_cap else "IN_BIN_B"
            expected_cyl = "Cyl A (Y001)" if is_non_cap else "Cyl B (Y002)"
            x, y, floor_z, _ = bin_a if is_non_cap else bin_b
            landed = (wp["x_m"], wp["y_m"], wp["z_m"])
            target = (x, y, floor_z + part_half_h)
            bin_ok = (wp["state"] == expected_bin and wp["sorted_by"] == expected_cyl
                      and math.dist(landed, target) < 1e-6)
            ang_ok = abs(ang_err) <= 0.5
            if not bin_ok:
                bin_failures.append(
                    f"obj={oid} ({label}): got {wp['sorted_by']} -> {wp['state']}, "
                    f"at {landed}, expected {expected_cyl} -> {expected_bin} at {target}"
                )
            if not ang_ok:
                bin_failures.append(
                    f"obj={oid} ({label}): placed angle residual {ang_err:+.2f} deg exceeds +-0.5 deg "
                    f"(final={final_disp:.1f}, expected={expected_ang:.1f})"
                )
            results_summary.append(
                (oid, label, cls_id, xm, init_ang, corr, final_disp, ang_err, conf, lat_ms, bits, cmd_ok and bin_ok and ang_ok, f"{wp['sorted_by']} -> {wp['state']}")
            )

    md_lines = [
        "# C11 `xz_firmware` + FP0H-C32T Ladder Closed-Loop SIL Scorecard\n",
        f"- **Vision Source:** `{vision_source}` (`{vision_dir.name if vision_source == 'replay-20261219' else 'synthetic'}`)",
        f"- **Manipulator Plant Profile:** `{plant_profile}` (`rtt_assembled_full_diagnostics_20261210` trapezoidal X/Z/R + AS5600 err + SG4)" if plant_profile == "rtt-20261210" else f"- **Manipulator Plant Profile:** `{plant_profile}`",
        f"- **Telemetry Samples Logged:** `{tel_samples}` @ `40 Hz` (`speed_scale={speed_scale:.1f}x`, `plc_time={plc_time_s:.1f} s`, fixed `10 ms` PLC scan)",
        f"- **Pneumatic GLBs Loaded:** `cyl_a_piston.glb={has_cyl_a_glb}`, `cyl_b_piston.glb={has_cyl_b_glb}`",
        f"- **Belt / Stations:** `v={belt_speed_mps:.2f} m/s` | `S2={sensor2_x_m:.3f} m` | `CylA={cyl_a_x_m:.3f} m` | `CylB={cyl_b_x_m:.3f} m`",
        "- **PLC Control:** Exact 17-rung `FP0H_Conveyor_Fixed.ldt` (`--external-plc`)",
        "- **Physical Ejection Caveat:** At `180 mm` stroke the extended paddle face reaches `Y = 225.0 mm` (`14.815 mm` short of far belt edge `Y = 239.815 mm`); SIL bin transition past `Y = 229.8 mm` models inertial/chute-assisted ejection for visualization, not proof of static tip-over.\n",
        "| `obj_id` | Scenario / Class | `X_machine` | Init `angle` | `R corr` | Placed `angle` | Residual | Vision `conf / ms` | `status_bits` | Cylinder / Bin | Result |",
        "|---:|---|---:|---:|---:|---:|---:|---:|---|---|---|",
    ]
    for rej_lbl, rej_x, rej_reason in guard_rejected:
        md_lines.append(
            f"| `—` | `{rej_lbl}` | `belt {rej_x:.1f} mm` | `—` | `—` | `—` | `—` | `—` | `—` | `{rej_reason}` | **GUARD REJECTED** |"
        )
    for oid, label, cls_id, xm, init_ang, corr, final_disp, ang_err, conf, lat_ms, bits, ok, bin_info in results_summary:
        tag = ("NON-CAP SORTED" if cls_id == 0 else "CAP SORTED") if ok else "FAIL"
        md_lines.append(
            f"| `{oid}` | `{label}` | `{xm:.1f} mm` | `{init_ang:.1f}°` | `{corr:+.1f}°` | `{final_disp:.1f}°` | `{ang_err:+.2f}°` | `{conf:.2f} / {lat_ms:.1f}ms` | `0x{bits:08X}` | `{bin_info}` | **{tag}** |"
        )
    rr.log("/summary", rr.TextDocument("\n".join(md_lines), media_type=rr.MediaType.MARKDOWN), static=True)
    rr.disconnect()
    for rej_lbl, rej_x, rej_reason in guard_rejected:
        print(f"[SIL-UI]   [GUARD] {rej_lbl:22s} belt_X={rej_x:5.1f}mm -> REJECTED ({rej_reason})")
    for oid, label, cls_id, xm, init_ang, corr, final_disp, ang_err, conf, lat_ms, bits, ok, bin_info in results_summary:
        mark = "PASS" if ok else "FAIL"
        print(
            f"[SIL-UI]   [{mark}] obj={oid} {label:22s} X={xm:5.1f}mm "
            f"ang={init_ang:5.1f}deg -> corr={corr:+6.1f}deg -> final={final_disp:5.1f}deg (err={ang_err:+.2f}deg) "
            f"status=0x{bits:08X} | {bin_info}"
        )
    print(
        f"[SIL-UI] Saved Rerun recording: {out_rrd} ({tel_samples} telemetry frames, "
        f"plc_time={plc_time_s:.2f} s, min_nozzle_tip_z={min_tip_z_m:.5f} m vs belt_top_z={belt_z_top:.5f} m)"
    )
    if bin_failures:
        raise RuntimeError("Sorting bin verification failed: " + "; ".join(bin_failures))

    if spawn:
        venv_rerun = Path(sys.executable).parent / ("rerun.exe" if os.name == "nt" else "rerun")
        rerun_exe = str(venv_rerun) if venv_rerun.is_file() else shutil.which("rerun")
        if rerun_exe:
            subprocess.Popen([rerun_exe, str(out_rrd)])
            print(f"[SIL-UI] Launched Rerun viewer: {rerun_exe} {out_rrd}")
        else:
            print("[SIL-UI] `rerun` binary not found; open the .rrd file manually.")


def main() -> None:
    ap = argparse.ArgumentParser(description="Run closed-loop C11 xz_firmware + FP0H PLC SIL and open 3D CAD Rerun UI.")
    ap.add_argument("--sim-bin", type=Path, default=DEFAULT_SIM_BIN, help="Path to xz_firmware_sim executable")
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT_RRD, help="Output .rrd path")
    ap.add_argument("--speed-scale", type=float, default=2.5, help="Simulated axis & PLC speed multiplier (default: 2.5)")
    ap.add_argument(
        "--plant-profile",
        choices=("rtt-20261210", "ideal"),
        default="rtt-20261210",
        help="Manipulator plant model (default: rtt-20261210 bench-calibrated trapezoidal dynamics)",
    )
    ap.add_argument(
        "--vision-source",
        choices=("replay-20261219", "synthetic"),
        default="replay-20261219" if DEFAULT_VISION_QUAL_DIR.is_dir() else "synthetic",
        help="Camera detection source (default: replay-20261219 real qualification data)",
    )
    ap.add_argument(
        "--vision-dir",
        type=Path,
        default=DEFAULT_VISION_QUAL_DIR,
        help="Path to vision_system_full_qualification_20261219 directory",
    )
    ap.add_argument("--no-spawn", action="store_true", help="Do not launch the Rerun GUI automatically")
    args = ap.parse_args()
    run_sil_demo(
        args.sim_bin,
        args.out,
        args.speed_scale,
        spawn=not args.no_spawn,
        plant_profile=args.plant_profile,
        vision_source=args.vision_source,
        vision_dir=args.vision_dir,
    )


if __name__ == "__main__":
    main()
