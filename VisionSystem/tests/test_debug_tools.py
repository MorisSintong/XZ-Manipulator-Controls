"""Automated headless tests for VisionSystem debug & data-gathering tools."""

from __future__ import annotations

import csv
import subprocess
import sys
from pathlib import Path

import cv2
import numpy as np

VISION_ROOT = Path(__file__).resolve().parents[1]
TOOLS_DIR = VISION_ROOT / "04_Source_Code" / "tools"
LAUNCHERS_DIR = VISION_ROOT / "06_Launchers"

sys.path.insert(0, str(VISION_ROOT / "04_Source_Code"))

from tools.capture_dataset import compute_frame_metrics
from tools.debug_angle_roi import diagnose_roi
from tools.interactive_homography import (
    build_parser as build_homography_parser,
)
from tools.interactive_homography import (
    render_homography_overlay,
)
from utils.uart_protocol import PixelToConveyorMapper


def _make_synthetic_capacitor(angle_deg: float = 45.0, size: int = 140) -> np.ndarray:
    """Create a synthetic dark-body + bright-pin capacitor ROI at a known angle."""
    img = np.full((size, size, 3), 255, dtype=np.uint8)
    cx, cy = size // 2, size // 2
    rad = np.radians(angle_deg)
    # Compass convention: 0° = up (-Y), 90° = right (+X), 180° = down (+Y), 270° = left (-X)
    dx, dy = np.sin(rad), -np.cos(rad)
    p_pin = (int(cx + dx * 36), int(cy + dy * 36))
    p_tail = (int(cx - dx * 36), int(cy - dy * 36))
    cv2.line(img, p_tail, p_pin, (30, 30, 30), thickness=24)
    cv2.circle(img, p_pin, 10, (220, 220, 220), -1)
    return img


