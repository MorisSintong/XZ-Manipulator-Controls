"""
===============================================================================
  verify_vision_system.py — AUTOMATED VERIFICATION TEST SUITE
  VisionSystem Remediation Plan — Full Compliance Check
  Tugas Akhir: Quality Control Kapasitor Berdasarkan Polaritas
  Husein Alhamid (4212301035)
===============================================================================

  Tests performed:
  1. Continuous angle calculation (non-orthogonal angles, ≤ ±2.5° error)
  2. UART protocol serialization, CRC16, and corruption rejection
  3. Conveyor tracker debounce (single object → exactly 1 UART trigger)
  4. Launcher batch files contain no hardcoded user directories
  5. No class-name fallback in angle calculation logic
  6. Firmware: no NVS flash writes, no blocking delay() in real-time loop

  Run: python tests/verify_vision_system.py
  All tests must pass with exit code 0.
===============================================================================
"""

import io
import re
import sys
import unittest
from pathlib import Path
from typing import Any, ClassVar

# Force UTF-8 output on Windows
if sys.stdout.encoding != 'utf-8':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
if sys.stderr.encoding != 'utf-8':
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8', errors='replace')

# Setup path
ROOT_DIR = Path(__file__).parent.parent.resolve()
sys.path.insert(0, str(ROOT_DIR / "04_Source_Code"))

import cv2
import numpy as np
from utils.angle_calculator import (
    DEFAULT_SUDUT_REF,
    evaluasi_qc_dan_servo,
    hitung_sudut_kontur,
    normalisasi_sudut_360,
)
from utils.camera_source import (
    HikrobotMVSCameraSource,
    OpenCVCameraSource,
    create_camera_source,
    list_hikrobot_devices,
)
from utils.conveyor_tracker import ConveyorTracker
from utils.uart_protocol import (
    PixelToConveyorMapper,
    crc16_ccitt,
    decode_detection_packet,
    encode_detection_packet,
    encode_heartbeat_packet,
    format_ascii_debug,
)


# =============================================================================
# Helper: Generate synthetic capacitor ROI image at a known angle
# =============================================================================
def make_capacitor_roi(angle_deg: float, size: int = 120) -> np.ndarray:
    """
    Generate a synthetic capacitor-like ROI image rotated to `angle_deg`.

    Convention: 0° = pin/lead pointing UP (top of image, BENAR / reference).

    The image has:
    - BRIGHT background (simulating white/light conveyor belt, ~200 gray)
    - DARK elongated capacitor body (~50 gray)
    - BRIGHT metallic pins (~220 gray) on the lead end
    - DARKER markings (~30 gray) on the body base end

    The angle uses the system convention:
        0°   = lead at top     →  pin end points up (BENAR / reference)
        90°  = lead at right   →  pin end points right
        180° = lead at bottom  →  pin end points downward
        270° = lead at left    →  pin end points left
    """
    cx, cy = size // 2, size // 2

    # Capsule body dimensions
    body_length = int(size * 0.65)
    body_width = int(size * 0.22)

    # We draw the capacitor HORIZONTALLY first (pin on RIGHT side = 90°),
    # then rotate. The rotation maps compass angle to screen orientation.
    #
    # Compass angle convention (CW from UP):
    #   0°   = pin UP     → body vertical, pin at top
    #   90°  = pin RIGHT  → body horizontal, pin at right
    #   180° = pin DOWN   → body vertical, pin at bottom
    #   270° = pin LEFT   → body horizontal, pin at left
    #
    # OpenCV rotation: positive angle = counter-clockwise in screen coordinates.
    # Pin starts on RIGHT (90°). For angle=0° (pin up), need CCW +90°.
    # For angle=180° (pin down), need CW 90° = CCW -90°.
    # General: rotate_deg = 90.0 - angle_deg

    rotate_deg = 90.0 - angle_deg

    # Canvas for the unrotated body (horizontal orientation)
    body_img = np.full((size, size, 3), 200, dtype=np.uint8)

    half_l = body_length // 2
    half_w = body_width // 2

    # Capacitor body: dark gray rectangle (horizontal)
    cv2.rectangle(body_img,
                  (cx - half_l, cy - half_w),
                  (cx + half_l, cy + half_w),
                  (50, 50, 50), -1)

    # Pin/lead end: bright metallic patch on the RIGHT side
    pin_len = int(body_length * 0.22)
    cv2.rectangle(body_img,
                  (cx + half_l - pin_len, cy - half_w + 2),
                  (cx + half_l, cy + half_w - 2),
                  (220, 220, 220), -1)

    # Body base/markings: extra dark on the LEFT side (non-pin end)
    cv2.rectangle(body_img,
                  (cx - half_l, cy - half_w),
                  (cx - half_l + pin_len, cy + half_w),
                  (30, 30, 30), -1)

    # Rotate the image
    M = cv2.getRotationMatrix2D((cx, cy), rotate_deg, 1.0)
    rotated = cv2.warpAffine(body_img, M, (size, size),
                              borderValue=(200, 200, 200))

    return rotated




