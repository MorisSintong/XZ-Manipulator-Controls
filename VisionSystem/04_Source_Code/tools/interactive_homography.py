"""
Kalibrasi Homography Interaktif (klik titik -> koordinat konveyor mm) + Verifikasi Grid.

Alur GUI:
  1. Pratinjau kamera/video langsung (atau --image untuk gambar diam).
     Tekan SPASI untuk membekukan frame bersih.
  2. Klik kiri pada titik kalibrasi (urutan sama dengan --mm). Jika --mm tidak diberikan,
     terminal akan menanyakan "X_mm,Y_mm" setelah setiap klik.
  3. ENTER / C menghitung homography dan menampilkan overlay grid verifikasi.
  4. S menyimpan JSON + PNG overlay. Q / ESC keluar.

Contoh:
    uv run --project VisionSystem python VisionSystem/04_Source_Code/tools/interactive_homography.py ^
        --image foto_papan.png --mm "0,0;100,0;100,60;0,60"

Mode headless (tanpa GUI):
    uv run --project VisionSystem python VisionSystem/04_Source_Code/tools/interactive_homography.py ^
        --no-gui --px "100,100;540,110;560,400;90,390" --mm "0,0;100,0;100,60;0,60"
"""

from __future__ import annotations

import argparse
import json
import math
import os
import sys
import tempfile
from pathlib import Path

import cv2
import numpy as np

SOURCE_DIR = Path(__file__).resolve().parents[1]
if str(SOURCE_DIR) not in sys.path:
    sys.path.insert(0, str(SOURCE_DIR))

from utils.camera_source import (
    BaseCameraSource,
    add_camera_args,
    create_camera_from_args,
    is_live_camera_source,
    print_available_cameras,
)
from utils.uart_protocol import PixelToConveyorMapper, XSafetyGuard

DEFAULT_OUTPUT = SOURCE_DIR.parent / "05_Hasil_Pengujian" / "homography.json"
DEFAULT_CAMERA_CONFIG = SOURCE_DIR.parent / "camera_config.json"
WINDOW_NAME = "Kalibrasi Homography"
MAX_CONSECUTIVE_TIMEOUTS = 10

COLOR_GRID = (255, 255, 160)  # cyan muda (BGR)
COLOR_CLICK = (0, 220, 0)
COLOR_REPROJ = (0, 255, 255)
COLOR_TEXT = (255, 255, 255)
COLOR_ERR = (60, 60, 255)
COLOR_BANNER = (40, 40, 40)

Point = tuple[float, float]


def parse_point_list(raw: str, label: str) -> list[Point]:
    """Parse 'x,y;x2,y2;...' menjadi list (x, y)."""
    pts: list[Point] = []
    for item in raw.split(";"):
        token = item.strip()
        if not token:
            continue
        parts = [p.strip() for p in token.split(",")]
        if len(parts) != 2:
            raise ValueError(f"Format titik {label} tidak valid: {token!r} (gunakan 'x,y;x2,y2;...')")
        pts.append((float(parts[0]), float(parts[1])))
    return pts


def _open_fitted_window(frame_w: int, frame_h: int) -> None:
    """Buat jendela yang dapat diubah ukurannya dan muat di layar (hindari terpotong oleh skala DPI Windows)."""
    cv2.namedWindow(WINDOW_NAME, cv2.WINDOW_NORMAL)
    screen_w, screen_h = 1280, 720
    if sys.platform == "win32":
        try:
            import ctypes

            user32 = ctypes.windll.user32
            screen_w = int(user32.GetSystemMetrics(0))
            screen_h = int(user32.GetSystemMetrics(1))
        except (AttributeError, OSError, ValueError):
            screen_w, screen_h = 1280, 720
    # Sisakan ruang untuk title bar dan taskbar.
    scale = min(0.95 * screen_w / frame_w, 0.82 * screen_h / frame_h, 1.0)
    cv2.resizeWindow(WINDOW_NAME, max(320, int(frame_w * scale)), max(240, int(frame_h * scale)))


def _safe_int_point(pt: np.ndarray) -> tuple[int, int] | None:
    if not np.all(np.isfinite(pt)) or np.any(np.abs(pt) > 1e6):
        return None
    return round(float(pt[0])), round(float(pt[1]))


def _mm_to_px(h_inv: np.ndarray, mm_pts: np.ndarray) -> np.ndarray:
    """Proyeksikan array (N, 2) mm -> px memakai invers homography."""
    arr = np.asarray(mm_pts, dtype=np.float64).reshape(-1, 1, 2)
    return cv2.perspectiveTransform(arr, h_inv).reshape(-1, 2)


