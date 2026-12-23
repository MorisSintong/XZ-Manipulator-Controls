"""Unit tests for capacitor body-diameter estimation and size-bucket wire encoding."""

from __future__ import annotations

import math
import sys
from pathlib import Path

import cv2
import numpy as np
import pytest

SRC_DIR = Path(__file__).resolve().parents[1] / "04_Source_Code"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from utils.angle_calculator import analisis_sudut_kontur, estimate_body_diameter_mm
from utils.conveyor_tracker import ConveyorTracker
from utils.uart_protocol import (
    SIZE_BUCKET_DEFAULT,
    SIZE_BUCKET_LARGE,
    SIZE_BUCKET_MEDIUM,
    SIZE_BUCKET_SMALL,
    PixelToConveyorMapper,
    classify_diameter_bucket,
    decode_detection_packet,
    encode_detection_packet,
    pack_class_and_size,
    unpack_class_and_size,
)
from utils.vision_command import encode_runtime_detection_packet


def _draw_synthetic_capacitor(
    canvas_size: int,
    body_diameter_px: int,
    body_length_px: int,
    lead_length_px: int,
    angle_deg: float,
    lead_spacing_ratio: float = 0.45,
) -> np.ndarray:
    """Render a lying cylindrical capacitor with two thin wire leads at any compass angle."""
    img = np.full((canvas_size, canvas_size, 3), 235, dtype=np.uint8)
    cx, cy = canvas_size // 2, canvas_size // 2
    rad = math.radians(angle_deg)
    # Compass convention: 0 deg = up (0, -1), 90 deg = right (1, 0)
    ux, uy = math.sin(rad), -math.cos(rad)
    vx, vy = -uy, ux

    half_d = body_diameter_px / 2.0
    # Body sits on negative-u side, leads extend on positive-u side
    b_start = -body_length_px * 0.65
    b_end = body_length_px * 0.35
    corners = np.array(
        [
            [cx + ux * b_start - vx * half_d, cy + uy * b_start - vy * half_d],
            [cx + ux * b_end - vx * half_d, cy + uy * b_end - vy * half_d],
            [cx + ux * b_end + vx * half_d, cy + uy * b_end + vy * half_d],
            [cx + ux * b_start + vx * half_d, cy + uy * b_start + vy * half_d],
        ],
        dtype=np.int32,
    )
    cv2.fillConvexPoly(img, corners, (35, 35, 35))

    # Two thin metallic leads extending from b_end to b_end + lead_length_px
    for offset in (-half_d * lead_spacing_ratio, half_d * lead_spacing_ratio):
        p0 = (
            round(cx + ux * b_end + vx * offset),
            round(cy + uy * b_end + vy * offset),
        )
        p1 = (
            round(cx + ux * (b_end + lead_length_px) + vx * offset),
            round(cy + uy * (b_end + lead_length_px) + vy * offset),
        )
        cv2.line(img, p0, p1, (140, 140, 140), thickness=2)
    return img


@pytest.mark.parametrize("angle_deg", [0.0, 37.0, 90.0, 142.0, 225.0])
@pytest.mark.parametrize("true_diameter_mm", [6.0, 10.0, 16.0])
def test_diameter_estimation_rotation_invariant(angle_deg: float, true_diameter_mm: float):
    px_per_mm = 5.0
    mapper = PixelToConveyorMapper(pixels_per_mm_x=px_per_mm, pixels_per_mm_y=px_per_mm)
    roi = _draw_synthetic_capacitor(
        canvas_size=260,
        body_diameter_px=round(true_diameter_mm * px_per_mm),
        body_length_px=round(true_diameter_mm * 1.8 * px_per_mm),
        lead_length_px=round(true_diameter_mm * 1.2 * px_per_mm),
        angle_deg=angle_deg,
    )
    diag = analisis_sudut_kontur(roi)
    est_mm = estimate_body_diameter_mm(diag, (100, 50), mapper)
    assert est_mm is not None
    assert abs(est_mm - true_diameter_mm) < 1.2


