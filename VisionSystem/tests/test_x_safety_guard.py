"""Unit tests for the host-side 190 mm conveyor belt & XZ manipulator X-bounds safety guard."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pytest

SRC_DIR = Path(__file__).resolve().parents[1] / "04_Source_Code"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from utils.angle_calculator import (
    evaluasi_qc_dan_servo,
    gambar_anotasi,
    suppress_overlapping_boxes,
)
from utils.conveyor_tracker import ConveyorTracker
from utils.uart_protocol import (
    DEFAULT_BELT_MARGIN_MM,
    DEFAULT_BELT_X_MAX_MM,
    DEFAULT_BELT_X_MIN_MM,
    DEFAULT_MACHINE_X_MAX_MM,
    DEFAULT_MACHINE_X_MIN_MM,
    HARD_MACHINE_X_SPAN_MM,
    PixelToConveyorMapper,
    XSafetyGuard,
)

REPO_HOMOGRAPHY = Path(__file__).resolve().parents[1] / "homography.json"


def test_default_x_safety_guard_blocks_outside_190mm_belt_and_machine_limits():
    guard = XSafetyGuard()
    assert guard.safe_belt_x_min_mm == pytest.approx(DEFAULT_BELT_X_MIN_MM + DEFAULT_BELT_MARGIN_MM)
    assert guard.safe_belt_x_max_mm == pytest.approx(DEFAULT_BELT_X_MAX_MM - DEFAULT_BELT_MARGIN_MM)
    assert guard.effective_grid_x_min_mm == pytest.approx(DEFAULT_MACHINE_X_MIN_MM)
    assert guard.effective_grid_x_max_mm == pytest.approx(186.9)

    # Live bench Track #78 (-5.4 mm) and left/right rail glare must be blocked
    for bad_x in (-15.0, -5.4, 0.0, 2.4, 7.3, 9.9, 187.0, 191.9, 200.0, 225.0):
        dec = guard.evaluate(bad_x)
        assert not dec.allowed, f"Expected {bad_x} mm to be blocked, got {dec}"
        # Never silently clamp x_grid_mm or x_machine_mm
        assert dec.x_grid_mm == pytest.approx(bad_x)
        assert dec.x_machine_mm == pytest.approx(bad_x)

    # Safe interior positions (e.g. Track #34 at 80.9 mm, Track #1 at 120.8 mm) must pass
    for good_x in (10.0, 33.6, 80.9, 100.0, 120.8, 186.9):
        dec = guard.evaluate(good_x)
        assert dec.allowed, f"Expected {good_x} mm to be allowed, got {dec}"
        assert dec.reason == "ok"
        assert dec.x_machine_mm == pytest.approx(good_x)


def test_x_offset_shifts_grid_to_machine_coordinates_and_enforces_both_envelopes():
    # Example bench calibration: nozzle at P1 is X0 = 15.0 mm
    guard = XSafetyGuard(x_offset_mm=15.0)
    # Grid safe zone [7.4, 186.9] -> Machine [22.4, 201.9], fully inside [10.0, 213.5]
    assert guard.effective_grid_x_min_mm == pytest.approx(7.4)
    assert guard.effective_grid_x_max_mm == pytest.approx(186.9)

    d_ok = guard.evaluate(7.4)
    assert d_ok.allowed
    assert d_ok.x_machine_mm == pytest.approx(22.4)

    d_left_margin = guard.evaluate(7.3)
    assert not d_left_margin.allowed
    assert "kiri" in d_left_margin.reason

    # Large X0 pushes right side of belt past machine soft-limit (213.5 mm)
    assert DEFAULT_MACHINE_X_MAX_MM == pytest.approx(213.5)
    assert HARD_MACHINE_X_SPAN_MM == pytest.approx(223.5)
    guard_shifted = XSafetyGuard(x_offset_mm=35.0)
    assert guard_shifted.effective_grid_x_max_mm == pytest.approx(213.5 - 35.0)
    d_valid = guard_shifted.evaluate(178.5)  # 178.5 + 35 = 213.5 <= 213.5
    assert d_valid.allowed
    assert d_valid.x_machine_mm == pytest.approx(213.5)

    d_over = guard_shifted.evaluate(178.6)  # 178.6 + 35 = 213.6 > 213.5
    assert not d_over.allowed
    assert "soft-limit X_max" in d_over.reason


def test_x_safety_guard_rejects_non_finite_and_invalid_configs():
    guard = XSafetyGuard()
    for bad in (float("nan"), float("inf"), float("-inf")):
        dec = guard.evaluate(bad)
        assert not dec.allowed
        assert dec.reason == "non_finite_x"

    # Cannot exceed physical 223.5 mm hard-stop span
    with pytest.raises(ValueError):
        XSafetyGuard(machine_x_max_mm=HARD_MACHINE_X_SPAN_MM + 0.1)
    with pytest.raises(ValueError):
        XSafetyGuard(machine_x_min_mm=-1.0)
    with pytest.raises(ValueError):
        XSafetyGuard(belt_margin_mm=-1.0)
    with pytest.raises(ValueError):
        XSafetyGuard(belt_x_min_mm=100.0, belt_x_max_mm=100.0)
    with pytest.raises(ValueError):
        XSafetyGuard(belt_margin_mm=100.0)
    # Empty intersection between belt and machine envelope
    with pytest.raises(ValueError):
        XSafetyGuard(x_offset_mm=250.0)
    with pytest.raises(ValueError):
        XSafetyGuard(x_offset_mm=float("nan"))


def test_homography_json_conveyor_belt_metadata_and_backwards_compatibility(tmp_path: Path):
    # Real repo homography.json loads cleanly with 190 mm belt metadata and preserves RMS
    mapper = PixelToConveyorMapper.from_homography_file(REPO_HOMOGRAPHY)
    assert mapper.homography is not None
    assert mapper.homography_rms_error_mm == pytest.approx(0.115646, abs=1e-4)
    assert mapper.belt_metadata is not None
    assert mapper.belt_metadata["width_mm"] == pytest.approx(190.0)
    assert mapper.belt_metadata["x_min_mm"] == pytest.approx(2.4)
    assert mapper.belt_metadata["x_max_mm"] == pytest.approx(191.9)

    guard = XSafetyGuard.from_homography_metadata(mapper.belt_metadata)
    assert guard.evaluate(100.0).allowed
    assert not guard.evaluate(-5.4).allowed
    assert not guard.evaluate(195.0).allowed

    # CLI override takes precedence over file metadata
    guard_cli = XSafetyGuard.from_homography_metadata(
        mapper.belt_metadata, belt_margin_mm=10.0, x_offset_mm=12.0
    )
    assert guard_cli.belt_margin_mm == pytest.approx(10.0)
    assert guard_cli.x_offset_mm == pytest.approx(12.0)

    # Round-trip save/load preserves belt metadata
    saved = tmp_path / "homog_with_belt.json"
    mapper.save_homography(saved)
    reloaded = PixelToConveyorMapper.from_homography_file(saved)
    assert reloaded.belt_metadata == mapper.belt_metadata

    # Legacy JSON without conveyor_belt_mm remains 100% compatible
    legacy_path = tmp_path / "legacy_homog.json"
    legacy_path.write_text(
        json.dumps({"homography": mapper.homography.tolist(), "rms_error_mm": 0.12}),
        encoding="utf-8",
    )
    legacy_mapper = PixelToConveyorMapper.from_homography_file(legacy_path)
    assert legacy_mapper.belt_metadata is None
    assert XSafetyGuard.from_homography_metadata(legacy_mapper.belt_metadata).machine_x_max_mm == pytest.approx(
        DEFAULT_MACHINE_X_MAX_MM
    )

    # Malformed supplied conveyor_belt_mm metadata must fail closed with ValueError
    for bad_belt in (
        ["not", "a", "dict"],
        {"x_min_mm": "bad"},
        {"x_max_mm": True},
        {"margin_mm": float("nan")},
        {"x_offset_mm": float("inf")},
    ):
        bad_path = tmp_path / "bad_homog.json"
        bad_path.write_text(
            json.dumps(
                {
                    "homography": mapper.homography.tolist(),
                    "conveyor_belt_mm": bad_belt,
                },
                allow_nan=True,
            ),
            encoding="utf-8",
        )
        with pytest.raises(ValueError):
            PixelToConveyorMapper.from_homography_file(bad_path)
        with pytest.raises(ValueError):
            XSafetyGuard.from_homography_metadata(bad_belt)  # type: ignore[arg-type]


def test_gambar_anotasi_handles_out_of_x_bounds_flag():
    canvas = np.zeros((240, 320, 3), dtype=np.uint8)
    in_bounds = gambar_anotasi(
        canvas,
        (60, 80, 140, 200),
        "Kapasitor_Orientasi_Salah",
        0.85,
        180.0,
        -180.0,
        180.0,
        "SALAH (PERLU REORIENTASI)",
        "PUTAR SERVO CW 180.0°",
        pos_mm=(80.0, 67.9),
        out_of_x_bounds=False,
    )
    out = gambar_anotasi(
        canvas,
        (60, 80, 140, 200),
        "Kapasitor_Orientasi_Salah",
        0.85,
        180.0,
        -180.0,
        180.0,
        "SALAH (PERLU REORIENTASI)",
        "PUTAR SERVO CW 180.0°",
        pos_mm=(-5.4, 67.9),
        out_of_x_bounds=True,
    )
    assert out.shape == canvas.shape
    assert np.any(out != 0)
    assert not np.array_equal(out, in_bounds)


def test_tracker_class_history_rejects_single_frame_non_elco_flicker():
    tracker = ConveyorTracker(inspection_line_y=0.5, angle_window=5, flow_dir="up")
    # Capacitor moving UP (y: 160 -> 130 -> 110 -> 90 crossing y=100):
    # 3 frames detected as Elco (class 2, angle ~280 deg), then 1-frame flicker to class 0 at crossing
    frames = [
        (160, 2, 280.0),
        (130, 2, 281.0),
        (110, 2, 279.5),
        (90, 0, 0.0),
    ]
    fired = []
    for cy, cid, ang in frames:
        fired.extend(
            tracker.update(
                [
                    {
                        "bbox": (80, cy - 15, 120, cy + 15),
                        "class_id": cid,
                        "angle": ang,
                        "correction": (360.0 - ang) % 360.0,
                        "deviasi": 0.0,
                        "arah": "DIAM",
                        "status_qc": "BUKAN ELCO (REJECT)" if cid == 0 else "SALAH",
                        "aksi": "REJECT",
                    }
                ],
                frame_height=200,
                frame_width=200,
            )
        )
    assert len(fired) == 1
    assert fired[0]["class_id"] == 2
    assert fired[0]["angle"] == pytest.approx(280.0, abs=1.0)
    assert fired[0]["status_qc"] == "SALAH (PERLU REORIENTASI)"

    # Genuine Bukan_Kapasitor (all frames class 0) must stay class 0 with angle 0.0
    tracker_rej = ConveyorTracker(inspection_line_y=0.5, angle_window=5, flow_dir="up")
    fired_rej = []
    for cy in (160, 130, 110, 90):
        fired_rej.extend(
            tracker_rej.update(
                [{"bbox": (80, cy - 15, 120, cy + 15), "class_id": 0, "angle": 0.0, "correction": 0.0}],
                frame_height=200,
                frame_width=200,
            )
        )
    assert len(fired_rej) == 1
    assert fired_rej[0]["class_id"] == 0
    assert fired_rej[0]["angle"] == 0.0


def test_evaluasi_qc_pass_deadband_zeroes_correction():
    for pass_angle in (0.0, 3.0, 14.9, 345.1, 357.0):
        ang, ref, dev, kor, arah, st_qc, aksi, uart_msg = evaluasi_qc_dan_servo(
            1, "Kapasitor_Elco_Orientas_Benar", sudut_manual=pass_angle
        )
        assert ref == 0.0
        assert abs(dev) < 15.0
        assert kor == 0.0
        assert arah == "DIAM"
        assert st_qc == "BENAR (SESUAI REFERENSI)"
        assert aksi == "LANJUT KE JIG (PASS)"
        assert uart_msg.endswith(",R0.0\n")
        assert ang is not None

    for fail_angle, expected_kor in ((15.0, 345.0), (90.0, 270.0), (345.0, 15.0)):
        _, _, dev, kor, arah, st_qc, aksi, uart_msg = evaluasi_qc_dan_servo(
            2, "Kapasitor_Orientasi_Salah", sudut_manual=fail_angle
        )
        assert abs(dev) >= 15.0
        assert kor == pytest.approx(expected_kor, abs=0.1)
        assert arah.startswith("PUTAR CW")
        assert st_qc == "SALAH (PERLU REORIENTASI)"
        assert aksi == f"PUTAR SERVO CW {kor:.1f}°"
        assert f",R{kor:.1f}\n" in uart_msg


def test_suppress_overlapping_boxes_iou_and_ios_containment():
    dets = [
        ((100, 100, 300, 200), 2, 0.88),  # full capacitor box (highest conf)
        ((110, 110, 210, 190), 0, 0.64),  # nested partial Bukan_Kapasitor box (IoS=1.0, IoU=0.40)
        ((105, 102, 295, 198), 0, 0.72),  # high-IoU duplicate box
        ((400, 100, 500, 200), 1, 0.81),  # distinct separate capacitor
    ]
    kept = suppress_overlapping_boxes(dets, iou_threshold=0.45, containment_threshold=0.65)
    assert len(kept) == 2
    assert kept[0][1] == 2
    assert kept[1][1] == 1