# =============================================================================
# TEST 1: Continuous Angle Calculation
# =============================================================================
class TestContinuousAngle(unittest.TestCase):
    """
    Verify that hitung_sudut_kontur() produces continuous angles
    across [0°, 360°) with ≤ ±2.5° error on non-orthogonal rotations.
    """

    def _angle_error(self, measured: float, expected: float) -> float:
        """Compute shortest angular distance between two angles."""
        diff = (measured - expected + 180.0) % 360.0 - 180.0
        return abs(diff)

    def test_continuous_angles_non_orthogonal(self):
        """Test angles at 15°, 30°, 45°, 60°, 135° as required by remediation plan."""
        test_angles = [15.0, 30.0, 45.0, 60.0, 135.0]
        max_error_threshold = 2.5
        errors = []

        for expected_angle in test_angles:
            roi = make_capacitor_roi(expected_angle, size=150)
            measured = hitung_sudut_kontur(roi)
            error = self._angle_error(measured, expected_angle)
            errors.append((expected_angle, measured, error))

            self.assertLessEqual(
                error, max_error_threshold,
                f"Angle {expected_angle}°: measured {measured}°, error {error:.2f}° > {max_error_threshold}°"
            )

        print("\n  ┌─ Continuous Angle Test Results ─┐")
        for exp, meas, err in errors:
            status = "✓" if err <= max_error_threshold else "✗"
            print(f"  │ [{status}] Target: {exp:6.1f}° → Measured: {meas:6.1f}° | Error: {err:.2f}° │")
        print("  └──────────────────────────────────┘")

    def test_orthogonal_angles(self):
        """Also verify standard 0°, 90°, 180°, 270° still work."""
        test_angles = [0.0, 90.0, 180.0, 270.0]

        for expected_angle in test_angles:
            roi = make_capacitor_roi(expected_angle, size=150)
            measured = hitung_sudut_kontur(roi)
            error = self._angle_error(measured, expected_angle)

            self.assertLessEqual(
                error, 5.0,
                f"Orthogonal {expected_angle}°: measured {measured}°, error {error:.2f}°"
            )

    def test_normalization_boundary_and_inplace_annotation(self):
        """359.999 wraps to 0.0 (never 360.0), and gambar_anotasi(inplace=True) avoids frame copy."""
        from utils.angle_calculator import gambar_anotasi

        self.assertEqual(normalisasi_sudut_360(359.999), 0.0)
        self.assertEqual(normalisasi_sudut_360(-0.001), 0.0)

        img = np.zeros((100, 120, 3), dtype=np.uint8)
        out_copy = gambar_anotasi(
            img, (10, 10, 50, 50), "Elco_Benar", 0.9, 0.0, 0.0, 0.0, "BENAR", "PASS"
        )
        self.assertIsNot(out_copy, img)

        out_inplace = gambar_anotasi(
            img,
            (10, 10, 50, 50),
            "Elco_Benar",
            0.9,
            0.0,
            0.0,
            0.0,
            "BENAR",
            "PASS",
            inplace=True,
        )
        self.assertIs(out_inplace, img)

    def test_empty_or_tiny_roi_returns_ukur_gagal(self):
        """Empty or <5px ROI must return UKUR GAGAL (angle=None), never a fake 0.0° PASS."""
        for bad_roi in (None, np.zeros((0, 0, 3), dtype=np.uint8), np.zeros((3, 3, 3), dtype=np.uint8)):
            sudut, _, _, _, arah, status_qc, _, uart_msg = evaluasi_qc_dan_servo(
                1, "Elco_Benar", bad_roi
            )
            self.assertIsNone(sudut)
            self.assertEqual(arah, "INVALID")
            self.assertEqual(status_qc, "UKUR GAGAL")
            self.assertEqual(uart_msg, "")

    def test_angle_output_range(self):
        """Verify all outputs are in [0, 360)."""
        for angle in [0, 30, 45, 90, 120, 180, 225, 270, 315, 350]:
            roi = make_capacitor_roi(angle, size=120)
            result = hitung_sudut_kontur(roi)
            self.assertGreaterEqual(result, 0.0, f"Angle {result} < 0")
            self.assertLess(result, 360.0, f"Angle {result} >= 360")

    def test_normalisasi_sudut(self):
        """Test angle normalization edge cases."""
        self.assertAlmostEqual(normalisasi_sudut_360(-270), 90.0)
        self.assertAlmostEqual(normalisasi_sudut_360(-90), 270.0)
        self.assertAlmostEqual(normalisasi_sudut_360(450), 90.0)
        self.assertAlmostEqual(normalisasi_sudut_360(0), 0.0)
        self.assertAlmostEqual(normalisasi_sudut_360(360), 0.0)

    def test_no_class_name_fallback_for_angle(self):
        """
        Verify that evaluasi_qc_dan_servo does NOT use class_name
        as a shortcut for angle calculation. Two different class names
        with the same ROI must produce the same angle.
        """
        roi = make_capacitor_roi(45.0, size=120)

        result_benar = evaluasi_qc_dan_servo(1, "Elco_Benar", roi)
        result_salah = evaluasi_qc_dan_servo(2, "Elco_Salah", roi)

        # Both should compute the same angle from the same ROI
        angle_benar = result_benar[0]  # sudut_act
        angle_salah = result_salah[0]

        self.assertAlmostEqual(
            angle_benar, angle_salah, places=1,
            msg=f"Class name is affecting angle! Benar={angle_benar}, Salah={angle_salah}"
        )

    def test_latest_model_reference_orientation_0deg_compass(self):
        """
        Verify DEFAULT_SUDUT_REF == 0.0° (compass convention, leads pointing UP,
        matching latest trained model Kapasitor_Elco_Orientas_Benar):
          - 0°   (leads UP)   -> PASS (dev=0°, corr=0°, DIAM)
          - 180° (leads DOWN) -> REORIENTASI (dev=-180°, corr=180° CW)
          - 90°  (leads RIGHT)-> REORIENTASI (dev=+90°, corr=270° CW)
          - 270° (leads LEFT) -> REORIENTASI (dev=-90°, corr=90° CW)
        """
        self.assertEqual(DEFAULT_SUDUT_REF, 0.0)

        roi_up = make_capacitor_roi(0.0, size=150)
        ang, ref, dev, _kor, _arah, st_qc, aksi, _ = evaluasi_qc_dan_servo(
            1, "Kapasitor_Elco_Orientas_Benar", roi_up
        )
        self.assertEqual(ref, 0.0)
        self.assertLessEqual(self._angle_error(ang, 0.0), 2.5)
        self.assertLess(abs(dev), 15.0)
        self.assertEqual(st_qc, "BENAR (SESUAI REFERENSI)")
        self.assertEqual(aksi, "LANJUT KE JIG (PASS)")

        # Exact manual angle checks across cardinal orientations
        ang_0, ref_0, dev_0, kor_0, arah_0, st_0, aksi_0, _ = evaluasi_qc_dan_servo(
            1, "Kapasitor_Elco_Orientas_Benar", sudut_manual=0.0
        )
        self.assertEqual((ang_0, ref_0, dev_0, kor_0, arah_0), (0.0, 0.0, 0.0, 0.0, "DIAM"))
        self.assertEqual(st_0, "BENAR (SESUAI REFERENSI)")
        self.assertEqual(aksi_0, "LANJUT KE JIG (PASS)")

        _, _, dev_180, kor_180, _, st_180, aksi_180, _ = evaluasi_qc_dan_servo(
            2, "Kapasitor_Orientasi_Salah", sudut_manual=180.0
        )
        self.assertAlmostEqual(abs(dev_180), 180.0, places=2)
        self.assertAlmostEqual(kor_180, 180.0, places=2)
        self.assertEqual(st_180, "SALAH (PERLU REORIENTASI)")
        self.assertEqual(aksi_180, "PUTAR SERVO CW 180.0°")

        _, _, dev_90, kor_90, _, st_90, _, _ = evaluasi_qc_dan_servo(
            2, "Kapasitor_Orientasi_Salah", sudut_manual=90.0
        )
        self.assertAlmostEqual(dev_90, 90.0, places=2)
        self.assertAlmostEqual(kor_90, 270.0, places=2)
        self.assertEqual(st_90, "SALAH (PERLU REORIENTASI)")

        _, _, dev_270, kor_270, _, st_270, _, _ = evaluasi_qc_dan_servo(
            2, "Kapasitor_Orientasi_Salah", sudut_manual=270.0
        )
        self.assertAlmostEqual(dev_270, -90.0, places=2)
        self.assertAlmostEqual(kor_270, 90.0, places=2)
        self.assertEqual(st_270, "SALAH (PERLU REORIENTASI)")

    def test_dark_capacitor_on_dark_conveyor_with_metallic_lead(self):
        """
        Black electrolytic capacitor on dark conveyor belt (two-sided contrast:
        glossy black body darker than belt + specular highlight + thin bright metallic
        lead wire) must resolve full [0, 360) orientation without 180° polarity flips.
        """
        size = 220
        cx, cy = size // 2, size // 2
        for target_angle in [0.0, 15.0, 45.0, 135.0, 168.0, 180.0, 225.0, 315.0]:
            img = np.full((size, size, 3), 29, dtype=np.uint8)
            rad = float(np.radians(target_angle))
            # Compass convention: 0° = Up (-Y), 90° = Right (+X), 180° = Down (+Y), 270° = Left (-X)
            ux, uy = float(np.sin(rad)), -float(np.cos(rad))

            # Black cylindrical body extending toward -u (opposite to lead)
            body_start = (round(cx - ux * 5), round(cy - uy * 5))
            body_end = (round(cx - ux * 58), round(cy - uy * 58))
            cv2.line(img, body_start, body_end, (10, 10, 10), thickness=28, lineType=cv2.LINE_AA)
            # Bright specular stripe along the black body (mimics real overhead reflection)
            spec_off_x, spec_off_y = -uy * 5.0, ux * 5.0
            sp1 = (round(body_start[0] + spec_off_x), round(body_start[1] + spec_off_y))
            sp2 = (round(body_end[0] + spec_off_x), round(body_end[1] + spec_off_y))
            cv2.line(img, sp1, sp2, (140, 140, 140), thickness=2, lineType=cv2.LINE_AA)

            # Thin bright metallic lead wire extending toward +u
            lead_start = (round(cx + ux * 4), round(cy + uy * 4))
            lead_end = (round(cx + ux * 68), round(cy + uy * 68))
            cv2.line(img, lead_start, lead_end, (210, 210, 210), thickness=3, lineType=cv2.LINE_AA)

            measured = hitung_sudut_kontur(img)
            err = abs(measured - target_angle)
            err = min(err, 360.0 - err)
            self.assertLessEqual(
                err,
                2.5,
                f"Dark-on-dark capacitor failed at {target_angle}°: got {measured}° (err={err:.2f}°)",
            )

    def test_tight_vertical_dark_roi_and_padded_extract_no_flip(self):
        """
        Tight vertical YOLO bbox on dark capacitor over dark belt (border touch ~0.58)
        must stay on BG_DIFF (not flip 180 deg via inverted Otsu BINARY), and
        extract_padded_roi must preserve clean background margin.
        """
        from utils.angle_calculator import analisis_sudut_kontur, extract_padded_roi

        frame = np.full((320, 240, 3), 75, dtype=np.uint8)
        # Vertical black capacitor centered at x=120, body y=50..160 (width 56), bright leads DOWN y=160..255 -> 180°
        cv2.rectangle(frame, (92, 50), (148, 160), (16, 16, 18), -1)
        cv2.line(frame, (112, 160), (112, 255), (210, 212, 215), 2)
        cv2.line(frame, (128, 160), (128, 250), (210, 212, 215), 2)

        bbox = (90, 48, 150, 258)
        tight_roi = frame[bbox[1] : bbox[3], bbox[0] : bbox[2]]
        d_tight = analisis_sudut_kontur(tight_roi)
        err_tight = abs(((d_tight["angle_deg"] - 180.0 + 180.0) % 360.0) - 180.0)
        self.assertEqual(d_tight["mask_name"], "BG_DIFF")
        self.assertLessEqual(err_tight, 2.5, f"Tight vertical ROI (DOWN) flipped: {d_tight}")

        padded_roi = extract_padded_roi(frame, bbox, min_pad=8)
        self.assertGreater(padded_roi.shape[0], tight_roi.shape[0])
        self.assertGreater(padded_roi.shape[1], tight_roi.shape[1])
        d_pad = analisis_sudut_kontur(padded_roi)
        err_pad = abs(((d_pad["angle_deg"] - 180.0 + 180.0) % 360.0) - 180.0)
        self.assertEqual(d_pad["mask_name"], "BG_DIFF")
        self.assertLessEqual(err_pad, 2.5, f"Padded vertical ROI (DOWN) error too high: {d_pad}")

        # Flip vertically: leads pointing UP -> 0° (BENAR / reference)
        frame_up = cv2.flip(frame, 0)
        bbox_up = (90, 320 - 258, 150, 320 - 48)
        d_up = analisis_sudut_kontur(extract_padded_roi(frame_up, bbox_up, min_pad=8))
        err_up = abs(((d_up["angle_deg"] - 0.0 + 180.0) % 360.0) - 180.0)
        self.assertEqual(d_up["mask_name"], "BG_DIFF")
        self.assertLessEqual(err_up, 2.5, f"Padded vertical ROI (UP) error too high: {d_up}")

    def test_ultra_dark_belt_black_body_with_bright_specular_no_flip(self):
        """
        Real 8000 us bench lighting on matte black belt (gray ~6) with pitch-black
        capacitor body (gray ~1), bright specular glare stripe (gray ~135) on body,
        and dimmer metallic leads (gray ~55) must NOT flip 180° to SALAH.
        """
        from utils.angle_calculator import analisis_sudut_kontur

        size = 240
        cx, cy = size // 2, size // 2
        for target_angle in [0.0, 5.0, 45.0, 90.0, 180.0, 270.0]:
            img = np.full((size, size, 3), 6, dtype=np.uint8)
            rad = float(np.radians(target_angle))
            ux, uy = float(np.sin(rad)), -float(np.cos(rad))
            vx, vy = -uy, ux

            # Pitch-black body (gray=1, only 5 levels below belt=6 -> < thr=10)
            b_start = (round(cx - ux * 4), round(cy - uy * 4))
            b_end = (round(cx - ux * 68), round(cy - uy * 68))
            cv2.line(img, b_start, b_end, (1, 1, 1), thickness=34, lineType=cv2.LINE_AA)
            # Bright specular highlight stripe down the black body (brighter than leads!)
            sp1 = (round(b_start[0] - vx * 4), round(b_start[1] - vy * 4))
            sp2 = (round(b_end[0] - vx * 4), round(b_end[1] - vy * 4))
            cv2.line(img, sp1, sp2, (135, 135, 135), thickness=4, lineType=cv2.LINE_AA)

            # Dimmer symmetric metallic leads extending toward +u (both dimmer than body glare)
            for off in (-8.0, 8.0):
                l1 = (round(cx + ux * 2 + vx * off), round(cy + uy * 2 + vy * off))
                l2 = (round(cx + ux * 74 + vx * off), round(cy + uy * 74 + vy * off))
                cv2.line(img, l1, l2, (55, 55, 55), thickness=2, lineType=cv2.LINE_AA)

            diag = analisis_sudut_kontur(img)
            err = self._angle_error(diag["angle_deg"], target_angle)
            self.assertLessEqual(
                err,
                2.5,
                f"Ultra-dark belt flipped at {target_angle}°: got {diag}",
            )
            _ang, _, dev, kor, _, st_qc, aksi, _ = evaluasi_qc_dan_servo(
                1, "Kapasitor_Elco_Orientas_Benar", img, analysis=diag
            )
            if abs(dev) < 15.0:
                self.assertEqual(st_qc, "BENAR (SESUAI REFERENSI)")
                self.assertEqual(aksi, "LANJUT KE JIG (PASS)")
            else:
                self.assertEqual(st_qc, "SALAH (PERLU REORIENTASI)")
                self.assertEqual(aksi, f"PUTAR SERVO CW {kor:.1f}°")

        # Asymmetric one-dim-lead bench case (one lead faint gray=18, other gray=58):
        # must still preserve polarity (no 180° flip) and report BENAR@0° / SALAH@180°
        for target_angle, expect_pass in [(0.0, True), (180.0, False)]:
            img = np.full((size, size, 3), 6, dtype=np.uint8)
            rad = float(np.radians(target_angle))
            ux, uy = float(np.sin(rad)), -float(np.cos(rad))
            vx, vy = -uy, ux
            b_start = (round(cx - ux * 4), round(cy - uy * 4))
            b_end = (round(cx - ux * 68), round(cy - uy * 68))
            cv2.line(img, b_start, b_end, (1, 1, 1), thickness=34, lineType=cv2.LINE_AA)
            sp1 = (round(b_start[0] - vx * 4), round(b_start[1] - vy * 4))
            sp2 = (round(b_end[0] - vx * 4), round(b_end[1] - vy * 4))
            cv2.line(img, sp1, sp2, (135, 135, 135), thickness=4, lineType=cv2.LINE_AA)
            for off, lum in ((-9.0, 18), (9.0, 58)):
                l1 = (round(cx + ux * 2 + vx * off), round(cy + uy * 2 + vy * off))
                l2 = (round(cx + ux * 74 + vx * off), round(cy + uy * 74 + vy * off))
                cv2.line(img, l1, l2, (lum, lum, lum), thickness=2, lineType=cv2.LINE_AA)
            diag = analisis_sudut_kontur(img)
            self.assertLessEqual(self._angle_error(diag["angle_deg"], target_angle), 5.0)
            _, _, _, _, _, st_qc, aksi, _ = evaluasi_qc_dan_servo(
                1, "Kapasitor_Elco_Orientas_Benar", img, analysis=diag
            )
            if expect_pass:
                self.assertEqual(st_qc, "BENAR (SESUAI REFERENSI)")
                self.assertEqual(aksi, "LANJUT KE JIG (PASS)")
            else:
                self.assertEqual(st_qc, "SALAH (PERLU REORIENTASI)")
                self.assertTrue(aksi.startswith("PUTAR SERVO CW"))