def test_classify_diameter_bucket_boundaries():
    assert classify_diameter_bucket(None) == SIZE_BUCKET_DEFAULT
    assert classify_diameter_bucket(0.0) == SIZE_BUCKET_DEFAULT
    assert classify_diameter_bucket(-5.0) == SIZE_BUCKET_DEFAULT
    assert classify_diameter_bucket(float("nan")) == SIZE_BUCKET_DEFAULT
    assert classify_diameter_bucket(6.3) == SIZE_BUCKET_SMALL
    assert classify_diameter_bucket(8.5) == SIZE_BUCKET_SMALL
    assert classify_diameter_bucket(10.0) == SIZE_BUCKET_MEDIUM
    assert classify_diameter_bucket(12.5) == SIZE_BUCKET_MEDIUM
    assert classify_diameter_bucket(16.0) == SIZE_BUCKET_LARGE

    with pytest.raises(ValueError):
        classify_diameter_bucket(10.0, small_max_mm=12.0, medium_max_mm=10.0)


def test_size_bucket_wire_round_trip_preserves_18_byte_frame():
    legacy = encode_detection_packet(42, 2, 110.5, 45.0, 180.0, -180.0)
    explicit_default = encode_detection_packet(
        42, 2, 110.5, 45.0, 180.0, -180.0, size_bucket=SIZE_BUCKET_DEFAULT
    )
    assert len(legacy) == 18
    assert legacy == explicit_default

    for cls_id in (0, 1, 2):
        for bucket in (0, 1, 2, 3):
            pkt = encode_runtime_detection_packet(
                100 + cls_id * 10 + bucket,
                cls_id,
                120.0,
                30.0,
                90.0,
                -90.0,
                size_bucket=bucket,
            )
            assert len(pkt) == 18
            dec = decode_detection_packet(pkt)
            assert dec is not None
            assert dec["class_id"] == cls_id
            assert dec["size_bucket"] == bucket
            assert dec["raw_class_id"] == pack_class_and_size(cls_id, bucket)
            assert unpack_class_and_size(dec["raw_class_id"]) == (cls_id, bucket)

    with pytest.raises(ValueError):
        encode_runtime_detection_packet(1, 1, 100.0, 0.0, 0.0, 0.0, size_bucket=4)


def test_motion_diagnostics_decode_command_accepts_size_buckets():
    pkg_src = Path(__file__).resolve().parents[2] / "packages" / "motion_diagnostics" / "src"
    if str(pkg_src) not in sys.path:
        sys.path.insert(0, str(pkg_src))
    from motion_diagnostics.commands import Command, decode_command

    for cls_id in (0, 1, 2):
        for bucket in (0, 1, 2, 3):
            pkt = encode_runtime_detection_packet(
                7, cls_id, 100.0, 20.0, 45.0, -45.0, size_bucket=bucket
            )
            cmd = decode_command(pkt)
            assert cmd.class_id == pack_class_and_size(cls_id, bucket)

    for bad_cls in (-256, -1, 3, 0x13, 0x41, 0xFF, 256):
        with pytest.raises(ValueError):
            Command(class_id=bad_cls).encode()


def test_long_leads_and_short_leads_preserve_body_diameter():
    px_per_mm = 5.0
    mapper = PixelToConveyorMapper(pixels_per_mm_x=px_per_mm, pixels_per_mm_y=px_per_mm)
    # 10 mm body with 25 mm leads (body is only ~29% of total span)
    roi_long = _draw_synthetic_capacitor(
        canvas_size=340,
        body_diameter_px=round(10.0 * px_per_mm),
        body_length_px=round(10.0 * px_per_mm),
        lead_length_px=round(25.0 * px_per_mm),
        angle_deg=35.0,
    )
    diag_long = analisis_sudut_kontur(roi_long)
    est_long = estimate_body_diameter_mm(diag_long, (10, 10), mapper)
    assert est_long is not None
    assert abs(est_long - 10.0) < 1.2
    assert classify_diameter_bucket(est_long) == SIZE_BUCKET_MEDIUM

    # 10 mm body with 25 mm widely-splayed leads spanning ~8 mm (80% of body width)
    roi_wide_leads = _draw_synthetic_capacitor(
        canvas_size=340,
        body_diameter_px=round(10.0 * px_per_mm),
        body_length_px=round(10.0 * px_per_mm),
        lead_length_px=round(25.0 * px_per_mm),
        angle_deg=35.0,
        lead_spacing_ratio=0.76,
    )
    diag_wide = analisis_sudut_kontur(roi_wide_leads)
    est_wide = estimate_body_diameter_mm(diag_wide, (10, 10), mapper)
    assert est_wide is not None
    assert abs(est_wide - 10.0) < 1.2
    assert classify_diameter_bucket(est_wide) == SIZE_BUCKET_MEDIUM

    # Cropped / stub leads (2 mm)
    roi_short = _draw_synthetic_capacitor(
        canvas_size=260,
        body_diameter_px=round(10.0 * px_per_mm),
        body_length_px=round(16.0 * px_per_mm),
        lead_length_px=round(2.0 * px_per_mm),
        angle_deg=120.0,
    )
    diag_short = analisis_sudut_kontur(roi_short)
    est_short = estimate_body_diameter_mm(diag_short, (10, 10), mapper)
    assert est_short is not None
    assert abs(est_short - 10.0) < 1.2