def test_capture_dataset_headless_video_and_metrics(tmp_path: Path) -> None:
    """capture_dataset.py --no-gui extracts frames from a video and logs brightness/sharpness."""
    vid_path = tmp_path / "sample.avi"
    fourcc = cv2.VideoWriter_fourcc(*"MJPG")
    writer = cv2.VideoWriter(str(vid_path), fourcc, 10.0, (160, 120))
    assert writer.isOpened()
    for i in range(6):
        frame = np.full((120, 160, 3), 40 + i * 20, dtype=np.uint8)
        cv2.rectangle(frame, (30, 30), (120, 90), (240, 240, 240), 2)
        writer.write(frame)
    writer.release()

    brightness, sharpness = compute_frame_metrics(frame)
    assert brightness > 0.0
    assert sharpness > 0.0

    out_dir = tmp_path / "out_ds"
    proc = subprocess.run(
        [
            sys.executable,
            str(TOOLS_DIR / "capture_dataset.py"),
            "--source",
            str(vid_path),
            "--output-dir",
            str(out_dir),
            "--max-frames",
            "3",
            "--interval",
            "0",
            "--no-gui",
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr
    saved_pngs = sorted(out_dir.glob("cap_*.png"))
    assert len(saved_pngs) == 3

    meta_csv = out_dir / "metadata.csv"
    assert meta_csv.exists()
    with meta_csv.open("r", encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    assert len(rows) == 3
    assert set(rows[0].keys()) >= {
        "filename",
        "timestamp_iso",
        "frame_idx",
        "width",
        "height",
        "mean_brightness",
        "sharpness_laplacian_var",
    }


def test_debug_angle_roi_valid_and_invalid(tmp_path: Path) -> None:
    """debug_angle_roi.py diagnoses valid and <5px ROIs, builds 640x960 montage and CSV."""
    valid_roi = _make_synthetic_capacitor(angle_deg=30.0)
    res_ok = diagnose_roi(valid_roi, class_name="Elco_Benar")
    assert res_ok["angle_deg"] is not None
    assert res_ok["montage"].shape == (640, 960, 3)

    tiny_roi = np.zeros((3, 3, 3), dtype=np.uint8)
    res_bad = diagnose_roi(tiny_roi, class_name="Elco_Benar")
    assert res_bad["angle_deg"] is None
    assert res_bad["status_qc"] == "UKUR GAGAL"
    assert res_bad["montage"].shape == (640, 960, 3)

    img_dir = tmp_path / "rois"
    img_dir.mkdir()
    cv2.imwrite(str(img_dir / "cap_ok.png"), valid_roi)
    cv2.imwrite(str(img_dir / "cap_tiny.png"), tiny_roi)

    out_dir = tmp_path / "debug_out"
    proc = subprocess.run(
        [
            sys.executable,
            str(TOOLS_DIR / "debug_angle_roi.py"),
            "--input",
            str(img_dir),
            "--output-dir",
            str(out_dir),
            "--no-gui",
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr
    assert (out_dir / "cap_ok_debug.png").exists()
    assert (out_dir / "cap_tiny_debug.png").exists()
    csv_path = out_dir / "angle_debug_summary.csv"
    assert csv_path.exists()
    with csv_path.open("r", encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    assert len(rows) == 2
    by_name = {r["filename"]: r for r in rows}
    assert by_name["cap_tiny.png"]["status_qc"] == "UKUR GAGAL"


def test_interactive_homography_headless_and_overlay(tmp_path: Path) -> None:
    """interactive_homography.py --no-gui calibrates, saves JSON + check PNG, and round-trips."""
    img = np.full((480, 640, 3), 30, dtype=np.uint8)
    img_path = tmp_path / "bed.png"
    cv2.imwrite(str(img_path), img)

    out_json = tmp_path / "homography.json"
    overlay_png = tmp_path / "homography_check.png"
    proc = subprocess.run(
        [
            sys.executable,
            str(TOOLS_DIR / "interactive_homography.py"),
            "--image",
            str(img_path),
            "--px",
            "100,100;500,100;520,380;80,380",
            "--mm",
            "0,0;100,0;100,70;0,70",
            "--output",
            str(out_json),
            "--overlay-out",
            str(overlay_png),
            "--no-gui",
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr
    assert out_json.exists()
    assert overlay_png.exists()

    mapper = PixelToConveyorMapper.from_homography_file(out_json)
    x_mm, y_mm = mapper.pixel_to_mm(100.0, 100.0)
    assert abs(x_mm - 0.0) < 1e-3
    assert abs(y_mm - 0.0) < 1e-3

    overlay = render_homography_overlay(
        img,
        mapper,
        [(100.0, 100.0), (500.0, 100.0), (520.0, 380.0), (80.0, 380.0)],
        [(0.0, 0.0), (100.0, 0.0), (100.0, 70.0), (0.0, 70.0)],
    )
    assert overlay.shape == img.shape


def test_new_debug_launchers_are_portable() -> None:
    """New 7_/8_/9_ launchers must use setlocal and contain no hardcoded user paths."""
    for name in (
        "7_KUMPUL_DATASET.bat",
        "8_DEBUG_SUDUT_ROI.bat",
        "9_KALIBRASI_HOMOGRAPHY.bat",
    ):
        bat = LAUNCHERS_DIR / name
        assert bat.exists(), f"Missing launcher: {name}"
        text = bat.read_text(encoding="utf-8")
        assert "setlocal" in text.lower()
        assert "C:\\Users\\" not in text
        assert "HUSEN" not in text.upper()


def test_tools_support_camera_sdk_cli_flags(tmp_path: Path) -> None:
    """Live-camera bench tools accept --camera-backend and Hikrobot MVS SDK options."""
    args = build_homography_parser().parse_args(
        [
            "--camera-backend",
            "sdk",
            "--camera-serial",
            "00DA4619026",
            "--width",
            "1280",
            "--height",
            "720",
            "--offset-x",
            "64",
            "--offset-y",
            "32",
            "--fps",
            "30",
            "--exposure",
            "5000",
            "--gain",
            "6.0",
            "--grab-strategy",
            "latest",
            "--wb-auto",
            "Off",
            "--user-set",
            "UserSet1",
        ]
    )
    assert args.camera_backend == "sdk"
    assert args.camera_serial == "00DA4619026"
    assert args.grab_strategy == "latest"
    assert args.wb_auto == "Off"
    assert args.user_set == "UserSet1"

    vid_path = tmp_path / "backend_test.avi"
    writer = cv2.VideoWriter(
        str(vid_path), cv2.VideoWriter_fourcc(*"MJPG"), 10.0, (120, 90)
    )
    assert writer.isOpened()
    for _ in range(3):
        writer.write(np.full((90, 120, 3), 80, dtype=np.uint8))
    writer.release()

    out_dir = tmp_path / "out_opencv"
    proc = subprocess.run(
        [
            sys.executable,
            str(TOOLS_DIR / "capture_dataset.py"),
            "--camera-backend",
            "opencv",
            "--source",
            str(vid_path),
            "--output-dir",
            str(out_dir),
            "--max-frames",
            "2",
            "--interval",
            "0",
            "--no-gui",
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr
    assert len(list(out_dir.glob("cap_*.png"))) == 2


def test_interactive_homography_belt_edges_and_validation(tmp_path: Path) -> None:
    """--belt-edges-px updates conveyor_belt_mm and rejects invalid/guard-incompatible edges."""
    import json

    from tools import interactive_homography as mod
    px = "100,600;500,600;900,600;100,350;500,350;900,350;100,100;500,100;900,100"
    mm = "0,0;80,0;160,0;0,50;80,50;160,50;0,100;80,100;160,100"
    out_json = tmp_path / "homography.json"

    rc = mod.main(
        [
            "--no-gui",
            "--px",
            px,
            "--mm",
            mm,
            "--belt-edges-px",
            "25,350;975,350",
            "--output",
            str(out_json),
        ]
    )
    assert rc == 0
    saved = json.loads(out_json.read_text(encoding="utf-8"))
    belt = saved["conveyor_belt_mm"]
    assert belt["x_min_mm"] == -15.0
    assert belt["x_max_mm"] == 175.0
    assert belt["measured_width_mm"] == 190.0

    # Non-finite, out-of-range, and narrow/guard-incompatible edges must be rejected (rc == 2).
    for bad_edges in ("inf,350;975,350", "1e12,350;100,350", "100,350;160,350"):
        assert (
            mod.main(
                [
                    "--no-gui",
                    "--px",
                    px,
                    "--mm",
                    mm,
                    "--belt-edges-px",
                    bad_edges,
                    "--output",
                    str(out_json),
                ]
            )
            == 2
        )

    # Guard-incompatible interval [20, 35] with preserved margin_mm=10 must raise ValueError.
    mapper = mod.PixelToConveyorMapper.from_point_correspondences(
        mod.parse_point_list(px, "px"), mod.parse_point_list(mm, "mm")
    )
    try:
        mod._compute_belt_meta(mapper, [(200.0, 350.0), (275.0, 350.0)], {"margin_mm": 10.0})
    except ValueError:
        pass
    else:
        raise AssertionError("Expected ValueError for XSafetyGuard-incompatible belt metadata")