# =============================================================================
# TEST 2: UART Protocol Serialization & CRC16
# =============================================================================
class TestUARTProtocol(unittest.TestCase):
    """Verify binary packet encoding, CRC16, and corruption detection."""

    def test_encode_decode_roundtrip(self):
        """Encode a packet, decode it, verify all fields match."""
        pkt = encode_detection_packet(
            obj_id=42, class_id=2,
            x_mm=125.3, y_mm=67.8,
            angle_deg=135.5, servo_correction_deg=44.5
        )

        self.assertEqual(len(pkt), 18, "Packet must be exactly 18 bytes")
        self.assertEqual(pkt[0:2], b'\xAA\x55', "Header mismatch")
        self.assertEqual(pkt[16:18], b'\x0D\x0A', "Tail mismatch")

        decoded = decode_detection_packet(pkt)
        self.assertIsNotNone(decoded, "Valid packet decoded as None")
        assert decoded is not None

        self.assertEqual(decoded['msg_type'], 0x01)
        self.assertEqual(decoded['obj_id'], 42)
        self.assertEqual(decoded['class_id'], 2)
        self.assertAlmostEqual(decoded['x_mm'], 125.3, places=1)
        self.assertAlmostEqual(decoded['y_mm'], 67.8, places=1)
        self.assertAlmostEqual(decoded['angle_deg'], 135.5, places=1)
        self.assertAlmostEqual(decoded['servo_correction_deg'], 44.5, places=1)

    def test_crc16_corruption_rejection(self):
        """Inject byte corruption and verify packet is rejected."""
        pkt = encode_detection_packet(
            obj_id=1, class_id=1,
            x_mm=50.0, y_mm=100.0,
            angle_deg=0.0, servo_correction_deg=0.0
        )

        # Corrupt a payload byte
        corrupted = bytearray(pkt)
        corrupted[5] ^= 0xFF  # Flip class_id byte
        result = decode_detection_packet(bytes(corrupted))
        self.assertIsNone(result, "Corrupted packet should be rejected")

    def test_crc16_header_corruption_rejection(self):
        """Corrupt the header — should be rejected."""
        pkt = encode_detection_packet(obj_id=1, class_id=1, x_mm=0, y_mm=0, angle_deg=0, servo_correction_deg=0)
        corrupted = bytearray(pkt)
        corrupted[0] = 0x00
        result = decode_detection_packet(bytes(corrupted))
        self.assertIsNone(result, "Corrupted header should be rejected")

    def test_wrong_length_rejection(self):
        """Wrong-length data should be rejected."""
        self.assertIsNone(decode_detection_packet(b'\xAA\x55' + b'\x00' * 10))
        self.assertIsNone(decode_detection_packet(b''))

    def test_heartbeat_packet(self):
        """Verify heartbeat packet format."""
        pkt = encode_heartbeat_packet(seq=7)
        self.assertEqual(len(pkt), 18)

        decoded = decode_detection_packet(pkt)
        self.assertIsNotNone(decoded)
        assert decoded is not None
        self.assertEqual(decoded['msg_type'], 0x02)
        self.assertEqual(decoded['obj_id'], 7)

    def test_ascii_debug_format(self):
        """Verify human-readable ASCII debug output."""
        result = format_ascii_debug(1, 2, 100.5, 50.3, 45.0, 90.0)
        self.assertIn("OBJ:1", result)
        self.assertIn("CLS:2", result)
        self.assertIn("X:100.5", result)
        self.assertIn("Y:50.3", result)
        self.assertIn("ANG:45.0", result)
        self.assertIn("SRV:90.0", result)

    def test_pixel_to_mm_mapper(self):
        """Test pixel-to-conveyor coordinate conversion."""
        mapper = PixelToConveyorMapper(pixels_per_mm_x=5.0, pixels_per_mm_y=5.0)
        x_mm, y_mm = mapper.pixel_to_mm(250.0, 500.0)
        self.assertAlmostEqual(x_mm, 50.0)
        self.assertAlmostEqual(y_mm, 100.0)

    def test_homography_calibration_perspective_and_file_roundtrip(self):
        """Verify 3x3 homography calibration, perspective mapping, JSON/NPY round-trip, and validation."""
        import tempfile

        h_true = np.array(
            [
                [0.21, -0.015, -12.0],
                [0.01, 0.195, 5.0],
                [0.00008, -0.00004, 1.0],
            ],
            dtype=np.float64,
        )
        px_pts = [
            (100.0, 100.0),
            (540.0, 110.0),
            (560.0, 400.0),
            (90.0, 390.0),
            (320.0, 250.0),
        ]

        def _apply(h_mat, x, y):
            v = h_mat @ np.array([x, y, 1.0], dtype=np.float64)
            return (float(v[0] / v[2]), float(v[1] / v[2]))

        mm_pts = [_apply(h_true, x, y) for x, y in px_pts]
        mapper = PixelToConveyorMapper.from_point_correspondences(px_pts, mm_pts)
        assert mapper.homography_rms_error_mm is not None
        self.assertLess(mapper.homography_rms_error_mm, 1e-3)

        test_px = (410.0, 290.0)
        exp_x, exp_y = _apply(h_true, *test_px)
        got_x, got_y = mapper.pixel_to_mm(*test_px)
        self.assertAlmostEqual(got_x, exp_x, places=3)
        self.assertAlmostEqual(got_y, exp_y, places=3)

        with tempfile.TemporaryDirectory() as tmpdir:
            json_path = Path(tmpdir) / "homography.json"
            npy_path = Path(tmpdir) / "homography.npy"
            mapper.save_homography(
                json_path, pixel_points=px_pts, world_mm_points=mm_pts
            )
            loaded_json = PixelToConveyorMapper.from_homography_file(json_path)
            jx, jy = loaded_json.pixel_to_mm(*test_px)
            self.assertAlmostEqual(jx, exp_x, places=3)
            self.assertAlmostEqual(jy, exp_y, places=3)

            assert mapper.homography is not None
            np.save(npy_path, mapper.homography)
            loaded_npy = PixelToConveyorMapper.from_homography_file(npy_path)
            nx, ny = loaded_npy.pixel_to_mm(*test_px)
            self.assertAlmostEqual(nx, exp_x, places=3)
            self.assertAlmostEqual(ny, exp_y, places=3)

        with self.assertRaises(ValueError):
            PixelToConveyorMapper.from_point_correspondences(px_pts[:3], mm_pts[:3])
        with self.assertRaises(ValueError):
            PixelToConveyorMapper.from_point_correspondences(
                [(0.0, 0.0), (10.0, 0.0), (20.0, 0.0), (30.0, 0.0)],
                mm_pts[:4],
            )
        with self.assertRaises(ValueError):
            mapper.set_homography(np.eye(2))
        # Overwriting homography must clear stale RMS, and non-positive scale must fail
        mapper.set_homography(np.eye(3))
        self.assertIsNone(mapper.homography_rms_error_mm)
        with self.assertRaises(ValueError):
            PixelToConveyorMapper(pixels_per_mm_x=0.0)
        with self.assertRaises(ValueError):
            PixelToConveyorMapper(pixels_per_mm_y=-2.0)
        with self.assertRaises(ValueError):
            PixelToConveyorMapper(pixels_per_mm_x=float("nan"))

    def test_crc16_deterministic(self):
        """CRC16 must be deterministic for the same input."""
        data = b'\xAA\x55\x01\x00\x00\x01\xE8\x03\xD0\x07\x00\x00\x00\x00'
        crc1 = crc16_ccitt(data)
        crc2 = crc16_ccitt(data)
        self.assertEqual(crc1, crc2, "CRC16 must be deterministic")
        self.assertIsInstance(crc1, int)
        self.assertGreaterEqual(crc1, 0)
        self.assertLessEqual(crc1, 0xFFFF)
        # Standard CRC-16/CCITT-FALSE check value for b"123456789"
        self.assertEqual(crc16_ccitt(b"123456789"), 0x29B1)