def _grid_ticks(lo: float, hi: float, step: float) -> np.ndarray:
    start = math.floor(lo / step) * step
    stop = math.ceil(hi / step) * step
    count = round((stop - start) / step) + 1
    return start + step * np.arange(count)


def render_homography_overlay(
    image_bgr: np.ndarray,
    mapper: PixelToConveyorMapper,
    pixel_points: list[tuple[float, float]],
    mm_points: list[tuple[float, float]],
    grid_step_mm: float = 20.0,
) -> np.ndarray:
    """Gambar grid mm, titik kalibrasi, error per titik, dan banner RMS di atas salinan gambar."""
    if mapper.homography is None:
        raise ValueError("Mapper belum memiliki homography.")
    if not (math.isfinite(grid_step_mm) and grid_step_mm > 0):
        raise ValueError(f"grid_step_mm harus > 0, diterima {grid_step_mm}.")
    if len(pixel_points) != len(mm_points):
        raise ValueError("pixel_points dan mm_points harus sama panjang.")

    canvas = image_bgr.copy()
    if canvas.ndim == 2:
        canvas = cv2.cvtColor(canvas, cv2.COLOR_GRAY2BGR)
    height, width = canvas.shape[:2]
    h_inv = np.linalg.inv(mapper.homography)

    mm_arr = np.asarray(mm_points, dtype=np.float64).reshape(-1, 2)
    if len(mm_arr) > 0:
        span = mm_arr.max(axis=0) - mm_arr.min(axis=0)
        pad = max(grid_step_mm, 0.25 * float(span.max()))
        lo = mm_arr.min(axis=0) - pad
        hi = mm_arr.max(axis=0) + pad
        xs = _grid_ticks(float(lo[0]), float(hi[0]), grid_step_mm)
        ys = _grid_ticks(float(lo[1]), float(hi[1]), grid_step_mm)

        # Garis x = konstan (vertikal di dunia nyata), label di ujung y minimum.
        for x_mm in xs:
            seg = _mm_to_px(h_inv, np.array([[x_mm, ys[0]], [x_mm, ys[-1]]]))
            p0, p1 = _safe_int_point(seg[0]), _safe_int_point(seg[1])
            if p0 is None or p1 is None:
                continue
            cv2.line(canvas, p0, p1, COLOR_GRID, 1, cv2.LINE_AA)
            if 0 <= p0[0] < width and 0 <= p0[1] < height:
                cv2.putText(canvas, f"x={x_mm:g}", (p0[0] + 2, p0[1] - 4),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.4, COLOR_GRID, 1, cv2.LINE_AA)
        # Garis y = konstan, label di ujung x minimum.
        for y_mm in ys:
            seg = _mm_to_px(h_inv, np.array([[xs[0], y_mm], [xs[-1], y_mm]]))
            p0, p1 = _safe_int_point(seg[0]), _safe_int_point(seg[1])
            if p0 is None or p1 is None:
                continue
            cv2.line(canvas, p0, p1, COLOR_GRID, 1, cv2.LINE_AA)
            if 0 <= p0[0] < width and 0 <= p0[1] < height:
                cv2.putText(canvas, f"y={y_mm:g}", (p0[0] + 2, p0[1] - 4),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.4, COLOR_GRID, 1, cv2.LINE_AA)

    sq_errors: list[float] = []
    reproj = _mm_to_px(h_inv, mm_arr) if len(mm_arr) > 0 else np.empty((0, 2))
    for idx, ((px, py), (wx, wy)) in enumerate(zip(pixel_points, mm_points, strict=True)):
        mx, my = mapper.pixel_to_mm(px, py)
        err = math.hypot(mx - wx, my - wy)
        sq_errors.append(err * err)
        center = _safe_int_point(np.array([px, py]))
        if center is not None:
            cv2.circle(canvas, center, 7, COLOR_CLICK, 2, cv2.LINE_AA)
            cv2.putText(canvas, f"#{idx + 1} err={err:.2f}mm", (center[0] + 10, center[1] - 8),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.5, COLOR_ERR, 1, cv2.LINE_AA)
        rp = _safe_int_point(reproj[idx])
        if rp is not None:
            cv2.drawMarker(canvas, rp, COLOR_REPROJ, cv2.MARKER_CROSS, 14, 2, cv2.LINE_AA)

    rms = math.sqrt(sum(sq_errors) / len(sq_errors)) if sq_errors else float("nan")
    cv2.rectangle(canvas, (0, 0), (width, 30), COLOR_BANNER, -1)
    cv2.putText(canvas, f"{len(pixel_points)} points | RMS = {rms:.3f} mm", (10, 21),
                cv2.FONT_HERSHEY_SIMPLEX, 0.6, COLOR_TEXT, 1, cv2.LINE_AA)
    return canvas