def test_homography_projection_and_singular_matrix_rejection():
    # Valid perspective-calibrated homography (5 px/mm scale + shift)
    px_pts = [(0, 0), (500, 0), (500, 500), (0, 500)]
    mm_pts = [(0.0, 0.0), (100.0, 0.0), (100.0, 100.0), (0.0, 100.0)]
    mapper = PixelToConveyorMapper.from_point_correspondences(px_pts, mm_pts)
    roi = _draw_synthetic_capacitor(
        canvas_size=260,
        body_diameter_px=50,  # 10 mm
        body_length_px=90,
        lead_length_px=60,
        angle_deg=52.0,
    )
    diag = analisis_sudut_kontur(roi)
    est_mm = estimate_body_diameter_mm(diag, (50, 50), mapper)
    assert est_mm is not None
    assert abs(est_mm - 10.0) < 1.2

    # Scale-invariance: multiplying a valid H by 0.001 must still be accepted
    assert mapper.homography is not None
    scaled_mapper = PixelToConveyorMapper(homography_matrix=mapper.homography * 1e-3)
    assert scaled_mapper.pixel_to_mm(250.0, 250.0) == pytest.approx((50.0, 50.0), abs=1e-6)

    # Singular matrix (collapses Y to constant) must be rejected
    singular = np.array([[0.2, 0.0, 0.0], [0.0, 0.0, 10.0], [0.0, 0.0, 1.0]], dtype=np.float64)
    with pytest.raises(ValueError):
        PixelToConveyorMapper(homography_matrix=singular)


def test_threshold_nan_inf_and_malformed_wire_class_rejected():
    import struct

    from utils.uart_protocol import crc16_ccitt

    for sm, md in [
        (float("nan"), 12.5),
        (8.5, float("nan")),
        (8.5, float("inf")),
        (float("-inf"), 12.5),
        (0.0, 12.5),
        (12.5, 8.5),
    ]:
        with pytest.raises(ValueError):
            classify_diameter_bucket(10.0, small_max_mm=sm, medium_max_mm=md)

    with pytest.raises(ValueError):
        encode_runtime_detection_packet(1, 3, 10.0, 0.0, 0.0, 0.0)

    # Craft CRC-valid packet with reserved bit set (0x41) -> decoder must reject
    body = b"\xAA\x55" + struct.pack("<B H B h h h h", 1, 9, 0x41, 100, 0, 0, 0)
    bad_pkt = body + struct.pack("<H", crc16_ccitt(body)) + b"\r\n"
    assert decode_detection_packet(bad_pkt) is None


def test_tracker_median_smooths_diameter_mm():
    tracker = ConveyorTracker(
        inspection_line_y=0.5, angle_window=5, flow_dir="right"
    )
    samples = [9.8, 10.2, 25.0, 10.0]  # 25.0 outlier should be rejected by median
    triggered = []
    for step, diam in enumerate(samples):
        cx = 40 + step * 20  # crosses 0.5 * 200 = 100 on step 3
        det = [
            {
                "bbox": (cx - 10, 80, cx + 10, 120),
                "class_id": 2,
                "angle": 180.0,
                "correction": 180.0,
                "diameter_mm": diam,
            }
        ]
        triggered = tracker.update(det, frame_height=200, frame_width=200)
    assert len(triggered) == 1
    assert triggered[0]["diameter_samples"] == 4
    assert triggered[0]["diameter_mm"] == pytest.approx(10.1, abs=0.01)