# =============================================================================
# TEST 3: Conveyor Tracker Debounce
# =============================================================================
class TestTrackerDebounce(unittest.TestCase):
    """
    Simulate 60 frames of a single capacitor moving along the Y-axis.
    Assert that only 1 UART pick command is triggered.
    """

    def test_single_object_triggers_once(self):
        """
        A single capacitor moves from y=50 to y=530 over 60 frames
        in a 640x480 camera frame. Inspection line at 50% (y=240).
        Exactly 1 trigger should fire.
        """
        tracker = ConveyorTracker(
            max_disappeared=15,
            max_distance=80.0,
            inspection_line_y=0.5
        )

        frame_height = 480
        total_triggers = 0

        for frame_idx in range(60):
            # Object moves from top to bottom
            y_center = 50 + frame_idx * 8  # Moves 8px per frame
            x_center = 320  # Stays centered horizontally

            bbox = (x_center - 30, y_center - 20, x_center + 30, y_center + 20)

            detections = [{
                'bbox': bbox,
                'class_id': 1,
                'class_name': 'Elco_Benar',
                'conf': 0.95,
                'roi': np.zeros((40, 60, 3), dtype=np.uint8),
                'angle': 0.0,
                'correction': 0.0,
            }]

            triggered = tracker.update(detections, frame_height)
            total_triggers += len(triggered)

        self.assertEqual(
            total_triggers, 1,
            f"Expected exactly 1 trigger, got {total_triggers}. "
            "Tracker is not debouncing correctly."
        )

    def test_two_objects_trigger_separately(self):
        """
        Two objects moving along the conveyor should each trigger exactly once.
        """
        tracker = ConveyorTracker(
            max_disappeared=15,
            max_distance=80.0,
            inspection_line_y=0.5
        )

        frame_height = 480
        total_triggers = 0

        for frame_idx in range(80):
            detections = []

            # Object 1: starts earlier
            y1 = 50 + frame_idx * 6
            if 0 <= y1 <= 470:
                detections.append({
                    'bbox': (100, y1 - 20, 160, y1 + 20),
                    'class_id': 1,
                    'class_name': 'Elco_Benar',
                    'conf': 0.92,
                    'roi': np.zeros((40, 60, 3), dtype=np.uint8),
                    'angle': 45.0,
                    'correction': 45.0,
                })

            # Object 2: starts 20 frames later (offset in Y)
            y2 = 50 + max(0, frame_idx - 20) * 6
            if frame_idx >= 20 and 0 <= y2 <= 470:
                detections.append({
                    'bbox': (400, y2 - 20, 460, y2 + 20),
                    'class_id': 2,
                    'class_name': 'Elco_Salah',
                    'conf': 0.88,
                    'roi': np.zeros((40, 60, 3), dtype=np.uint8),
                    'angle': 180.0,
                    'correction': 180.0,
                })

            triggered = tracker.update(detections, frame_height)
            total_triggers += len(triggered)

        self.assertEqual(
            total_triggers, 2,
            f"Expected 2 triggers (one per object), got {total_triggers}"
        )

    def test_circular_median_angle_smoothing_wraparound_and_outlier(self):
        """ConveyorTracker circular-median smoothing handles 359°/1° wrap-around and rejects 180° flips."""
        from utils.angle_calculator import circular_median_deg

        self.assertAlmostEqual(circular_median_deg([359.0, 1.0]), 0.0, places=2)
        self.assertAlmostEqual(
            circular_median_deg([358.0, 359.0, 1.0, 2.0, 180.0]), 0.0, places=2
        )
        self.assertAlmostEqual(
            circular_median_deg([44.5, 45.0, 45.2, 44.8, 225.0]), 44.8, places=2
        )
        with self.assertRaises(ValueError):
            circular_median_deg([])
        with self.assertRaises(ValueError):
            ConveyorTracker(angle_window=0)

        tracker = ConveyorTracker(
            max_disappeared=15,
            max_distance=80.0,
            inspection_line_y=0.5,
            angle_window=5,
        )
        frame_angles = [358.0, 359.0, 1.0, 180.0, 2.0]
        ys = [180, 195, 210, 225, 245]
        triggered_all = []
        for y, ang in zip(ys, frame_angles, strict=True):
            det = {
                "bbox": (290, y - 20, 350, y + 20),
                "class_id": 1,
                "class_name": "Elco_Benar",
                "conf": 0.95,
                "roi": np.zeros((40, 60, 3), dtype=np.uint8),
                "angle": ang,
                "correction": (360.0 - ang) % 360.0,
                "sudut_ref": 0.0,
                "deviasi": 0.0,
                "arah": "DIAM",
            }
            triggered_all.extend(tracker.update([det], 480))

        self.assertEqual(len(triggered_all), 1)
        trig = triggered_all[0]
        self.assertAlmostEqual(trig["angle"], 0.0, places=2)
        self.assertAlmostEqual(trig["angle_raw"], 2.0, places=2)
        self.assertEqual(trig["angle_samples"], 5)
        self.assertAlmostEqual(trig["correction"], 0.0, places=2)
        self.assertEqual(trig["arah"], "DIAM")

        tracker_non = ConveyorTracker(inspection_line_y=0.5, angle_window=3)
        non_triggered = []
        for y, ang in [(210, 89.0), (225, 91.0), (245, 90.0)]:
            non_triggered.extend(
                tracker_non.update(
                    [
                        {
                            "bbox": (100, y - 10, 140, y + 10),
                            "class_id": 0,
                            "class_name": "Non_Elco",
                            "conf": 0.9,
                            "angle": ang,
                            "correction": 0.0,
                        }
                    ],
                    480,
                )
            )
        self.assertEqual(len(non_triggered), 1)
        self.assertAlmostEqual(non_triggered[0]["angle"], 90.0, places=2)
        self.assertAlmostEqual(non_triggered[0]["correction"], 0.0, places=2)

        # Wide 2-sample tie (>45 deg apart) must return most recent instead of phantom midpoint
        self.assertAlmostEqual(circular_median_deg([20.0, 190.0]), 190.0, places=2)

        # Default target_ref when 'sudut_ref' is omitted must follow DEFAULT_SUDUT_REF (0.0°)
        tracker_default_ref = ConveyorTracker(inspection_line_y=0.5, angle_window=3)
        default_trigs = []
        for y, ang in [(210, 359.0), (225, 1.0), (245, 0.0)]:
            default_trigs.extend(
                tracker_default_ref.update(
                    [
                        {
                            "bbox": (150, y - 10, 190, y + 10),
                            "class_id": 1,
                            "class_name": "Kapasitor_Elco_Orientas_Benar",
                            "conf": 0.92,
                            "angle": ang,
                            "correction": (0.0 - ang) % 360.0,
                            "deviasi": ((ang + 180.0) % 360.0) - 180.0,
                            "arah": "DIAM",
                            "status_qc": "BENAR (SESUAI REFERENSI)",
                            "aksi": "LANJUT KE JIG (PASS)",
                        }
                    ],
                    480,
                )
            )
        self.assertEqual(len(default_trigs), 1)
        self.assertAlmostEqual(default_trigs[0]["angle"], 0.0, places=2)
        self.assertAlmostEqual(default_trigs[0]["correction"], 0.0, places=2)
        self.assertEqual(default_trigs[0]["arah"], "DIAM")
        self.assertEqual(default_trigs[0]["status_qc"], "BENAR (SESUAI REFERENSI)")

    def test_track_born_below_line_ignored_and_untrigger_rearms(self):
        """Track born below inspection line must not fire; untrigger() re-arms a triggered track."""
        tracker = ConveyorTracker(inspection_line_y=0.5, angle_window=3)
        # Born already below y=240 -> must NOT trigger
        for y in (260, 275, 290):
            trigs = tracker.update(
                [{"bbox": (100, y - 10, 140, y + 10), "class_id": 1, "angle": 0.0, "correction": 0.0}],
                480,
            )
            self.assertEqual(len(trigs), 0)

        # Track born above line, crosses -> triggers once; untrigger() lets it fire again
        tracker2 = ConveyorTracker(inspection_line_y=0.5, angle_window=3)
        self.assertEqual(
            len(tracker2.update([{"bbox": (200, 200, 240, 220), "class_id": 1, "angle": 0.0, "correction": 0.0}], 480)),
            0,
        )
        first = tracker2.update(
            [{"bbox": (200, 240, 240, 260), "class_id": 1, "angle": 0.0, "correction": 0.0}],
            480,
        )
        self.assertEqual(len(first), 1)
        tid = first[0]["track_id"]
        self.assertTrue(tracker2.untrigger(tid))
        second = tracker2.update(
            [{"bbox": (200, 250, 240, 270), "class_id": 1, "angle": 0.0, "correction": 0.0}],
            480,
        )
        self.assertEqual(len(second), 1)
        self.assertEqual(second[0]["track_id"], tid)
        # Retry cap: untrigger stops re-arming once max_retries is reached
        self.assertTrue(tracker2.untrigger(tid, max_retries=2))
        third = tracker2.update(
            [{"bbox": (200, 260, 240, 280), "class_id": 1, "angle": 0.0, "correction": 0.0}],
            480,
        )
        self.assertEqual(len(third), 1)
        self.assertFalse(tracker2.untrigger(tid, max_retries=2))

        # Capacitor track with failed (None) angle samples must NOT trigger until a valid angle arrives
        tracker3 = ConveyorTracker(inspection_line_y=0.5, angle_window=3)
        for y in (200, 250, 270):
            trigs = tracker3.update(
                [{"bbox": (50, y - 10, 90, y + 10), "class_id": 1, "angle": None, "correction": 0.0}],
                480,
            )
            self.assertEqual(len(trigs), 0)
        # Next frame yields a valid angle while still below the line -> now fires once
        recovered = tracker3.update(
            [{"bbox": (50, 280, 90, 300), "class_id": 1, "angle": 42.0, "correction": 318.0}],
            480,
        )
        self.assertEqual(len(recovered), 1)
        self.assertAlmostEqual(recovered[0]["angle"], 42.0, places=2)
        # Subsequent frame must not re-fire
        self.assertEqual(
            len(tracker3.update([{"bbox": (50, 295, 90, 315), "class_id": 1, "angle": 42.0, "correction": 318.0}], 480)),
            0,
        )

    def test_no_detections_no_triggers(self):
        """Empty frames should produce no triggers."""
        tracker = ConveyorTracker()
        for _ in range(30):
            triggered = tracker.update([], 480)
            self.assertEqual(len(triggered), 0)

    def test_object_above_line_not_triggered(self):
        """Object that stays above inspection line should not trigger."""
        tracker = ConveyorTracker(inspection_line_y=0.8)  # Line at 80%
        frame_height = 480

        total_triggers = 0
        for frame_idx in range(30):
            # Object stays in top 30% of frame
            y = 50 + frame_idx * 2  # max y = 108, which is < 384 (0.8 * 480)
            detections = [{
                'bbox': (300, y - 15, 340, y + 15),
                'class_id': 1,
                'class_name': 'Elco_Benar',
                'conf': 0.9,
                'roi': np.zeros((30, 40, 3), dtype=np.uint8),
                'angle': 0.0,
                'correction': 0.0,
            }]
            triggered = tracker.update(detections, frame_height)
            total_triggers += len(triggered)

        self.assertEqual(total_triggers, 0,
                         "Object above inspection line should not trigger")

    def test_reset_clears_tracks(self):
        """After reset, tracker should have no tracks."""
        tracker = ConveyorTracker()
        detections = [{
            'bbox': (100, 200, 150, 250),
            'class_id': 1,
            'class_name': 'Elco_Benar',
            'conf': 0.9,
            'roi': np.zeros((50, 50, 3), dtype=np.uint8),
            'angle': 0.0,
            'correction': 0.0,
        }]
        tracker.update(detections, 480)
        self.assertGreater(len(tracker.tracks), 0)

        tracker.reset()
        self.assertEqual(len(tracker.tracks), 0)
        self.assertEqual(tracker.next_track_id, 1)

    def test_horizontal_left_to_right_flow_and_class_sync(self):
        """Left-to-right conveyor flow triggers once on vertical line and syncs class_id to smoothed angle."""
        with self.assertRaises(ValueError):
            ConveyorTracker(flow_dir="diagonal")

        tracker_r = ConveyorTracker(
            inspection_line_y=0.5, angle_window=5, flow_dir="right"
        )
        with self.assertRaises(ValueError):
            tracker_r.update([], frame_height=480)

        # Born downstream of x=320 (at x=360) must NOT trigger
        for x in (360, 380, 400):
            trigs = tracker_r.update(
                [
                    {
                        "bbox": (x - 20, 220, x + 20, 260),
                        "class_id": 2,
                        "angle": 180.0,
                        "correction": 180.0,
                    }
                ],
                frame_height=480,
                frame_width=640,
            )
            self.assertEqual(len(trigs), 0)

        # Object moving left -> right across x=320:
        # YOLO mislabeled class_id=1 (Benar), but measured angle is ~45° -> synced to class_id=2
        tracker_sync = ConveyorTracker(
            inspection_line_y=0.5, angle_window=3, flow_dir="right"
        )
        fired = []
        for x, ang in [(260, 44.0), (295, 45.0), (330, 46.0), (365, 45.0)]:
            fired.extend(
                tracker_sync.update(
                    [
                        {
                            "bbox": (x - 20, 220, x + 20, 260),
                            "class_id": 1,
                            "angle": ang,
                            "correction": (360.0 - ang) % 360.0,
                            "deviasi": ang,
                            "arah": "PUTAR",
                            "status_qc": "BENAR",
                            "aksi": "PASS",
                        }
                    ],
                    frame_height=480,
                    frame_width=640,
                )
            )
        self.assertEqual(len(fired), 1)
        self.assertEqual(fired[0]["yolo_class_id"], 1)
        self.assertEqual(fired[0]["class_id"], 2)
        self.assertAlmostEqual(fired[0]["angle"], 45.0, places=1)
        self.assertAlmostEqual(fired[0]["correction"], 315.0, places=1)

        # Reverse check: YOLO labeled class_id=2, but angle is ~359° (< 15° dev) -> synced to class_id=1
        tracker_pass = ConveyorTracker(
            inspection_line_y=0.5, angle_window=3, flow_dir="left"
        )
        fired_left = []
        for x, ang in [(380, 358.0), (340, 359.5), (300, 1.0)]:
            fired_left.extend(
                tracker_pass.update(
                    [
                        {
                            "bbox": (x - 20, 220, x + 20, 260),
                            "class_id": 2,
                            "angle": ang,
                            "correction": (360.0 - ang) % 360.0,
                            "deviasi": 0.0,
                            "arah": "DIAM",
                            "status_qc": "SALAH",
                            "aksi": "PUTAR",
                        }
                    ],
                    frame_height=480,
                    frame_width=640,
                )
            )
        self.assertEqual(len(fired_left), 1)
        self.assertEqual(fired_left[0]["yolo_class_id"], 2)
        self.assertEqual(fired_left[0]["class_id"], 1)
        self.assertEqual(fired_left[0]["correction"], 0.0)
        self.assertEqual(fired_left[0]["arah"], "DIAM")
        self.assertEqual(fired_left[0]["status_qc"], "BENAR (SESUAI REFERENSI)")
        self.assertEqual(fired_left[0]["aksi"], "LANJUT KE JIG (PASS)")