def _blank_canvas_for(px_pts: list[Point]) -> np.ndarray:
    arr = np.asarray(px_pts, dtype=np.float64)
    w = max(640, int(arr[:, 0].max()) + 100)
    h = max(480, int(arr[:, 1].max()) + 100)
    return np.zeros((h, w, 3), dtype=np.uint8)


def _compute_belt_meta(
    mapper: PixelToConveyorMapper,
    belt_edges_px: list[Point],
    existing_meta: dict[str, float] | None,
) -> dict[str, float]:
    if len(belt_edges_px) != 2:
        raise ValueError("Tepi sabuk membutuhkan tepat 2 titik piksel (kiri dan kanan).")
    for idx, (bx, by) in enumerate(belt_edges_px, start=1):
        if not (math.isfinite(bx) and math.isfinite(by)) or abs(bx) > 1e6 or abs(by) > 1e6:
            raise ValueError(f"Koordinat piksel tepi sabuk #{idx} tidak valid: ({bx}, {by}).")
    x1, _ = mapper.pixel_to_mm(belt_edges_px[0][0], belt_edges_px[0][1])
    x2, _ = mapper.pixel_to_mm(belt_edges_px[1][0], belt_edges_px[1][1])
    if not (math.isfinite(x1) and math.isfinite(x2)):
        raise ValueError("Proyeksi X tepi sabuk tidak terhingga (NaN/Inf).")
    x_min = round(min(x1, x2), 2)
    x_max = round(max(x1, x2), 2)
    measured_w = round(x_max - x_min, 2)
    if measured_w <= 10.0:
        raise ValueError(f"Lebar sabuk terukur terlalu sempit ({measured_w:.2f} mm); klik tepi kiri & kanan.")
    prev = existing_meta or {}
    belt_meta = {
        "width_mm": float(prev.get("width_mm", 190.0)),
        "measured_width_mm": measured_w,
        "x_min_mm": x_min,
        "x_max_mm": x_max,
        "margin_mm": float(prev.get("margin_mm", 5.0)),
        "x_offset_mm": float(prev.get("x_offset_mm", 0.0)),
    }
    # Pastikan metadata sabuk valid untuk XSafetyGuard sebelum disimpan.
    XSafetyGuard.from_homography_metadata(belt_meta)
    return belt_meta


def _draw_belt_edges_overlay(
    img: np.ndarray,
    belt_edges_px: list[Point],
    belt_meta: dict[str, float] | None,
    mapper: PixelToConveyorMapper | None = None,
    mm_pts: list[Point] | None = None,
) -> np.ndarray:
    out = img.copy()
    h, w = out.shape[:2]
    h_inv: np.ndarray | None = None
    y_lo, y_hi = 0.0, 100.0
    if mapper is not None and mapper.homography is not None:
        try:
            h_inv = np.linalg.inv(mapper.homography)
        except np.linalg.LinAlgError:
            h_inv = None
        if mm_pts:
            ys = [p[1] for p in mm_pts]
            pad = max(20.0, 0.25 * (max(ys) - min(ys)))
            y_lo, y_hi = min(ys) - pad, max(ys) + pad

    for idx, (bx, by) in enumerate(belt_edges_px):
        if not (math.isfinite(bx) and math.isfinite(by)) or abs(bx) > 1e6 or abs(by) > 1e6:
            continue
        ix = max(0, min(w - 1, round(bx)))
        iy = max(0, min(h - 1, round(by)))
        drew_projected = False
        if h_inv is not None and mapper is not None:
            ex_mm, _ = mapper.pixel_to_mm(bx, by)
            if math.isfinite(ex_mm):
                ends = _mm_to_px(h_inv, np.array([[ex_mm, y_lo], [ex_mm, y_hi]], dtype=np.float64))
                p0 = _safe_int_point(ends[0])
                p1 = _safe_int_point(ends[1])
                if p0 is not None and p1 is not None:
                    cv2.line(out, p0, p1, (0, 180, 255), 2, cv2.LINE_AA)
                    drew_projected = True
        if not drew_projected:
            cv2.line(out, (ix, 30), (ix, h - 1), (0, 180, 255), 2, cv2.LINE_AA)
        cv2.circle(out, (ix, iy), 7, (0, 180, 255), 2, cv2.LINE_AA)
        lbl = "TEPI KIRI" if idx == 0 else "TEPI KANAN"
        cv2.putText(out, lbl, (max(6, ix - 40), max(52, iy - 12)),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 220, 255), 2, cv2.LINE_AA)
    if belt_meta is not None:
        info = (
            f"Sabuk X=[{belt_meta['x_min_mm']:.1f}, {belt_meta['x_max_mm']:.1f}] mm "
            f"(lebar={belt_meta['measured_width_mm']:.1f} mm) | Tekan S = SIMPAN | Z = undo"
        )
        cv2.rectangle(out, (0, h - 30), (w, h), COLOR_BANNER, -1)
        cv2.putText(out, info, (10, h - 9), cv2.FONT_HERSHEY_SIMPLEX, 0.5, COLOR_REPROJ, 1, cv2.LINE_AA)
    return out


