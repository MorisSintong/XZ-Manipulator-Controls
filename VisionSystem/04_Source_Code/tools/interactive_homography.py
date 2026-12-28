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
from utils.uart_protocol import PixelToConveyorMapper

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


def _calibrate_and_save(
    base: np.ndarray,
    px_pts: list[Point],
    mm_pts: list[Point],
    output: Path,
    overlay_out: Path,
    grid_step_mm: float,
) -> int:
    preserved_belt_meta: dict[str, float] | None = None
    if output.is_file():
        try:
            existing = json.loads(output.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            print(f"[PERINGATAN] Gagal membaca metadata lama dari {output}: {exc}")
            existing = None
        if isinstance(existing, dict) and isinstance(existing.get("conveyor_belt_mm"), dict):
            preserved_belt_meta = {
                str(k): float(v)
                for k, v in existing["conveyor_belt_mm"].items()
                if isinstance(v, (int, float)) and math.isfinite(float(v))
            }
            if preserved_belt_meta:
                print(
                    "[INFO] Metadata conveyor_belt_mm lama dipertahankan. "
                    "Verifikasi kembali offset X0 bila posisi kamera/rel fisik berubah."
                )

    mapper = PixelToConveyorMapper.from_point_correspondences(px_pts, mm_pts)
    overlay = render_homography_overlay(base, mapper, px_pts, mm_pts, grid_step_mm)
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
            conveyor_belt_mm=preserved_belt_meta,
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
    """State klik pada frame beku."""

    def __init__(self, preset_px: list[Point], preset_mm: list[Point], mm_script: list[Point] | None):
        self.px: list[Point] = list(preset_px)
        self.mm: list[Point] = list(preset_mm)
        self.mm_script = mm_script
        self.pending: list[Point] = []
        self.undo_requested = False

    def on_mouse(self, event: int, x: int, y: int, _flags: int, _param: object) -> None:
        if event == cv2.EVENT_LBUTTONDOWN:
            self.pending.append((float(x), float(y)))
        elif event == cv2.EVENT_RBUTTONDOWN:
            self.undo_requested = True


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
    help_text = "Klik=tambah | Z/klik kanan=undo | ENTER/C=hitung | S=simpan | Q/ESC=keluar"
    status = help_text
    view = _draw_clicking(frame, session, status)
    mapper: PixelToConveyorMapper | None = None
    _open_fitted_window(frame.shape[1], frame.shape[0])
    cv2.setMouseCallback(WINDOW_NAME, session.on_mouse)
    print(f"[INFO] {help_text}")

    while True:
        dirty = False
        while session.pending:
            click = session.pending.pop(0)
            idx = len(session.px) + 1
            if mm_script is not None:
                if idx > len(mm_script):
                    print(f"[PERINGATAN] Semua {len(mm_script)} titik --mm sudah dipakai; klik diabaikan.")
                    continue
                world = mm_script[idx - 1]
                print(f"  Titik #{idx}: px=({click[0]:.0f},{click[1]:.0f}) -> mm=({world[0]:g},{world[1]:g})")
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
            dirty = True
        if session.undo_requested:
            session.undo_requested = False
            if session.px:
                session.px.pop()
                session.mm.pop()
                mapper = None
                dirty = True
        if dirty:
            status = f"{len(session.px)} titik | ENTER/C = hitung (min 4)"
            view = _draw_clicking(frame, session, status)

        cv2.imshow(WINDOW_NAME, view)
        key = cv2.waitKey(30) & 0xFF
        if cv2.getWindowProperty(WINDOW_NAME, cv2.WND_PROP_VISIBLE) < 1:
            return 1
        if key in (ord("q"), ord("Q"), 27):
            return 1
        if key in (ord("z"), ord("Z")):
            session.undo_requested = True
        elif key in (13, ord("c"), ord("C")):
            if len(session.px) < 4:
                view = _draw_clicking(frame, session, f"Butuh minimal 4 titik (baru {len(session.px)})")
                continue
            try:
                mapper = PixelToConveyorMapper.from_point_correspondences(session.px, session.mm)
                view = render_homography_overlay(frame, mapper, session.px, session.mm, args.grid_step_mm)
                print(f"[OK] RMS = {mapper.homography_rms_error_mm:.3f} mm | tekan S untuk menyimpan")
            except ValueError as exc:
                print(f"[ERROR] {exc}")
                view = _draw_clicking(frame, session, f"Gagal: {exc}"[:90])
        elif key in (ord("s"), ord("S")):
            if mapper is None:
                view = _draw_clicking(frame, session, "Hitung dulu dengan ENTER/C sebelum menyimpan")
                continue
            return _calibrate_and_save(frame, session.px, session.mm, output, overlay_out, args.grid_step_mm)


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
            return _calibrate_and_save(base, px_pts, mm_pts, output, overlay_out, args.grid_step_mm)

        try:
            return _run_gui(args, output, overlay_out)
        finally:
            cv2.destroyAllWindows()
    except (ValueError, OSError) as exc:
        print(f"[ERROR] {exc}")
        return 2


if __name__ == "__main__":
    sys.exit(main())