# =============================================================================
# TEST 4: Launcher Batch Files — No Hardcoded User Paths
# =============================================================================
class TestLauncherPortability(unittest.TestCase):
    """Verify .bat launchers have no hardcoded user paths."""

    LAUNCHER_DIR = ROOT_DIR / "06_Launchers"
    HARDCODED_PATTERNS: ClassVar[list[str]] = [
        r"C:\\Users\\HUSEN",
        r"C:/Users/HUSEN",
        r"\.conda\\envs\\",
        r"\.conda/envs/",
    ]

    def _check_file(self, filepath: Path):
        """Check a single file for hardcoded paths."""
        if not filepath.exists():
            self.skipTest(f"File not found: {filepath}")

        content = filepath.read_text(encoding='utf-8', errors='replace')
        for pattern in self.HARDCODED_PATTERNS:
            matches = re.findall(pattern, content, re.IGNORECASE)
            self.assertEqual(
                len(matches), 0,
                f"{filepath.name} contains hardcoded path matching '{pattern}': {matches}"
            )

    def test_launcher_1_uji_offline(self):
        self._check_file(self.LAUNCHER_DIR / "1_UJI_OFFLINE.bat")

    def test_launcher_2_uji_single_image(self):
        self._check_file(self.LAUNCHER_DIR / "2_UJI_SINGLE_IMAGE.bat")

    def test_launcher_3_uji_realtime(self):
        self._check_file(self.LAUNCHER_DIR / "3_UJI_REALTIME.bat")

    def test_launcher_4_evaluasi_model(self):
        self._check_file(self.LAUNCHER_DIR / "4_EVALUASI_MODEL.bat")

    def test_launcher_5_test_uart(self):
        self._check_file(self.LAUNCHER_DIR / "5_TEST_UART_ESP32.bat")

    def test_launcher_6_uji_video(self):
        self._check_file(self.LAUNCHER_DIR / "6_UJI_VIDEO.bat")

    def test_root_test_offline(self):
        self._check_file(ROOT_DIR / "TEST_OFFLINE.bat")


# =============================================================================
# TEST 5: Source Code Quality Checks
# =============================================================================
class TestSourceCodeQuality(unittest.TestCase):
    """Verify source code fixes at the code level."""

    def test_angle_calculator_no_class_name_in_angle_logic(self):
        """
        The angle_calculator.py evaluasi_qc_dan_servo function must NOT
        use class_name to determine the physical angle value.
        Specifically: no 'if "benar" in nama_lower' for setting sudut_deteksi.
        """
        src_path = ROOT_DIR / "04_Source_Code" / "utils" / "angle_calculator.py"
        content = src_path.read_text(encoding='utf-8')

        # Find the evaluasi_qc_dan_servo function body
        func_start = content.find("def evaluasi_qc_dan_servo")
        self.assertGreater(func_start, 0, "Function not found")

        # Find next function definition (end of evaluasi_qc_dan_servo)
        func_end = content.find("\ndef ", func_start + 10)
        if func_end == -1:
            func_end = len(content)

        func_body = content[func_start:func_end]

        # The old code had: sudut_deteksi = 0.0 if "benar" in nama_lower else 180.0
        # This must NOT exist anymore
        self.assertNotIn(
            'sudut_deteksi = 0.0 if "benar"',
            func_body,
            "Class name fallback for angle still exists in evaluasi_qc_dan_servo!"
        )
        self.assertNotIn(
            "sudut_deteksi = 0.0 if 'benar'",
            func_body,
            "Class name fallback for angle still exists!"
        )

    def test_firmware_no_nvs_writes_in_loop(self):
        """
        firmware_esp32.ino must NOT contain preferences.putString or
        simpanEntryNVS calls in the real-time loop.
        """
        fw_path = ROOT_DIR / "04_Source_Code" / "firmware_esp32" / "firmware_esp32.ino"
        content = fw_path.read_text(encoding='utf-8')

        # These destructive NVS write functions should be completely removed
        self.assertNotIn(
            "preferences.putString",
            content,
            "NVS putString still exists in firmware — will destroy flash memory!"
        )
        self.assertNotIn(
            "simpanEntryNVS",
            content,
            "simpanEntryNVS function still exists — must be removed!"
        )
        self.assertNotIn(
            "simpanCounterNVS",
            content,
            "simpanCounterNVS function still exists — must be removed!"
        )

    def test_firmware_no_blocking_delay(self):
        """
        firmware_esp32.ino must NOT contain blocking delay() calls
        in the loop() or prosesPaket functions.
        """
        fw_path = ROOT_DIR / "04_Source_Code" / "firmware_esp32" / "firmware_esp32.ino"
        content = fw_path.read_text(encoding='utf-8')

        # Find all delay() calls
        delay_pattern = re.compile(r'\bdelay\s*\(\s*\d+\s*\)')
        matches = delay_pattern.findall(content)

        self.assertEqual(
            len(matches), 0,
            f"Blocking delay() calls found in firmware: {matches}. "
            "Replace with non-blocking millis() state machine."
        )

    def test_train_py_valid_model(self):
        """1_train.py must reference a valid Ultralytics model, not yolo26m.pt."""
        train_path = ROOT_DIR / "04_Source_Code" / "1_train.py"
        content = train_path.read_text(encoding='utf-8')

        self.assertNotIn(
            "yolo26m.pt",
            content,
            "1_train.py still references nonexistent yolo26m.pt model"
        )

        # Must have a valid model reference
        valid_models = ["yolov8n.pt", "yolov8s.pt", "yolov8m.pt", "yolo11n.pt"]
        has_valid = any(m in content for m in valid_models)
        self.assertTrue(
            has_valid,
            f"1_train.py does not reference any valid model. Found none of: {valid_models}"
        )


# =============================================================================
# TEST 6: Integration Smoke Tests
# =============================================================================
class TestIntegration(unittest.TestCase):
    """Quick integration smoke tests combining multiple modules."""

    def test_full_pipeline_synthetic(self):
        """
        Full pipeline: generate ROI → compute angle → build UART packet → decode.
        """
        for target_angle in [0.0, 45.0, 90.0, 180.0]:
            roi = make_capacitor_roi(target_angle, size=120)

            # Run QC evaluation
            sudut_act, _s_ref, _dev, kor_servo, _arah, _st_qc, _aksi, _uart_msg = \
                evaluasi_qc_dan_servo(1, "Elco_Benar", roi)

            # Normalize CW [0, 360) correction to signed wire [-180.0, +180.0]
            corr_units = round(float(kor_servo) * 10) % 3600
            if corr_units > 1800:
                corr_units -= 3600
            wire_corr = corr_units / 10.0

            # Build binary UART packet
            mapper = PixelToConveyorMapper(pixels_per_mm_x=5.0, pixels_per_mm_y=5.0)
            x_mm, y_mm = mapper.pixel_to_mm(320.0, 240.0)

            cls_id = 1 if abs(_dev) < 15.0 else 2
            pkt = encode_detection_packet(
                obj_id=1, class_id=cls_id,
                x_mm=x_mm, y_mm=y_mm,
                angle_deg=sudut_act,
                servo_correction_deg=wire_corr
            )

            # Decode and verify
            decoded = decode_detection_packet(pkt)
            self.assertIsNotNone(decoded, f"Failed to decode packet for angle {target_angle}")
            assert decoded is not None
            self.assertEqual(decoded['class_id'], cls_id)
            self.assertAlmostEqual(decoded['angle_deg'], sudut_act, places=0)
            self.assertAlmostEqual(decoded['servo_correction_deg'], wire_corr, places=1)
            self.assertGreaterEqual(decoded['servo_correction_deg'], -180.0)
            self.assertLessEqual(decoded['servo_correction_deg'], 180.0)


