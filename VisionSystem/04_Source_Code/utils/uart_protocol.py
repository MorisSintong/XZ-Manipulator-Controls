import json
import math
import struct
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

import numpy as np


def _build_crc16_ccitt_lut(poly: int = 0x1021) -> tuple[int, ...]:
    table = []
    for i in range(256):
        crc = i << 8
        for _ in range(8):
            crc = ((crc << 1) ^ poly) & 0xFFFF if crc & 0x8000 else (crc << 1) & 0xFFFF
        table.append(crc)
    return tuple(table)


_CRC16_CCITT_LUT = _build_crc16_ccitt_lut()


def crc16_ccitt(data: bytes, poly: int = 0x1021, init: int = 0xFFFF) -> int:
    """Calculate CRC16-CCITT."""
    crc = init
    if poly == 0x1021:
        lut = _CRC16_CCITT_LUT
        for byte in data:
            crc = ((crc << 8) & 0xFFFF) ^ lut[((crc >> 8) ^ byte) & 0xFF]
        return crc
    for byte in data:
        crc ^= (byte << 8)
        for _ in range(8):
            if crc & 0x8000:
                crc = (crc << 1) ^ poly
            else:
                crc = (crc << 1)
            crc &= 0xFFFF
    return crc

class PixelToConveyorMapper:
    """Handles camera-to-conveyor coordinate transformation (linear or 3x3 homography)."""

    def __init__(
        self,
        pixels_per_mm_x: float = 5.0,
        pixels_per_mm_y: float = 5.0,
        origin_offset_x_mm: float = 0.0,
        origin_offset_y_mm: float = 0.0,
        homography_matrix: np.ndarray | Sequence[Sequence[float]] | None = None,
    ):
        if not (math.isfinite(pixels_per_mm_x) and pixels_per_mm_x > 0):
            raise ValueError(f"pixels_per_mm_x harus finite dan > 0, diterima {pixels_per_mm_x}.")
        if not (math.isfinite(pixels_per_mm_y) and pixels_per_mm_y > 0):
            raise ValueError(f"pixels_per_mm_y harus finite dan > 0, diterima {pixels_per_mm_y}.")
        self.pixels_per_mm_x = pixels_per_mm_x
        self.pixels_per_mm_y = pixels_per_mm_y
        self.origin_offset_x_mm = origin_offset_x_mm
        self.origin_offset_y_mm = origin_offset_y_mm
        self.homography: np.ndarray | None = None
        self._h: tuple[float, ...] | None = None
        self.homography_rms_error_mm: float | None = None
        self.belt_metadata: dict[str, float] | None = None
        if homography_matrix is not None:
            self.set_homography(homography_matrix)

    def set_homography(
        self, homography_matrix: np.ndarray | Sequence[Sequence[float]] | None
    ) -> None:
        """Set and validate an optional 3x3 homography matrix for perspective calibration."""
        self.homography_rms_error_mm = None
        self.belt_metadata = None
        if homography_matrix is None:
            self.homography = None
            self._h = None
            return
        arr = np.asarray(homography_matrix, dtype=np.float64)
        if arr.shape != (3, 3) or not np.all(np.isfinite(arr)):
            raise ValueError(
                f"Matriks homography harus berukuran (3, 3) dan finite, diterima shape={arr.shape}."
            )
        svals = np.linalg.svd(arr, compute_uv=False)
        if svals[0] <= 0.0 or (svals[-1] / svals[0]) < 1e-9:
            raise ValueError("Matriks homography singular / tidak invertibel (rank < 3).")
        self.homography = arr
        self._h = tuple(arr.ravel().tolist())

    def calibrate_homography(
        self,
        pixel_points: Sequence[Sequence[float]],
        world_mm_points: Sequence[Sequence[float]],
        *,
        ransac_reproj_threshold: float = 3.0,
    ) -> tuple[np.ndarray, float]:
        """
        Hitung dan aktifkan matriks homography 3x3 dari >=4 pasangan titik (px -> mm).

        Returns:
            (homography_3x3, rms_error_mm)
        """
        src = np.asarray(pixel_points, dtype=np.float64)
        dst = np.asarray(world_mm_points, dtype=np.float64)
        if src.ndim != 2 or src.shape[1] != 2 or dst.ndim != 2 or dst.shape[1] != 2:
            raise ValueError("pixel_points dan world_mm_points harus berbentuk (N, 2).")
        if len(src) != len(dst) or len(src) < 4:
            raise ValueError(
                f"Kalibrasi homography membutuhkan minimal 4 pasangan titik yang sama panjang "
                f"(diterima {len(src)} dan {len(dst)})."
            )
        if not (np.all(np.isfinite(src)) and np.all(np.isfinite(dst))):
            raise ValueError("Titik kalibrasi tidak boleh mengandung NaN/Inf.")

        src_centered = src - src.mean(axis=0)
        dst_centered = dst - dst.mean(axis=0)
        if (
            np.linalg.matrix_rank(src_centered) < 2
            or np.linalg.matrix_rank(dst_centered) < 2
        ):
            raise ValueError("Titik kalibrasi kolinear/degenerat; tidak dapat membentuk homography.")

        import cv2

        method = cv2.RANSAC if len(src) >= 5 else 0
        h_mat, _ = cv2.findHomography(
            src, dst, method=method, ransacReprojThreshold=ransac_reproj_threshold
        )
        if h_mat is None or h_mat.shape != (3, 3) or not np.all(np.isfinite(h_mat)):
            raise ValueError("cv2.findHomography gagal menghitung matriks 3x3 yang valid.")

        self.set_homography(h_mat)
        errors_sq: list[float] = []
        for (px, py), (wx, wy) in zip(src, dst, strict=True):
            mx, my = self.pixel_to_mm(float(px), float(py))
            errors_sq.append((mx - float(wx)) ** 2 + (my - float(wy)) ** 2)
        rms_mm = float(np.sqrt(np.mean(errors_sq)))
        self.homography_rms_error_mm = rms_mm
        return h_mat, rms_mm

    def save_homography(
        self,
        path: str | Path,
        *,
        pixel_points: Sequence[Sequence[float]] | None = None,
        world_mm_points: Sequence[Sequence[float]] | None = None,
        conveyor_belt_mm: dict[str, float] | None = None,
    ) -> Path:
        """Simpan matriks homography aktif ke file JSON."""
        if self.homography is None:
            raise ValueError("Belum ada matriks homography aktif untuk disimpan.")
        out_path = Path(path)
        payload: dict[str, object] = {
            "homography": self.homography.tolist(),
            "rms_error_mm": self.homography_rms_error_mm,
        }
        if pixel_points is not None:
            payload["pixel_points"] = [list(map(float, p)) for p in pixel_points]
        if world_mm_points is not None:
            payload["world_mm_points"] = [list(map(float, p)) for p in world_mm_points]
        belt_meta = conveyor_belt_mm if conveyor_belt_mm is not None else self.belt_metadata
        if belt_meta is not None:
            payload["conveyor_belt_mm"] = {k: float(v) for k, v in belt_meta.items()}
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        return out_path

    def load_homography(self, path: str | Path) -> np.ndarray:
        """Muat matriks homography 3x3 dari file .json atau .npy."""
        in_path = Path(path)
        if not in_path.exists():
            raise FileNotFoundError(f"File kalibrasi homography tidak ditemukan: {in_path}")
        if in_path.suffix.lower() == ".npy":
            h_mat = np.load(in_path)
            self.set_homography(h_mat)
            self.homography_rms_error_mm = None
            self.belt_metadata = None
        else:
            data = json.loads(in_path.read_text(encoding="utf-8"))
            if isinstance(data, dict) and "homography" in data:
                self.set_homography(data["homography"])
                rms = data.get("rms_error_mm")
                self.homography_rms_error_mm = float(rms) if rms is not None else None
                if "conveyor_belt_mm" in data:
                    raw_belt = data["conveyor_belt_mm"]
                    if not isinstance(raw_belt, dict):
                        raise ValueError(
                            f"conveyor_belt_mm harus berupa objek JSON/dict, diterima {type(raw_belt).__name__}."
                        )
                    self.belt_metadata = {
                        str(k): _parse_finite_float(v, f"conveyor_belt_mm[{k!r}]")
                        for k, v in raw_belt.items()
                    }
                else:
                    self.belt_metadata = None
            else:
                self.set_homography(data)
                self.homography_rms_error_mm = None
                self.belt_metadata = None
        assert self.homography is not None
        return self.homography

    @classmethod
    def from_point_correspondences(
        cls,
        pixel_points: Sequence[Sequence[float]],
        world_mm_points: Sequence[Sequence[float]],
        *,
        ransac_reproj_threshold: float = 3.0,
    ) -> "PixelToConveyorMapper":
        """Bangun PixelToConveyorMapper terkalibrasi langsung dari pasangan titik (px -> mm)."""
        mapper = cls()
        mapper.calibrate_homography(
            pixel_points,
            world_mm_points,
            ransac_reproj_threshold=ransac_reproj_threshold,
        )
        return mapper

    @classmethod
    def from_homography_file(cls, path: str | Path) -> "PixelToConveyorMapper":
        """Bangun PixelToConveyorMapper dengan memuat file kalibrasi .json/.npy."""
        mapper = cls()
        mapper.load_homography(path)
        return mapper

    def pixel_to_mm(self, px_x: float, px_y: float) -> tuple[float, float]:
        """Convert pixel coordinates to conveyor mm coordinates."""
        h = self._h
        if h is not None:
            x = float(px_x)
            y = float(px_y)
            w = h[6] * x + h[7] * y + h[8]
            if abs(w) < 1e-12:
                raise ValueError("Proyeksi homography degenerat (w == 0).")
            return (
                (h[0] * x + h[1] * y + h[2]) / w,
                (h[3] * x + h[4] * y + h[5]) / w,
            )

        x_mm = (px_x / self.pixels_per_mm_x) + self.origin_offset_x_mm
        y_mm = (px_y / self.pixels_per_mm_y) + self.origin_offset_y_mm
        return x_mm, y_mm