def _read_existing_belt_meta(output: Path, *, warn: bool = False) -> dict[str, float] | None:
    if not output.is_file():
        return None
    try:
        existing = json.loads(output.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        if warn:
            print(f"[PERINGATAN] Gagal membaca metadata lama dari {output}: {exc}")
        return None
    if isinstance(existing, dict) and isinstance(existing.get("conveyor_belt_mm"), dict):
        parsed = {
            str(k): float(v)
            for k, v in existing["conveyor_belt_mm"].items()
            if isinstance(v, (int, float)) and math.isfinite(float(v))
        }
        return parsed or None
    return None


def _calibrate_and_save(
    base: np.ndarray,
    px_pts: list[Point],
    mm_pts: list[Point],
    output: Path,
    overlay_out: Path,
    grid_step_mm: float,
    belt_edges_px: list[Point] | None = None,
) -> int:
    existing_belt_meta = _read_existing_belt_meta(output, warn=True)

    mapper = PixelToConveyorMapper.from_point_correspondences(px_pts, mm_pts)
    if belt_edges_px is not None:
        belt_meta: dict[str, float] | None = _compute_belt_meta(mapper, belt_edges_px, existing_belt_meta)
        print(
            f"[OK] Batas sabuk diperbarui: X=[{belt_meta['x_min_mm']:.2f}, {belt_meta['x_max_mm']:.2f}] mm "
            f"(lebar terukur {belt_meta['measured_width_mm']:.2f} mm, x_offset_mm={belt_meta['x_offset_mm']:.2f} mm)"
        )
        print(
            "[INFO] Verifikasi kembali datum X0 (x_offset_mm) di rel fisik bila posisi kertas P1 / kamera berubah."
        )
    else:
        belt_meta = existing_belt_meta
        if belt_meta:
            print(
                "[INFO] Metadata conveyor_belt_mm lama dipertahankan. "
                "Verifikasi kembali offset X0 bila posisi kamera/rel fisik berubah."
            )

    overlay = render_homography_overlay(base, mapper, px_pts, mm_pts, grid_step_mm)
    if belt_edges_px:
        overlay = _draw_belt_edges_overlay(overlay, belt_edges_px, belt_meta, mapper=mapper, mm_pts=mm_pts)
    output.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(
        prefix=f".{output.stem}_", suffix=".tmp", dir=str(output.parent)
    )
    tmp_path = Path(tmp_name)
    try:
        os.close(fd)
        mapper.save_homography(
            tmp_path,
            pixel_points=px_pts,
            world_mm_points=mm_pts,
            conveyor_belt_mm=belt_meta,
        )
        os.replace(tmp_path, output)
    except Exception:
        tmp_path.unlink(missing_ok=True)
        raise

    overlay_out.parent.mkdir(parents=True, exist_ok=True)
    if not cv2.imwrite(str(overlay_out), overlay):
        raise OSError(f"Gagal menulis overlay: {overlay_out}")
    print(f"[OK] Homography tersimpan : {output}")
    print(f"[OK] Overlay verifikasi   : {overlay_out}")
    print(f"[OK] RMS error            : {mapper.homography_rms_error_mm:.3f} mm")
    return 0


class _ClickSession:
    """State klik pada frame beku (antrean event terurut agar klik & undo tidak tertukar)."""

    def __init__(self, preset_px: list[Point], preset_mm: list[Point], mm_script: list[Point] | None):
        self.px: list[Point] = list(preset_px)
        self.mm: list[Point] = list(preset_mm)
        self.mm_script = mm_script
        self.events: list[tuple[str, Point | None]] = []

    def on_mouse(self, event: int, x: int, y: int, _flags: int, _param: object) -> None:
        if event == cv2.EVENT_LBUTTONDOWN:
            self.events.append(("click", (float(x), float(y))))
        elif event == cv2.EVENT_RBUTTONDOWN:
            self.events.append(("undo", None))


def _ask_mm(index: int) -> Point | None:
    raw = input(f"  Titik #{index}: masukkan X_mm,Y_mm (kosong = batalkan titik ini): ").strip()
    if not raw:
        return None
    try:
        pts = parse_point_list(raw, "mm")
    except ValueError as exc:
        print(f"  [PERINGATAN] {exc}")
        return None
    if len(pts) != 1:
        print("  [PERINGATAN] Masukkan tepat satu titik 'X_mm,Y_mm'.")
        return None
    return pts[0]


def _draw_clicking(frame: np.ndarray, session: _ClickSession, status: str) -> np.ndarray:
    canvas = frame.copy()
    for i, ((px, py), (wx, wy)) in enumerate(zip(session.px, session.mm, strict=True), start=1):
        c = (round(px), round(py))
        cv2.circle(canvas, c, 6, COLOR_CLICK, 2, cv2.LINE_AA)
        cv2.putText(canvas, f"#{i} ({wx:g},{wy:g})mm", (c[0] + 9, c[1] - 7),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.5, COLOR_CLICK, 1, cv2.LINE_AA)
    cv2.rectangle(canvas, (0, 0), (canvas.shape[1], 30), COLOR_BANNER, -1)
    cv2.putText(canvas, status, (10, 21), cv2.FONT_HERSHEY_SIMPLEX, 0.5, COLOR_TEXT, 1, cv2.LINE_AA)
    return canvas


def _open_source(args: argparse.Namespace) -> BaseCameraSource:
    if (
        getattr(args, "camera_config", None) is None
        and getattr(args, "camera_backend", "auto") != "opencv"
        and str(getattr(args, "source", "0")).isdigit()
        and DEFAULT_CAMERA_CONFIG.is_file()
    ):
        args.camera_config = str(DEFAULT_CAMERA_CONFIG)
        print(f"[INFO] Memuat profil kamera otomatis: {DEFAULT_CAMERA_CONFIG.name}")
    elif getattr(args, "camera_config", None) and str(args.camera_config).lower() == "none":
        args.camera_config = None
    try:
        cap = create_camera_from_args(args)
    except (RuntimeError, OSError, ImportError, ValueError) as exc:
        raise RuntimeError(
            f"Gagal inisialisasi kamera ({getattr(args, 'camera_backend', 'auto')}): {exc}"
        ) from exc
    if not cap.is_opened():
        cap.release()
        src_label = getattr(args, "camera_serial", None) or getattr(args, "source", "0")
        raise RuntimeError(f"Tidak dapat membuka sumber video/kamera: {src_label}")
    return cap


def _live_freeze(args: argparse.Namespace) -> np.ndarray | None:
    """Pratinjau langsung (OpenCV / Hikrobot MVS SDK); SPASI membekukan frame."""
    cap = _open_source(args)
    is_live = is_live_camera_source(cap)
    timeouts = 0
    print(f"[INFO] Kamera aktif: {cap.device_label}")
    window_ready = False
    try:
        while True:
            ok, frame = cap.read()
            if not ok or frame is None:
                if is_live:
                    timeouts += 1
                    if timeouts >= MAX_CONSECUTIVE_TIMEOUTS:
                        raise RuntimeError(
                            f"Terlalu banyak frame timeout ({timeouts}) dari {cap.device_label}."
                        )
                    if cv2.waitKey(10) & 0xFF in (ord("q"), ord("Q"), 27):
                        return None
                    continue
                raise RuntimeError("Gagal membaca frame dari sumber video/kamera.")
            timeouts = 0
            if not window_ready:
                _open_fitted_window(frame.shape[1], frame.shape[0])
                window_ready = True
            view = frame.copy()
            cv2.rectangle(view, (0, 0), (view.shape[1], 30), COLOR_BANNER, -1)
            banner = f"PRATINJAU LIVE ({cap.backend_name.upper()}) | SPASI = bekukan frame | Q/ESC = keluar"
            cv2.putText(view, banner, (10, 21),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.5, COLOR_TEXT, 1, cv2.LINE_AA)
            cv2.imshow(WINDOW_NAME, view)
            key = cv2.waitKey(1) & 0xFF
            if key == ord(" "):
                return frame
            if key in (ord("q"), ord("Q"), 27):
                return None
    finally:
        cap.release()


def _run_gui(args: argparse.Namespace, output: Path, overlay_out: Path) -> int:
    mm_script = parse_point_list(args.mm, "mm") if args.mm else None
    preset_px = parse_point_list(args.px, "px") if args.px else []
    preset_mm: list[Point] = []
    if preset_px:
        if mm_script is None or len(mm_script) != len(preset_px):
            print("[ERROR] --px di mode GUI membutuhkan --mm dengan jumlah titik yang sama.")
            return 2
        preset_mm = list(mm_script)

    try:
        if args.image:
            frame = cv2.imread(args.image)
            if frame is None:
                print(f"[ERROR] Gagal membaca gambar: {args.image}")
                return 2
        else:
            frame = _live_freeze(args)
            if frame is None:
                print("[INFO] Dibatalkan oleh pengguna.")
                return 1
    except RuntimeError as exc:
        print(f"[ERROR] {exc}")
        return 2

    session = _ClickSession(preset_px, preset_mm, mm_script)
    belt_edges_px: list[Point] = []
    pick_belt_edges = bool(args.pick_belt_edges)
    existing_belt_meta = _read_existing_belt_meta(output)
    help_text = "Klik=tambah | Z/klik kanan=undo | ENTER/C=hitung | S=simpan | Q/ESC=keluar"

    def _next_grid_status() -> str:
        if mm_script is not None and len(session.px) < len(mm_script):
            nxt = mm_script[len(session.px)]
            return f"Klik P{len(session.px) + 1} ({nxt[0]:g},{nxt[1]:g}) [{len(session.px)}/{len(mm_script)}] | Z=undo"
        return f"{len(session.px)} titik | ENTER/C = hitung (min 4) | Z=undo"

    mapper: PixelToConveyorMapper | None = None

    def _render_ready_view(error_banner: str | None = None) -> np.ndarray:
        assert mapper is not None
        base_ov = render_homography_overlay(frame, mapper, session.px, session.mm, args.grid_step_mm)
        if not pick_belt_edges:
            return base_ov
        if error_banner:
            ov = _draw_belt_edges_overlay(base_ov, belt_edges_px, None, mapper=mapper, mm_pts=session.mm)
            cv2.rectangle(ov, (0, ov.shape[0] - 30), (ov.shape[1], ov.shape[0]), COLOR_BANNER, -1)
            cv2.putText(ov, error_banner[:96],
                        (10, ov.shape[0] - 9), cv2.FONT_HERSHEY_SIMPLEX, 0.48, COLOR_ERR, 1, cv2.LINE_AA)
            return ov
        if len(belt_edges_px) == 0:
            ov = base_ov.copy()
            cv2.rectangle(ov, (0, ov.shape[0] - 30), (ov.shape[1], ov.shape[0]), COLOR_BANNER, -1)
            cv2.putText(ov, "Langkah 2/2: Klik TEPI KIRI sabuk hitam | Z=undo",
                        (10, ov.shape[0] - 9), cv2.FONT_HERSHEY_SIMPLEX, 0.52, (0, 220, 255), 1, cv2.LINE_AA)
            return ov
        if len(belt_edges_px) == 1:
            ov = _draw_belt_edges_overlay(base_ov, belt_edges_px, None, mapper=mapper, mm_pts=session.mm)
            cv2.rectangle(ov, (0, ov.shape[0] - 30), (ov.shape[1], ov.shape[0]), COLOR_BANNER, -1)
            cv2.putText(ov, "Langkah 2/2: Klik TEPI KANAN sabuk hitam | Z=undo",
                        (10, ov.shape[0] - 9), cv2.FONT_HERSHEY_SIMPLEX, 0.52, (0, 220, 255), 1, cv2.LINE_AA)
            return ov
        bm = _compute_belt_meta(mapper, belt_edges_px, existing_belt_meta)
        return _draw_belt_edges_overlay(base_ov, belt_edges_px, bm, mapper=mapper, mm_pts=session.mm)

    if mm_script is not None and len(session.px) == len(mm_script) and len(session.px) >= 4:
        try:
            mapper = PixelToConveyorMapper.from_point_correspondences(session.px, session.mm)
            view = _render_ready_view()
        except ValueError as exc:
            print(f"[ERROR] {exc}")
            view = _draw_clicking(frame, session, f"Gagal: {exc}"[:90])
    else:
        view = _draw_clicking(frame, session, _next_grid_status())

    _open_fitted_window(frame.shape[1], frame.shape[0])
    cv2.setMouseCallback(WINDOW_NAME, session.on_mouse)
    print(f"[INFO] {help_text}")

    def _drain_events() -> None:
        nonlocal mapper, view
        while session.events:
            kind, click = session.events.pop(0)
            if kind == "undo":
                if belt_edges_px:
                    belt_edges_px.pop()
                    view = _render_ready_view()
                elif session.px:
                    session.px.pop()
                    session.mm.pop()
                    mapper = None
                    view = _draw_clicking(frame, session, _next_grid_status())
                continue

            assert click is not None
            if pick_belt_edges and mapper is not None:
                if len(belt_edges_px) < 2:
                    side = "TEPI KIRI" if len(belt_edges_px) == 0 else "TEPI KANAN"
                    try:
                        x_est, _ = mapper.pixel_to_mm(click[0], click[1])
                        if not math.isfinite(x_est):
                            raise ValueError("Proyeksi X tidak terhingga.")
                    except ValueError as exc:
                        print(f"[PERINGATAN] Klik {side.lower()} ditolak: {exc}")
                        view = _render_ready_view(f"Tepi ditolak: {exc} — klik ulang {side}")
                        continue
                    candidate = [*belt_edges_px, click]
                    if len(candidate) == 2:
                        try:
                            _compute_belt_meta(mapper, candidate, existing_belt_meta)
                        except ValueError as exc:
                            print(f"[PERINGATAN] Klik tepi kanan ditolak: {exc}")
                            view = _render_ready_view(f"Tepi ditolak: {exc} — klik ulang TEPI KANAN")
                            continue
                    belt_edges_px.append(click)
                    print(f"  {side} sabuk: px=({click[0]:.0f},{click[1]:.0f}) -> X={x_est:.2f} mm")
                    view = _render_ready_view()
                    if len(belt_edges_px) == 2:
                        print("[OK] Tepi sabuk valid — periksa overlay lalu tekan S untuk menyimpan.")
                else:
                    print("[INFO] Kedua tepi sabuk sudah diklik; tekan S untuk simpan atau Z untuk undo.")
                continue

            idx = len(session.px) + 1
            if mm_script is not None:
                if idx > len(mm_script):
                    print(f"[PERINGATAN] Semua {len(mm_script)} titik --mm sudah dipakai; klik diabaikan.")
                    continue
                world = mm_script[idx - 1]
                print(f"  Titik P{idx}: px=({click[0]:.0f},{click[1]:.0f}) -> mm=({world[0]:g},{world[1]:g})")
            else:
                cv2.imshow(WINDOW_NAME, _draw_clicking(frame, session, f"Isi X_mm,Y_mm titik #{idx} di terminal..."))
                cv2.waitKey(1)
                ask = _ask_mm(idx)
                if ask is None:
                    continue
                world = ask
            session.px.append(click)
            session.mm.append(world)
            mapper = None
            belt_edges_px.clear()

            # Auto-compute once all scripted grid points (e.g. P1..P9) are clicked
            if mm_script is not None and len(session.px) == len(mm_script):
                try:
                    mapper = PixelToConveyorMapper.from_point_correspondences(session.px, session.mm)
                    view = _render_ready_view()
                    if pick_belt_edges:
                        print(f"[OK] RMS = {mapper.homography_rms_error_mm:.3f} mm | sekarang klik TEPI KIRI lalu TEPI KANAN sabuk.")
                    else:
                        print(f"[OK] RMS = {mapper.homography_rms_error_mm:.3f} mm | tekan S untuk menyimpan")
                except ValueError as exc:
                    print(f"[ERROR] {exc}")
                    view = _draw_clicking(frame, session, f"Gagal: {exc}"[:90])
            else:
                view = _draw_clicking(frame, session, _next_grid_status())

    while True:
        _drain_events()
        cv2.imshow(WINDOW_NAME, view)
        key = cv2.waitKey(30) & 0xFF
        if cv2.getWindowProperty(WINDOW_NAME, cv2.WND_PROP_VISIBLE) < 1:
            return 1
        if key in (ord("q"), ord("Q"), 27):
            return 1
        if key in (ord("z"), ord("Z")):
            session.events.append(("undo", None))
            _drain_events()
        elif key in (13, ord("c"), ord("C")):
            _drain_events()
            if len(session.px) < 4:
                view = _draw_clicking(frame, session, f"Butuh minimal 4 titik (baru {len(session.px)})")
                continue
            try:
                mapper = PixelToConveyorMapper.from_point_correspondences(session.px, session.mm)
                belt_edges_px.clear()
                view = _render_ready_view()
                if pick_belt_edges:
                    print(f"[OK] RMS = {mapper.homography_rms_error_mm:.3f} mm | klik TEPI KIRI lalu TEPI KANAN sabuk")
                else:
                    print(f"[OK] RMS = {mapper.homography_rms_error_mm:.3f} mm | tekan S untuk menyimpan")
            except ValueError as exc:
                print(f"[ERROR] {exc}")
                view = _draw_clicking(frame, session, f"Gagal: {exc}"[:90])
        elif key in (ord("s"), ord("S")):
            _drain_events()
            if mapper is None:
                view = _draw_clicking(frame, session, "Hitung dulu dengan ENTER/C sebelum menyimpan")
                continue
            if pick_belt_edges and len(belt_edges_px) < 2:
                view = _render_ready_view()
                print("[PERINGATAN] Klik TEPI KIRI dan TEPI KANAN sabuk dulu sebelum menekan S.")
                continue
            try:
                return _calibrate_and_save(
                    frame,
                    session.px,
                    session.mm,
                    output,
                    overlay_out,
                    args.grid_step_mm,
                    belt_edges_px=belt_edges_px if pick_belt_edges else None,
                )
            except ValueError as exc:
                print(f"[ERROR] {exc}")
                view = _render_ready_view(f"Gagal simpan: {exc}")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Kalibrasi homography interaktif (klik titik -> mm konveyor) + verifikasi grid.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    parser.add_argument("--image", help="Path gambar diam untuk diklik (menggantikan --source).")
    parser.add_argument("--source", default="0",
                        help="Indeks kamera atau path video (default: 0); dipakai jika --image tidak ada.")
    parser.add_argument("--mm",
                        help='Titik dunia mm dipisah titik-koma, mis. "0,0;100,0;100,60;0,60". '
                             "Jika kosong di mode GUI, terminal menanyakan X_mm,Y_mm setiap klik.")
    parser.add_argument("--px", help='Titik piksel dipisah titik-koma (mode headless / preset), mis. "100,100;540,110".')
    parser.add_argument("--output", default=str(DEFAULT_OUTPUT),
                        help="Path JSON keluaran (default: VisionSystem/05_Hasil_Pengujian/homography.json).")
    parser.add_argument("--overlay-out", default=None,
                        help="Path PNG overlay verifikasi (default: <output_stem>_check.png).")
    parser.add_argument("--grid-step-mm", type=float, default=20.0,
                        help="Jarak grid verifikasi dalam mm (default: 20.0).")
    parser.add_argument("--pick-belt-edges", action="store_true",
                        help="Mode GUI: setelah titik grid dihitung, minta 2 klik (tepi kiri & kanan sabuk) "
                             "untuk memperbarui conveyor_belt_mm secara otomatis.")
    parser.add_argument("--belt-edges-px",
                        help='Mode headless: 2 titik piksel tepi sabuk (kiri;kanan), mis. "70,400;1160,400".')
    parser.add_argument("--no-gui", action="store_true",
                        help="Mode headless: wajib --px dan --mm, --image opsional.")
    add_camera_args(parser, default_backend="auto", include_source=False, include_res_fps=True)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.list_cameras:
        print_available_cameras(sdk_path=args.sdk_path)
        return 0
    output = Path(args.output)
    overlay_out = Path(args.overlay_out) if args.overlay_out else output.with_name(f"{output.stem}_check.png")
    if not (math.isfinite(args.grid_step_mm) and args.grid_step_mm > 0):
        print("[ERROR] --grid-step-mm harus > 0.")
        return 2

    try:
        if args.no_gui:
            if not args.px or not args.mm:
                print("[ERROR] Mode --no-gui membutuhkan --px dan --mm.")
                return 2
            px_pts = parse_point_list(args.px, "px")
            mm_pts = parse_point_list(args.mm, "mm")
            if len(px_pts) != len(mm_pts) or len(px_pts) < 4:
                print(f"[ERROR] Butuh >=4 pasang titik sama panjang (px={len(px_pts)}, mm={len(mm_pts)}).")
                return 2
            if args.image:
                base = cv2.imread(args.image)
                if base is None:
                    print(f"[ERROR] Gagal membaca gambar: {args.image}")
                    return 2
            else:
                base = _blank_canvas_for(px_pts)
            belt_edges_px = parse_point_list(args.belt_edges_px, "belt-edges-px") if args.belt_edges_px else None
            return _calibrate_and_save(
                base, px_pts, mm_pts, output, overlay_out, args.grid_step_mm, belt_edges_px=belt_edges_px
            )

        try:
            return _run_gui(args, output, overlay_out)
        finally:
            cv2.destroyAllWindows()
    except (ValueError, OSError) as exc:
        print(f"[ERROR] {exc}")
        return 2


if __name__ == "__main__":
    sys.exit(main())