# =============================================================================
# TEST 7: Camera Source (OpenCV & Hikrobot MVS SDK)
# =============================================================================
class TestCameraSource(unittest.TestCase):
    """
    Verify unified camera capture for OpenCV and Hikrobot MVS SDK (MV-CE050-30UC).
    """

    def _install_mock_mvs_modules(
        self,
        frames_to_emit: list[tuple[int, np.ndarray]],
        *,
        device_count: int = 2,
        fail_width_set: bool = False,
        fail_start_grabbing: bool = False,
        raise_stop_grabbing: bool = False,
        truncate_frame_len: int | None = None,
        frame_metadata_seq: list[dict[str, int]] | None = None,
        optimal_pkt_size: int = 8164,
    ):
        import ctypes
        import types

        from utils import camera_source as camera_source_mod

        px_bgr8 = 0x02180015
        px_rgb8 = 0x02180014
        px_bayer_gr8 = 0x01080008
        px_bayer_rg8 = 0x01080009
        px_bayer_gb8 = 0x0108000A
        px_bayer_bg8 = 0x0108000B
        px_mono8 = 0x01080001
        px_custom = 0x01100001
        mv_usb_device = 0x00000004
        mv_gige_device = 0x00000001

        pixel_mod: Any = types.ModuleType("PixelType_header")
        pixel_mod.PixelType_Gvsp_BGR8_Packed = px_bgr8
        pixel_mod.PixelType_Gvsp_RGB8_Packed = px_rgb8
        pixel_mod.PixelType_Gvsp_BayerGR8 = px_bayer_gr8
        pixel_mod.PixelType_Gvsp_BayerRG8 = px_bayer_rg8
        pixel_mod.PixelType_Gvsp_BayerGB8 = px_bayer_gb8
        pixel_mod.PixelType_Gvsp_BayerBG8 = px_bayer_bg8
        pixel_mod.PixelType_Gvsp_Mono8 = px_mono8

        const_mod: Any = types.ModuleType("CameraParams_const")
        const_mod.MV_USB_DEVICE = mv_usb_device
        const_mod.MV_GIGE_DEVICE = mv_gige_device
        const_mod.MV_TRIGGER_MODE_OFF = 0
        const_mod.MV_ACCESS_Exclusive = 1

        class _Usb3Info(ctypes.Structure):
            _fields_ = [
                ("chModelName", ctypes.c_ubyte * 64),
                ("chSerialNumber", ctypes.c_ubyte * 64),
                ("chUserDefinedName", ctypes.c_ubyte * 64),
            ]

        class _GigEInfo(ctypes.Structure):
            _fields_ = [
                ("chModelName", ctypes.c_ubyte * 64),
                ("chSerialNumber", ctypes.c_ubyte * 64),
                ("chUserDefinedName", ctypes.c_ubyte * 64),
            ]

        class _SpecialInfo(ctypes.Union):
            _fields_ = [("stGigEInfo", _GigEInfo), ("stUsb3VInfo", _Usb3Info)]

        class MV_CC_DEVICE_INFO(ctypes.Structure):
            _fields_ = [("nTLayerType", ctypes.c_uint32), ("SpecialInfo", _SpecialInfo)]

        class MV_CC_DEVICE_INFO_LIST(ctypes.Structure):
            _fields_ = [
                ("nDeviceNum", ctypes.c_uint32),
                ("pDeviceInfo", ctypes.POINTER(MV_CC_DEVICE_INFO) * 8),
            ]

        class MV_FRAME_OUT_INFO_EX(ctypes.Structure):
            _fields_ = [
                ("nWidth", ctypes.c_uint16),
                ("nHeight", ctypes.c_uint16),
                ("enPixelType", ctypes.c_uint32),
                ("nFrameNum", ctypes.c_uint32),
                ("nDevTimeStampHigh", ctypes.c_uint32),
                ("nDevTimeStampLow", ctypes.c_uint32),
                ("nHostTimeStamp", ctypes.c_int64),
                ("nFrameLen", ctypes.c_uint32),
                ("nLostPacket", ctypes.c_uint32),
            ]
        class MV_FRAME_OUT(ctypes.Structure):
            _fields_ = [
                ("pBufAddr", ctypes.POINTER(ctypes.c_ubyte)),
                ("stFrameInfo", MV_FRAME_OUT_INFO_EX),
            ]

        class MV_CC_PIXEL_CONVERT_PARAM(ctypes.Structure):
            _fields_ = [
                ("nWidth", ctypes.c_uint16),
                ("nHeight", ctypes.c_uint16),
                ("enSrcPixelType", ctypes.c_uint32),
                ("pSrcData", ctypes.POINTER(ctypes.c_ubyte)),
                ("nSrcDataLen", ctypes.c_uint32),
                ("enDstPixelType", ctypes.c_uint32),
                ("pDstBuffer", ctypes.POINTER(ctypes.c_ubyte)),
                ("nDstBufferSize", ctypes.c_uint32),
            ]

        header_mod: Any = types.ModuleType("CameraParams_header")
        header_mod.MV_CC_DEVICE_INFO = MV_CC_DEVICE_INFO
        header_mod.MV_CC_DEVICE_INFO_LIST = MV_CC_DEVICE_INFO_LIST
        header_mod.MV_FRAME_OUT_INFO_EX = MV_FRAME_OUT_INFO_EX
        header_mod.MV_FRAME_OUT = MV_FRAME_OUT
        header_mod.MV_CC_PIXEL_CONVERT_PARAM = MV_CC_PIXEL_CONVERT_PARAM

        def _fill_dev(model_str: str, serial_str: str, transport: int):
            dev = MV_CC_DEVICE_INFO()
            dev.nTLayerType = transport
            target = (
                dev.SpecialInfo.stGigEInfo
                if transport == mv_gige_device
                else dev.SpecialInfo.stUsb3VInfo
            )
            for i, b in enumerate(model_str.encode("ascii")):
                target.chModelName[i] = b
            for i, b in enumerate(serial_str.encode("ascii")):
                target.chSerialNumber[i] = b
            return dev

        dev0 = _fill_dev("MV-CE050-30UC", "DA0000001", mv_usb_device)
        dev1 = _fill_dev("MV-CE050-30GM", "DA0000002", mv_gige_device)

        lifecycle: dict[str, Any] = {
            "init_count": 0,
            "finalize_count": 0,
            "opened_serial": None,
            "free_count": 0,
            "stopped": False,
            "closed": False,
            "destroyed": False,
            "pixel_formats_tried": [],
            "enum_str_calls": [],
            "enum_int_calls": [],
            "commands": [],
            "config_ops": [],
            "grab_strategy": None,
            "int_params": {},
            "int_param_order": [],
            "converted_via_sdk": 0,
        }

        class FakeMvCamera:
            @staticmethod
            def MV_CC_Initialize():
                lifecycle["init_count"] += 1
                return 0

            @staticmethod
            def MV_CC_Finalize():
                lifecycle["finalize_count"] += 1
                return 0

            @staticmethod
            def MV_CC_EnumDevices(tlayer, dev_list):
                dev_list.nDeviceNum = device_count
                if device_count >= 1:
                    dev_list.pDeviceInfo[0] = ctypes.pointer(dev0)
                if device_count >= 2:
                    dev_list.pDeviceInfo[1] = ctypes.pointer(dev1)
                return 0

            def __init__(self):
                self._idx = 0
                self._active_buf = None

            def MV_CC_CreateHandle(self, st_dev):
                if st_dev.nTLayerType == mv_gige_device:
                    raw_s = bytes(st_dev.SpecialInfo.stGigEInfo.chSerialNumber)
                else:
                    raw_s = bytes(st_dev.SpecialInfo.stUsb3VInfo.chSerialNumber)
                lifecycle["opened_serial"] = raw_s.split(b"\x00", 1)[0].decode("ascii")
                return 0

            def MV_CC_OpenDevice(self, access, switchover):
                return 0

            def MV_CC_GetOptimalPacketSize(self):
                return optimal_pkt_size

            def MV_CC_SetEnumValue(self, key, val):
                lifecycle["enum_int_calls"].append((key, val))
                lifecycle["config_ops"].append(("enum_int", key, val))
                return 0

            def MV_CC_SetEnumValueByString(self, key, val):
                if key == "PixelFormat":
                    lifecycle["pixel_formats_tried"].append((key, val))
                lifecycle["enum_str_calls"].append((key, val))
                lifecycle["config_ops"].append(("enum_str", key, val))
                return 0

            def MV_CC_SetCommandValue(self, key):
                lifecycle["commands"].append(key)
                lifecycle["config_ops"].append(("cmd", key, None))
                return 0

            def MV_CC_SetGrabStrategy(self, strategy):
                lifecycle["grab_strategy"] = strategy
                lifecycle["config_ops"].append(("grab_strategy", strategy, None))
                return 0

            def MV_CC_SetIntValue(self, key, val):
                lifecycle["int_params"][key] = val
                lifecycle["int_param_order"].append((key, val))
                lifecycle["config_ops"].append(("int", key, val))
                if fail_width_set and key == "Width":
                    return 0x80000102
                return 0

            def MV_CC_SetBoolValue(self, key, val):
                return 0

            def MV_CC_SetFloatValue(self, key, val):
                lifecycle["config_ops"].append(("float", key, val))
                return 0

            def MV_CC_StartGrabbing(self):
                lifecycle["config_ops"].append(("cmd", "StartGrabbing", None))
                if fail_start_grabbing:
                    return 0x80000008
                return 0

            def MV_CC_GetImageBuffer(self, st_out, timeout_ms):
                if self._idx >= len(frames_to_emit):
                    return 0x80000007
                cur_idx = self._idx
                pix_type, arr = frames_to_emit[cur_idx]
                self._idx += 1
                flat = np.ascontiguousarray(arr, dtype=np.uint8).ravel()
                buf = (ctypes.c_ubyte * flat.size).from_buffer_copy(flat)
                self._active_buf = buf
                st_out.pBufAddr = ctypes.cast(buf, ctypes.POINTER(ctypes.c_ubyte))
                st_out.stFrameInfo.nWidth = arr.shape[1]
                st_out.stFrameInfo.nHeight = arr.shape[0]
                st_out.stFrameInfo.enPixelType = pix_type
                st_out.stFrameInfo.nFrameLen = (
                    truncate_frame_len if truncate_frame_len is not None else flat.size
                )
                if frame_metadata_seq and cur_idx < len(frame_metadata_seq):
                    meta = frame_metadata_seq[cur_idx]
                    st_out.stFrameInfo.nFrameNum = meta.get("frame_num", cur_idx + 1)
                    st_out.stFrameInfo.nDevTimeStampHigh = meta.get("ts_high", 0)
                    st_out.stFrameInfo.nDevTimeStampLow = meta.get("ts_low", 0)
                    st_out.stFrameInfo.nHostTimeStamp = meta.get("host_ts", 0)
                    st_out.stFrameInfo.nLostPacket = meta.get("lost_packets", 0)
                else:
                    st_out.stFrameInfo.nFrameNum = cur_idx + 1
                return 0

            def MV_CC_ConvertPixelType(self, param):
                lifecycle["converted_via_sdk"] += 1
                size = int(param.nWidth) * int(param.nHeight) * 3
                dst = ctypes.cast(param.pDstBuffer, ctypes.POINTER(ctypes.c_ubyte * size))
                for i in range(0, size, 3):
                    dst.contents[i] = 10
                    dst.contents[i + 1] = 20
                    dst.contents[i + 2] = 30
                return 0

            def MV_CC_FreeImageBuffer(self, st_out):
                lifecycle["free_count"] += 1
                self._active_buf = None
                return 0

            def MV_CC_StopGrabbing(self):
                lifecycle["stopped"] = True
                if raise_stop_grabbing:
                    raise RuntimeError("stop grabbing failed")
                return 0

            def MV_CC_CloseDevice(self):
                lifecycle["closed"] = True
                return 0

            def MV_CC_DestroyHandle(self):
                lifecycle["destroyed"] = True
                return 0

        cam_mod: Any = types.ModuleType("MvCameraControl_class")
        cam_mod.MvCamera = FakeMvCamera

        mod_names = [
            "MvCameraControl_class",
            "CameraParams_const",
            "CameraParams_header",
            "PixelType_header",
        ]
        saved = {name: sys.modules.get(name) for name in mod_names}
        sys.modules["MvCameraControl_class"] = cam_mod
        sys.modules["CameraParams_const"] = const_mod
        sys.modules["CameraParams_header"] = header_mod
        sys.modules["PixelType_header"] = pixel_mod

        def _restore():
            camera_source_mod._finalize_all_sdks()
            for name, orig in saved.items():
                if orig is None:
                    sys.modules.pop(name, None)
                else:
                    sys.modules[name] = orig

        self.addCleanup(_restore)
        return lifecycle, pixel_mod, px_custom

    def test_opencv_camera_source_video_file(self):
        """OpenCVCameraSource can open and read BGR frames from a video source."""
        import tempfile

        with tempfile.TemporaryDirectory() as tmpdir:
            vid_path = Path(tmpdir) / "sample.avi"
            fourcc = cv2.VideoWriter_fourcc(*"MJPG")  # ty: ignore[missing-attribute]
            writer = cv2.VideoWriter(str(vid_path), fourcc, 10.0, (64, 48))
            frame_in = np.full((48, 64, 3), 120, dtype=np.uint8)
            writer.write(frame_in)
            writer.release()

            cam = create_camera_source(backend="opencv", source=str(vid_path))
            self.assertIsInstance(cam, OpenCVCameraSource)
            self.assertTrue(cam.is_opened())
            ok, frame_out, meta = cam.read_with_metadata()
            self.assertTrue(ok)
            self.assertIsNone(meta)
            assert frame_out is not None
            self.assertEqual(frame_out.shape, (48, 64, 3))
            cam.release()
            self.assertFalse(cam.is_opened())

    def test_invalid_camera_backend_raises(self):
        """Unsupported backend name must raise ValueError."""
        with self.assertRaises(ValueError):
            create_camera_source(backend="invalid_backend")

    def test_hikrobot_sdk_mock_bgr_rgb_mono_fallback_and_auto(self):
        """HikrobotMVSCameraSource decodes BGR8/RGB8/Mono8/SDK-fallback and manages SDK lifecycle."""
        bgr_expected = np.zeros((16, 20, 3), dtype=np.uint8)
        bgr_expected[:, :, 0] = 255  # Blue in BGR

        rgb_src = np.zeros((16, 20, 3), dtype=np.uint8)
        rgb_src[:, :, 2] = 200  # Blue channel in RGB -> index 0 after RGB2BGR

        mono8 = np.full((16, 20), 90, dtype=np.uint8)
        custom_raw = np.full((16, 20), 55, dtype=np.uint8)

        frames = [
            (0x02180015, bgr_expected),
            (0x02180014, rgb_src),
            (0x01080001, mono8),
            (0x01100001, custom_raw),
        ]
        lifecycle, _, _ = self._install_mock_mvs_modules(frames)

        from utils import camera_source as camera_source_mod

        devices = list_hikrobot_devices()
        self.assertEqual(len(devices), 2)
        self.assertEqual(devices[0].model_name, "MV-CE050-30UC")
        # MVS v4.3+ once-per-process contract: initialized once and stays initialized
        self.assertEqual(lifecycle["init_count"], 1)
        self.assertEqual(lifecycle["finalize_count"], 0)

        cam = create_camera_source(
            backend="auto", source="0", width=1280, height=720, fps=30.0
        )
        try:
            self.assertIsInstance(cam, HikrobotMVSCameraSource)
            self.assertTrue(cam.is_opened())
            self.assertIn("MV-CE050-30UC", cam.device_label)
            # Reuses the single process-wide SDK initialization (no Finalize/Initialize churn)
            self.assertEqual(lifecycle["init_count"], 1)
            self.assertEqual(lifecycle["finalize_count"], 0)
            # Default PixelFormat prioritizes 8-bit Bayer (1 B/px) over 24-bit BGR8Packed
            self.assertEqual(
                lifecycle["pixel_formats_tried"][0], ("PixelFormat", "BayerGR8")
            )

            ok1, f1 = cam.read()
            self.assertTrue(ok1)
            assert f1 is not None
            self.assertTrue(np.array_equal(f1, bgr_expected))

            ok2, f2 = cam.read()
            self.assertTrue(ok2)
            assert f2 is not None
            self.assertEqual(f2[0, 0, 0], 200)
            self.assertEqual(f2[0, 0, 2], 0)

            ok3, f3 = cam.read()
            self.assertTrue(ok3)
            assert f3 is not None
            self.assertEqual(f3.shape, (16, 20, 3))
            self.assertEqual(f3[0, 0, 0], 90)

            ok4, f4 = cam.read()
            self.assertTrue(ok4)
            assert f4 is not None
            self.assertEqual(lifecycle["converted_via_sdk"], 1)
            self.assertEqual(tuple(f4[0, 0]), (10, 20, 30))

            ok5, f5 = cam.read()
            self.assertFalse(ok5)
            self.assertIsNone(f5)

            self.assertEqual(lifecycle["free_count"], 4)
        finally:
            cam.release()

        self.assertTrue(lifecycle["stopped"])
        self.assertTrue(lifecycle["closed"])
        self.assertTrue(lifecycle["destroyed"])
        self.assertEqual(lifecycle["finalize_count"], 0)
        camera_source_mod._finalize_all_sdks()
        self.assertEqual(lifecycle["finalize_count"], 1)
    def test_bayer_color_channels_not_swapped(self):
        """All 4 PFNC 8-bit Bayer formats must map Red to BGR [0, 0, 255] and Blue to [255, 0, 0]."""
        bayer_tiles = {
            0x01080009: (  # BayerRG8: [[R, G], [G, B]]
                np.array([[255, 0], [0, 0]], dtype=np.uint8),
                np.array([[0, 0], [0, 255]], dtype=np.uint8),
            ),
            0x01080008: (  # BayerGR8: [[G, R], [B, G]]
                np.array([[0, 255], [0, 0]], dtype=np.uint8),
                np.array([[0, 0], [255, 0]], dtype=np.uint8),
            ),
            0x0108000A: (  # BayerGB8: [[G, B], [R, G]]
                np.array([[0, 0], [255, 0]], dtype=np.uint8),
                np.array([[0, 255], [0, 0]], dtype=np.uint8),
            ),
            0x0108000B: (  # BayerBG8: [[B, G], [G, R]]
                np.array([[0, 0], [0, 255]], dtype=np.uint8),
                np.array([[255, 0], [0, 0]], dtype=np.uint8),
            ),
        }

        frames: list[tuple[int, np.ndarray]] = []
        for pix_type, (red_tile, blue_tile) in bayer_tiles.items():
            frames.append((pix_type, np.tile(red_tile, (8, 10))))
            frames.append((pix_type, np.tile(blue_tile, (8, 10))))

        self._install_mock_mvs_modules(frames)
        cam = create_camera_source(backend="sdk")
        try:
            for pix_type in bayer_tiles:
                ok_red, img_red = cam.read()
                self.assertTrue(ok_red)
                assert img_red is not None
                b_r, g_r, r_r = (int(v) for v in img_red[8, 10])
                self.assertGreaterEqual(
                    r_r, 250, f"Red pixel failed for 0x{pix_type:08X}: BGR={img_red[8, 10]}"
                )
                self.assertLessEqual(b_r, 5, f"Red leaked to Blue for 0x{pix_type:08X}")
                self.assertLessEqual(g_r, 5, f"Red leaked to Green for 0x{pix_type:08X}")

                ok_blue, img_blue = cam.read()
                self.assertTrue(ok_blue)
                assert img_blue is not None
                b_b, g_b, r_b = (int(v) for v in img_blue[8, 10])
                self.assertGreaterEqual(
                    b_b, 250, f"Blue pixel failed for 0x{pix_type:08X}: BGR={img_blue[8, 10]}"
                )
                self.assertLessEqual(r_b, 5, f"Blue leaked to Red for 0x{pix_type:08X}")
                self.assertLessEqual(g_b, 5, f"Blue leaked to Green for 0x{pix_type:08X}")
        finally:
            cam.release()

    def test_hikrobot_sdk_serial_gige_packet_and_set_warning(self):
        """Selecting GigE serial configures GevSCPSPacketSize and warns on failed MV_CC_Set* calls."""
        lifecycle, _, _ = self._install_mock_mvs_modules([], fail_width_set=True)
        with self.assertLogs("utils.camera_source", level="WARNING") as logs:
            cam = create_camera_source(
                backend="sdk", serial_number="DA0000002", width=1280
            )
        try:
            self.assertEqual(lifecycle["opened_serial"], "DA0000002")
            self.assertEqual(lifecycle["int_params"].get("GevSCPSPacketSize"), 8164)
            self.assertTrue(any("Width" in msg for msg in logs.output))
        finally:
            cam.release()

        with self.assertRaises(RuntimeError):
            create_camera_source(backend="sdk", serial_number="NON_EXISTENT")

    def test_auto_mode_with_serial_rejects_missing_device(self):
        """Explicit serial_number in auto mode must raise instead of falling back to OpenCV."""
        from utils import camera_source as camera_source_mod

        lifecycle, _, _ = self._install_mock_mvs_modules([], device_count=0)
        with self.assertRaises(RuntimeError):
            create_camera_source(backend="auto", serial_number="DA0000002")
        self.assertEqual(lifecycle["init_count"], 1)
        camera_source_mod._finalize_all_sdks()
        self.assertEqual(lifecycle["finalize_count"], 1)

    def test_partial_init_failure_and_resilient_release(self):
        """Failed StartGrabbing or failing StopGrabbing must still close and destroy handle."""
        lifecycle, _, _ = self._install_mock_mvs_modules(
            [], fail_start_grabbing=True
        )
        with self.assertRaises(RuntimeError):
            create_camera_source(backend="sdk")
        self.assertTrue(lifecycle["closed"])
        self.assertTrue(lifecycle["destroyed"])

        lifecycle2, _, _ = self._install_mock_mvs_modules(
            [], raise_stop_grabbing=True
        )
        cam = create_camera_source(backend="sdk")
        with self.assertLogs("utils.camera_source", level="WARNING"):
            cam.release()
        self.assertTrue(lifecycle2["stopped"])
        self.assertTrue(lifecycle2["closed"])
        self.assertTrue(lifecycle2["destroyed"])

    def test_truncated_frame_rejected_without_sdk_convert(self):
        """Truncated known-format frame must return (False, None) and not call MV_CC_ConvertPixelType."""
        bgr = np.zeros((16, 20, 3), dtype=np.uint8)
        lifecycle, _, _ = self._install_mock_mvs_modules(
            [(0x02180015, bgr)], truncate_frame_len=10
        )
        cam = create_camera_source(backend="sdk")
        try:
            with self.assertLogs("utils.camera_source", level="WARNING"):
                ok, frame = cam.read()
            self.assertFalse(ok)
            self.assertIsNone(frame)
            self.assertEqual(lifecycle["converted_via_sdk"], 0)
            self.assertEqual(lifecycle["free_count"], 1)
        finally:
            cam.release()

    def test_auto_mode_falls_back_to_opencv_when_no_mvs_devices(self):
        """Auto mode with numeric source falls back to OpenCVCameraSource when no MVS device exists."""
        self._install_mock_mvs_modules([], device_count=0)
        cam = create_camera_source(backend="auto", source="0")
        try:
            self.assertIsInstance(cam, OpenCVCameraSource)
        finally:
            cam.release()

    def test_invalid_sdk_source_raises_value_error(self):
        """Non-numeric, negative, or boolean source in SDK mode must raise ValueError."""
        self._install_mock_mvs_modules([])
        for bad_source in ("video.mp4", "-1", True):
            with self.assertRaises(ValueError):
                create_camera_source(backend="sdk", source=bad_source)

    def test_roi_resets_offset_before_width_height(self):
        """Setting Width/Height/OffsetX/OffsetY must reset offsets to 0, apply size, then apply offsets."""
        lifecycle, _, _ = self._install_mock_mvs_modules([])
        cam = create_camera_source(
            backend="sdk", width=1280, height=720, offset_x=320, offset_y=240
        )
        try:
            order = lifecycle["int_param_order"]
            self.assertLess(order.index(("OffsetX", 0)), order.index(("Width", 1280)))
            self.assertLess(order.index(("Width", 1280)), order.index(("OffsetX", 320)))
            self.assertLess(order.index(("OffsetY", 0)), order.index(("Height", 720)))
            self.assertLess(order.index(("Height", 720)), order.index(("OffsetY", 240)))
        finally:
            cam.release()

        with self.assertRaises(ValueError):
            create_camera_source(backend="sdk", offset_x=-16)
        with self.assertRaises(ValueError):
            create_camera_source(backend="sdk", offset_y=-8)

    def test_grab_strategy_latest_and_validation(self):
        """Default grab_strategy configures LatestImagesOnly (1) before StartGrabbing and rejects invalid values."""
        lifecycle, _, _ = self._install_mock_mvs_modules([])
        cam = create_camera_source(backend="sdk")
        try:
            self.assertEqual(lifecycle["grab_strategy"], 1)
            ops = lifecycle["config_ops"]
            self.assertLess(
                ops.index(("grab_strategy", 1, None)),
                ops.index(("cmd", "StartGrabbing", None)),
            )
        finally:
            cam.release()

        lifecycle2, _, _ = self._install_mock_mvs_modules([])
        cam2 = create_camera_source(backend="sdk", grab_strategy="one_by_one")
        try:
            self.assertEqual(lifecycle2["grab_strategy"], 0)
        finally:
            cam2.release()

        with self.assertRaises(ValueError):
            create_camera_source(backend="sdk", grab_strategy="invalid_mode")

    def test_frame_metadata_timestamps_and_dropped_frame_detection(self):
        """read_with_metadata exposes hardware timestamps, sequence numbers, and dropped-frame gaps."""
        f1 = np.full((16, 20, 3), 50, dtype=np.uint8)
        f2 = np.full((16, 20, 3), 100, dtype=np.uint8)
        meta_seq = [
            {
                "frame_num": 10,
                "ts_high": 0x00000002,
                "ts_low": 0x00000010,
                "host_ts": 1700000000100,
                "lost_packets": 0,
            },
            {
                "frame_num": 13,  # skipped frames 11 and 12 -> 2 dropped
                "ts_high": 0x00000002,
                "ts_low": 0x00000040,
                "host_ts": 1700000000200,
                "lost_packets": 1,
            },
        ]
        self._install_mock_mvs_modules(
            [(0x02180015, f1), (0x02180015, f2)], frame_metadata_seq=meta_seq
        )
        cam = create_camera_source(backend="sdk")
        try:
            ok1, img1, m1 = cam.read_with_metadata()
            self.assertTrue(ok1)
            self.assertIsNotNone(img1)
            assert m1 is not None
            self.assertEqual(m1.frame_num, 10)
            self.assertEqual(m1.dev_timestamp, (2 << 32) | 0x10)
            self.assertEqual(m1.host_timestamp_ms, 1700000000100)
            self.assertEqual(m1.lost_packets, 0)
            self.assertEqual(m1.dropped_frames, 0)
            self.assertEqual(cam.last_frame_metadata, m1)

            ok2, img2, m2 = cam.read_with_metadata()
            self.assertTrue(ok2)
            self.assertIsNotNone(img2)
            assert m2 is not None
            self.assertEqual(m2.frame_num, 13)
            self.assertEqual(m2.dropped_frames, 2)
            self.assertEqual(m2.lost_packets, 1)
            self.assertEqual(m2.width, 20)
            self.assertEqual(m2.height, 16)
        finally:
            cam.release()

    def test_user_set_load_order_and_white_balance_lock(self):
        """UserSetLoad executes before explicit overrides, and BalanceWhiteAuto locks WB mode."""
        lifecycle, _, _ = self._install_mock_mvs_modules([])
        cam = create_camera_source(
            backend="sdk",
            user_set="UserSet1",
            exposure_us=500.0,
            balance_white_auto="Off",
        )
        try:
            ops = lifecycle["config_ops"]
            self.assertIn(("enum_str", "UserSetSelector", "UserSet1"), ops)
            self.assertIn(("cmd", "UserSetLoad", None), ops)
            self.assertIn(("enum_str", "BalanceWhiteAuto", "Off"), ops)
            self.assertLess(
                ops.index(("enum_str", "UserSetSelector", "UserSet1")),
                ops.index(("cmd", "UserSetLoad", None)),
            )
            self.assertLess(
                ops.index(("cmd", "UserSetLoad", None)),
                ops.index(("float", "ExposureTime", 500.0)),
            )
            self.assertLess(
                ops.index(("cmd", "UserSetLoad", None)),
                ops.index(("enum_str", "BalanceWhiteAuto", "Off")),
            )
        finally:
            cam.release()

        with self.assertRaises(ValueError):
            create_camera_source(backend="sdk", balance_white_auto="InvalidWB")

    def test_get_fps_sdk_and_opencv_fallback(self):
        """BaseCameraSource.get_fps() returns configured SDK FPS or default cleanly."""
        self._install_mock_mvs_modules([])
        cam = create_camera_source(backend="sdk", fps=25.0)
        try:
            self.assertAlmostEqual(cam.get_fps(default=30.0), 25.0, places=3)
        finally:
            cam.release()

        cam_default = create_camera_source(backend="sdk")
        try:
            self.assertAlmostEqual(cam_default.get_fps(default=24.0), 24.0, places=3)
        finally:
            cam_default.release()

    def test_binning_config_order_and_validation(self):
        """Hardware binning resets ROI offsets first, applies BinningHorizontal/Vertical before Width/Height."""
        lifecycle, _, _ = self._install_mock_mvs_modules([])
        cam = create_camera_source(
            backend="sdk",
            binning_x=2,
            binning_y=2,
            width=1280,
            height=960,
        )
        try:
            ops = lifecycle["config_ops"]
            self.assertIn(("enum_int", "BinningHorizontal", 2), ops)
            self.assertIn(("enum_int", "BinningVertical", 2), ops)
            self.assertLess(
                ops.index(("int", "OffsetX", 0)),
                ops.index(("enum_int", "BinningHorizontal", 2)),
            )
            self.assertLess(
                ops.index(("enum_int", "BinningHorizontal", 2)),
                ops.index(("int", "Width", 1280)),
            )
            self.assertLess(
                ops.index(("enum_int", "BinningVertical", 2)),
                ops.index(("int", "Height", 960)),
            )
        finally:
            cam.release()

        for bad in (0, -2, True):
            with self.assertRaises(ValueError):
                create_camera_source(backend="sdk", binning_x=bad)

    def test_camera_config_json_load_and_cli_override(self):
        """JSON camera_config preset applies SDK defaults while explicit CLI args override them."""
        import argparse
        import json
        import tempfile

        from utils.camera_source import (
            add_camera_args,
            create_camera_from_args,
            load_camera_config,
        )

        lifecycle, _, _ = self._install_mock_mvs_modules([])
        cfg_data = {
            "camera_backend": "sdk",
            "pixel_format": "BayerGR8",
            "binning_x": 2,
            "binning_y": 2,
            "exposure_us": 8000.0,
            "gain_db": 0.0,
            "fps": 60.0,
            "balance_white_auto": "Once",
            "grab_strategy": "latest",
        }
        with tempfile.TemporaryDirectory() as tmpdir:
            cfg_path = Path(tmpdir) / "camera_config.json"
            cfg_path.write_text(json.dumps(cfg_data), encoding="utf-8")

            loaded = load_camera_config(cfg_path)
            self.assertEqual(loaded["binning_x"], 2)
            self.assertEqual(loaded["exposure_us"], 8000.0)

            parser = argparse.ArgumentParser()
            add_camera_args(parser, default_backend="auto", include_source=True)
            args = parser.parse_args(
                ["--camera-config", str(cfg_path), "--exposure", "12000"]
            )
            cam = create_camera_from_args(args)
            try:
                ops = lifecycle["config_ops"]
                self.assertIn(("enum_int", "BinningHorizontal", 2), ops)
                self.assertIn(("enum_int", "BinningVertical", 2), ops)
                # Explicit CLI --exposure 12000 must override JSON 8000.0
                self.assertIn(("float", "ExposureTime", 12000.0), ops)
                self.assertNotIn(("float", "ExposureTime", 8000.0), ops)
                self.assertIn(("float", "Gain", 0.0), ops)
                self.assertIn(("enum_str", "BalanceWhiteAuto", "Once"), ops)
            finally:
                cam.release()

    def test_camera_config_auto_preserves_opencv_fallback_when_no_mvs_devices(self):
        """camera_config.json with camera_backend=sdk must not break --camera-backend auto OpenCV fallback."""
        import argparse
        import json
        import tempfile
        from unittest import mock

        from utils.camera_source import (
            add_camera_args,
            create_camera_from_args,
        )

        cfg_data = {
            "camera_backend": "sdk",
            "binning_x": 2,
            "binning_y": 2,
            "exposure_us": 8000.0,
        }
        with tempfile.TemporaryDirectory() as tmpdir:
            cfg_path = Path(tmpdir) / "camera_config.json"
            cfg_path.write_text(json.dumps(cfg_data), encoding="utf-8")

            parser = argparse.ArgumentParser()
            add_camera_args(parser, default_backend="auto", include_source=True)
            args = parser.parse_args(["--camera-config", str(cfg_path)])

            with (
                mock.patch("utils.camera_source.list_hikrobot_devices", return_value=[]),
                mock.patch("utils.camera_source.OpenCVCameraSource") as mock_cv,
            ):
                sentinel = object()
                mock_cv.return_value = sentinel
                cam = create_camera_from_args(args)
                self.assertIs(cam, sentinel)
                mock_cv.assert_called_once()

    def test_degenerate_bbox_and_flat_roi_never_pass_as_zero_deg_benar(self):
        """Degenerate bboxes and flat ROIs must return UKUR GAGAL (angle=None), never 0.0 deg BENAR."""
        from utils.angle_calculator import evaluasi_qc_dan_servo, extract_padded_roi

        frame = np.full((120, 120, 3), 80, dtype=np.uint8)
        for bad_bbox in [(50, 50, 50, 70), (0, 0, 3, 3), (95, 95, 98, 98), (10, 10, 5, 5)]:
            roi = extract_padded_roi(frame, bad_bbox)
            self.assertEqual(roi.size, 0, f"Expected empty ROI for degenerate bbox {bad_bbox}")
            angle, _, _, _, arah, status, _, uart = evaluasi_qc_dan_servo(
                0, "Kapasitor_Elco_Orientas_Benar", roi
            )
            self.assertIsNone(angle)
            self.assertEqual(arah, "INVALID")
            self.assertEqual(status, "UKUR GAGAL")
            self.assertEqual(uart, "")

        # Uniform/flat valid-sized ROI must also fail cleanly, not return 0.0° BENAR/PASS
        flat_roi = np.full((60, 60, 3), 90, dtype=np.uint8)
        angle, _, _, _, arah, status, _, uart = evaluasi_qc_dan_servo(
            0, "Kapasitor_Elco_Orientas_Benar", flat_roi
        )
        self.assertIsNone(angle)
        self.assertEqual(arah, "INVALID")
        self.assertEqual(status, "UKUR GAGAL")
        self.assertEqual(uart, "")