DEFAULT_BELT_WIDTH_MM = 190.0
DEFAULT_BELT_X_MIN_MM = 2.4
DEFAULT_BELT_X_MAX_MM = 191.9
DEFAULT_BELT_MARGIN_MM = 5.0
DEFAULT_MACHINE_X_MIN_MM = 10.0
DEFAULT_MACHINE_X_MAX_MM = 213.5
HARD_MACHINE_X_SPAN_MM = 223.5


def _parse_finite_float(value: object, name: str) -> float:
    """Parse a finite numeric value, rejecting bools, strings that aren't numbers, NaN, and Inf."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} harus berupa angka finite, diterima {value!r}.")
    parsed = float(value)
    if not math.isfinite(parsed):
        raise ValueError(f"{name} harus finite, diterima {value!r}.")
    return parsed


@dataclass(frozen=True)
class XSafetyDecision:
    """Hasil evaluasi pengaman batas X sebelum perintah PICK dikirim ke STM32."""

    allowed: bool
    x_grid_mm: float
    x_machine_mm: float
    reason: str


class XSafetyGuard:
    """
    Pengaman batas sumbu X sisi host (defense-in-depth bersama soft-limit xz_firmware).

    Menolak (tidak meng-clamp) target PICK di luar zona aman sabuk konveyor 190 mm
    maupun di luar soft-limit mekanis manipulator X ([10.0, 213.5] mm default).
    """

    def __init__(
        self,
        *,
        belt_x_min_mm: float = DEFAULT_BELT_X_MIN_MM,
        belt_x_max_mm: float = DEFAULT_BELT_X_MAX_MM,
        belt_margin_mm: float = DEFAULT_BELT_MARGIN_MM,
        x_offset_mm: float = 0.0,
        machine_x_min_mm: float = DEFAULT_MACHINE_X_MIN_MM,
        machine_x_max_mm: float = DEFAULT_MACHINE_X_MAX_MM,
    ):
        vals = (
            belt_x_min_mm,
            belt_x_max_mm,
            belt_margin_mm,
            x_offset_mm,
            machine_x_min_mm,
            machine_x_max_mm,
        )
        if not all(math.isfinite(float(v)) for v in vals):
            raise ValueError("Semua parameter XSafetyGuard harus finite.")
        if belt_margin_mm < 0.0:
            raise ValueError(f"belt_margin_mm harus >= 0, diterima {belt_margin_mm}.")
        if belt_x_min_mm >= belt_x_max_mm:
            raise ValueError(
                f"belt_x_min_mm ({belt_x_min_mm}) harus < belt_x_max_mm ({belt_x_max_mm})."
            )
        safe_belt_min = float(belt_x_min_mm) + float(belt_margin_mm)
        safe_belt_max = float(belt_x_max_mm) - float(belt_margin_mm)
        if safe_belt_min >= safe_belt_max:
            raise ValueError(
                f"Margin tepi sabuk terlalu besar: zona aman [{safe_belt_min:.2f}, {safe_belt_max:.2f}] mm kosong."
            )
        if not (0.0 <= machine_x_min_mm < machine_x_max_mm <= HARD_MACHINE_X_SPAN_MM):
            raise ValueError(
                f"Soft-limit mesin X [{machine_x_min_mm}, {machine_x_max_mm}] mm harus berada di dalam "
                f"rentang fisik [0.0, {HARD_MACHINE_X_SPAN_MM}] mm."
            )

        eff_grid_min = max(safe_belt_min, float(machine_x_min_mm) - float(x_offset_mm))
        eff_grid_max = min(safe_belt_max, float(machine_x_max_mm) - float(x_offset_mm))
        if eff_grid_min >= eff_grid_max:
            raise ValueError(
                f"Irisan zona sabuk [{safe_belt_min:.2f}, {safe_belt_max:.2f}] mm dengan "
                f"soft-limit mesin [{machine_x_min_mm:.2f}, {machine_x_max_mm:.2f}] mm "
                f"(x_offset={x_offset_mm:.2f} mm) kosong."
            )

        self.belt_x_min_mm = float(belt_x_min_mm)
        self.belt_x_max_mm = float(belt_x_max_mm)
        self.belt_margin_mm = float(belt_margin_mm)
        self.x_offset_mm = float(x_offset_mm)
        self.machine_x_min_mm = float(machine_x_min_mm)
        self.machine_x_max_mm = float(machine_x_max_mm)
        self.safe_belt_x_min_mm = safe_belt_min
        self.safe_belt_x_max_mm = safe_belt_max
        self.effective_grid_x_min_mm = eff_grid_min
        self.effective_grid_x_max_mm = eff_grid_max

    @classmethod
    def from_homography_metadata(
        cls,
        belt_metadata: dict[str, float] | None = None,
        *,
        belt_x_min_mm: float | None = None,
        belt_x_max_mm: float | None = None,
        belt_margin_mm: float | None = None,
        x_offset_mm: float | None = None,
        machine_x_min_mm: float = DEFAULT_MACHINE_X_MIN_MM,
        machine_x_max_mm: float = DEFAULT_MACHINE_X_MAX_MM,
    ) -> "XSafetyGuard":
        """Bangun XSafetyGuard dari metadata homography.json dengan override CLI opsional."""
        if belt_metadata is not None and not isinstance(belt_metadata, dict):
            raise ValueError(
                f"conveyor_belt_mm harus berupa dict, diterima {type(belt_metadata).__name__}."
            )
        meta: dict[str, float] = {}
        if belt_metadata is not None:
            for k, v in belt_metadata.items():
                meta[str(k)] = _parse_finite_float(v, f"conveyor_belt_mm[{k!r}]")
        return cls(
            belt_x_min_mm=(
                belt_x_min_mm
                if belt_x_min_mm is not None
                else meta.get("x_min_mm", DEFAULT_BELT_X_MIN_MM)
            ),
            belt_x_max_mm=(
                belt_x_max_mm
                if belt_x_max_mm is not None
                else meta.get("x_max_mm", DEFAULT_BELT_X_MAX_MM)
            ),
            belt_margin_mm=(
                belt_margin_mm
                if belt_margin_mm is not None
                else meta.get("margin_mm", DEFAULT_BELT_MARGIN_MM)
            ),
            x_offset_mm=(
                x_offset_mm
                if x_offset_mm is not None
                else meta.get("x_offset_mm", 0.0)
            ),
            machine_x_min_mm=machine_x_min_mm,
            machine_x_max_mm=machine_x_max_mm,
        )

    def evaluate(self, x_grid_mm: float) -> XSafetyDecision:
        """Validasi koordinat X grid & X mesin; tolak bila di luar zona aman."""
        if not math.isfinite(float(x_grid_mm)):
            return XSafetyDecision(False, float(x_grid_mm), float("nan"), "non_finite_x")
        xg = float(x_grid_mm)
        xm = xg + self.x_offset_mm
        if xg < self.safe_belt_x_min_mm:
            return XSafetyDecision(
                False,
                xg,
                xm,
                f"X_grid {xg:.1f} < batas aman kiri sabuk {self.safe_belt_x_min_mm:.1f} mm",
            )
        if xg > self.safe_belt_x_max_mm:
            return XSafetyDecision(
                False,
                xg,
                xm,
                f"X_grid {xg:.1f} > batas aman kanan sabuk {self.safe_belt_x_max_mm:.1f} mm",
            )
        xm_wire = round(xm, 1)
        if xm < self.machine_x_min_mm or xm_wire < self.machine_x_min_mm:
            return XSafetyDecision(
                False,
                xg,
                xm,
                f"X_machine {xm:.1f} < soft-limit X_min {self.machine_x_min_mm:.1f} mm",
            )
        if xm > self.machine_x_max_mm or xm_wire > self.machine_x_max_mm:
            return XSafetyDecision(
                False,
                xg,
                xm,
                f"X_machine {xm:.1f} > soft-limit X_max {self.machine_x_max_mm:.1f} mm",
            )
        return XSafetyDecision(True, xg, xm, "ok")

    def to_metadata(self) -> dict[str, float]:
        """Ringkasan konfigurasi pengaman untuk log sesi."""
        return {
            "belt_x_min_mm": self.belt_x_min_mm,
            "belt_x_max_mm": self.belt_x_max_mm,
            "belt_margin_mm": self.belt_margin_mm,
            "x_offset_mm": self.x_offset_mm,
            "machine_x_min_mm": self.machine_x_min_mm,
            "machine_x_max_mm": self.machine_x_max_mm,
            "effective_grid_x_min_mm": self.effective_grid_x_min_mm,
            "effective_grid_x_max_mm": self.effective_grid_x_max_mm,
        }


SIZE_BUCKET_DEFAULT = 0
SIZE_BUCKET_SMALL = 1
SIZE_BUCKET_MEDIUM = 2
SIZE_BUCKET_LARGE = 3
SIZE_BUCKET_NAMES = {
    SIZE_BUCKET_DEFAULT: "DEFAULT",
    SIZE_BUCKET_SMALL: "SMALL",
    SIZE_BUCKET_MEDIUM: "MEDIUM",
    SIZE_BUCKET_LARGE: "LARGE",
}
DEFAULT_SIZE_SMALL_MAX_MM = 8.5
DEFAULT_SIZE_MEDIUM_MAX_MM = 12.5


def pack_class_and_size(class_id: int, size_bucket: int = SIZE_BUCKET_DEFAULT) -> int:
    """Pack base class_id (bits 0..3) and size_bucket (bits 4..5) into one wire byte."""
    if class_id not in (0, 1, 2):
        raise ValueError(f"class_id harus 0..2, diterima {class_id}")
    if size_bucket not in (0, 1, 2, 3):
        raise ValueError(f"size_bucket harus 0..3, diterima {size_bucket}")
    return (class_id & 0x0F) | ((size_bucket & 0x03) << 4)


def unpack_class_and_size(wire_class: int) -> tuple[int, int]:
    """Unpack wire class byte into (base_class, size_bucket)."""
    return (wire_class & 0x0F), ((wire_class >> 4) & 0x03)


def classify_diameter_bucket(
    diameter_mm: float | None,
    *,
    small_max_mm: float = DEFAULT_SIZE_SMALL_MAX_MM,
    medium_max_mm: float = DEFAULT_SIZE_MEDIUM_MAX_MM,
) -> int:
    """Map measured capacitor body diameter (mm) to discrete size bucket (0..3)."""
    if not (
        math.isfinite(small_max_mm)
        and math.isfinite(medium_max_mm)
        and 0.0 < small_max_mm < medium_max_mm
    ):
        raise ValueError(
            f"Ambang ukuran tidak valid: small_max_mm={small_max_mm}, medium_max_mm={medium_max_mm}"
        )
    if diameter_mm is None or not (math.isfinite(diameter_mm) and diameter_mm > 0.0):
        return SIZE_BUCKET_DEFAULT
    if diameter_mm <= small_max_mm:
        return SIZE_BUCKET_SMALL
    if diameter_mm <= medium_max_mm:
        return SIZE_BUCKET_MEDIUM
    return SIZE_BUCKET_LARGE


def encode_detection_packet(
    obj_id: int,
    class_id: int,
    x_mm: float,
    y_mm: float,
    angle_deg: float,
    servo_correction_deg: float,
    size_bucket: int = SIZE_BUCKET_DEFAULT,
) -> bytes:
    """Encode an 18-byte detection/pick command packet with CRC16."""
    header = b'\xAA\x55'
    msg_type = 0x01

    wire_class = (
        pack_class_and_size(class_id, size_bucket)
        if size_bucket != SIZE_BUCKET_DEFAULT
        else class_id
    )

    # Scale and cast
    x_val = round(x_mm * 10)
    y_val = round(y_mm * 10)
    angle_val = round(angle_deg * 10)
    servo_val = round(servo_correction_deg * 10)

    # <B H B h h h h
    # B = msg_type (1)
    # H = obj_id (2)
    # B = class_id (1; bits 0..3 base class, bits 4..5 size bucket)
    # h = x (2)
    # h = y (2)
    # h = angle (2)
    # h = servo (2)
    # Total payload: 12 bytes. + 2 header bytes = 14 bytes to CRC
    payload = struct.pack('<B H B h h h h', msg_type, obj_id, wire_class, x_val, y_val, angle_val, servo_val)

    data_to_crc = header + payload
    crc = crc16_ccitt(data_to_crc)

    crc_bytes = struct.pack('<H', crc)
    tail = b'\x0D\x0A'

    return data_to_crc + crc_bytes + tail


def decode_detection_packet(data: bytes) -> dict | None:
    """Decode and verify CRC of an 18-byte detection packet."""
    if len(data) != 18:
        return None

    if data[0:2] != b'\xAA\x55':
        return None

    if data[16:18] != b'\x0D\x0A':
        return None

    data_to_crc = data[:14]
    expected_crc = struct.unpack('<H', data[14:16])[0]

    actual_crc = crc16_ccitt(data_to_crc)
    if expected_crc != actual_crc:
        return None

    msg_type, obj_id, raw_class_id, x_val, y_val, angle_val, servo_val = struct.unpack('<B H B h h h h', data[2:14])
    if (raw_class_id & 0xC0) != 0 or (raw_class_id & 0x0F) not in (0, 1, 2):
        return None
    base_class, size_bucket = unpack_class_and_size(raw_class_id)

    return {
        'msg_type': msg_type,
        'obj_id': obj_id,
        'class_id': base_class,
        'size_bucket': size_bucket,
        'raw_class_id': raw_class_id,
        'x_mm': x_val / 10.0,
        'y_mm': y_val / 10.0,
        'angle_deg': angle_val / 10.0,
        'servo_correction_deg': servo_val / 10.0
    }


def encode_heartbeat_packet(seq: int = 0) -> bytes:
    """Encode a heartbeat/status packet with CRC16."""
    header = b'\xAA\x55'
    msg_type = 0x02
    
    # Dummy zero values for fields that don't matter in heartbeat
    class_id = 0
    x_val = 0
    y_val = 0
    angle_val = 0
    servo_val = 0
    
    payload = struct.pack('<B H B h h h h', msg_type, seq, class_id, x_val, y_val, angle_val, servo_val)
    
    data_to_crc = header + payload
    crc = crc16_ccitt(data_to_crc)
    
    crc_bytes = struct.pack('<H', crc)
    tail = b'\x0D\x0A'
    
    return data_to_crc + crc_bytes + tail


def format_ascii_debug(obj_id: int, class_id: int, x_mm: float, y_mm: float, angle_deg: float, servo_deg: float) -> str:
    """Human-readable ASCII fallback for debug monitoring."""
    return f"OBJ:{obj_id} CLS:{class_id} X:{x_mm:.1f} Y:{y_mm:.1f} ANG:{angle_deg:.1f} SRV:{servo_deg:.1f}\r\n"