# =============================================================================
# MAIN — Run all tests
# =============================================================================
if __name__ == "__main__":
    print("=" * 70)
    print("  AUTOMATED VERIFICATION SUITE — VisionSystem Remediation v2.0")
    print("  Tugas Akhir: QC Kapasitor | Husein Alhamid (4212301035)")
    print("=" * 70)
    print()

    # Run with verbosity
    loader = unittest.TestLoader()
    suite = unittest.TestSuite()

    suite.addTests(loader.loadTestsFromTestCase(TestContinuousAngle))
    suite.addTests(loader.loadTestsFromTestCase(TestUARTProtocol))
    suite.addTests(loader.loadTestsFromTestCase(TestTrackerDebounce))
    suite.addTests(loader.loadTestsFromTestCase(TestLauncherPortability))
    suite.addTests(loader.loadTestsFromTestCase(TestSourceCodeQuality))
    suite.addTests(loader.loadTestsFromTestCase(TestIntegration))
    suite.addTests(loader.loadTestsFromTestCase(TestCameraSource))

    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)

    print()
    if result.wasSuccessful():
        print("=" * 70)
        print("  ✓ ALL TESTS PASSED — VisionSystem remediation verified!")
        print("=" * 70)
    else:
        print("=" * 70)
        print("  ✗ SOME TESTS FAILED — Review output above")
        print("=" * 70)

    sys.exit(0 if result.wasSuccessful() else 1)
