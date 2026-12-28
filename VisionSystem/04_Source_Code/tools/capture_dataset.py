"""
Pengambil Dataset & Pencatat Kualitas Frame
===========================================
Mengambil frame dari kamera / video / RTSP, menyimpannya sebagai PNG dan
mencatat metadata (kecerahan + ketajaman) ke ``metadata.csv``.

Contoh:
    python capture_dataset.py --source 0                       # GUI, kamera 0
    python capture_dataset.py --source 0 --auto --interval 2   # auto-capture tiap 2 dtk
    python capture_dataset.py --source video.mp4 --no-gui --max-frames 20

Tombol (mode GUI):
    SPACE / S : simpan frame (PNG) + catat ke metadata.csv
    A         : aktif/nonaktifkan auto-capture tiap --interval detik
    R         : mulai/hentikan rekam video mentah (recording_<YYYYMMDD_HHMMSS>.mp4)
    G         : tampilkan/sembunyikan grid + garis inspeksi
    Q / ESC   : keluar
"""

from __future__ import annotations

import argparse
import csv
import sys
import time
from datetime import datetime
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
    print_available_cameras,
)

ROOT_DIR = Path(__file__).resolve().parents[2]
RESULT_DIR = ROOT_DIR / "05_Hasil_Pengujian"
DEFAULT_CAMERA_CONFIG = ROOT_DIR / "camera_config.json"

CSV_HEADER = [
    "filename",
    "timestamp_iso",
    "frame_idx",
    "width",
    "height",
    "mean_brightness",
    "sharpness_laplacian_var",
]
DEFAULT_NO_GUI_FRAMES = 10
MAX_CONSECUTIVE_READ_FAIL = 30
HUD_EVERY_N_FRAMES = 5
WINDOW_NAME = "Capture Dataset"


def compute_frame_metrics(frame_bgr: np.ndarray) -> tuple[float, float]:
    """Hitung ``(mean_brightness, sharpness_laplacian_var)`` dari satu frame."""
    if frame_bgr.ndim == 2:
        gray = frame_bgr
    else:
        gray = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2GRAY)
    brightness = float(np.mean(gray))
    sharpness = float(cv2.Laplacian(gray, cv2.CV_64F).var())
    return brightness, sharpness


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Ambil dataset gambar + catat kualitas frame (kecerahan & ketajaman).",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    parser.add_argument("--source", default="0",
                        help="Sumber: indeks kamera (angka), path video, atau URL RTSP (default: 0)")
    parser.add_argument("--output-dir", default=None,
                        help="Folder keluaran (default: 05_Hasil_Pengujian/dataset_<YYYYMMDD_HHMMSS>)")
    parser.add_argument("--prefix", default="cap", help="Awalan nama file PNG (default: cap)")
    parser.add_argument("--width", type=int, default=None, help="Lebar frame yang diminta dari kamera")
    parser.add_argument("--height", type=int, default=None, help="Tinggi frame yang diminta dari kamera")
    parser.add_argument("--fps", type=float, default=None, help="FPS yang diminta dari kamera")
    parser.add_argument("--interval", type=float, default=1.0,
                        help="Jeda auto-capture dalam detik (default: 1.0; 0 = setiap frame)")
    parser.add_argument("--auto", action="store_true", help="Mulai auto-capture langsung")
    parser.add_argument("--max-frames", type=int, default=0,
                        help="Batas jumlah frame tersimpan (0 = tak terbatas; "
                             f"mode --no-gui memakai {DEFAULT_NO_GUI_FRAMES})")
    parser.add_argument("--inspection-line", type=float, default=0.5,
                        help="Posisi garis inspeksi sebagai fraksi tinggi frame (default: 0.5)")
    parser.add_argument("--no-gui", action="store_true", help="Mode headless tanpa jendela (batch/CI)")
    add_camera_args(parser, default_backend="auto", include_source=False, include_res_fps=False)
    return parser.parse_args()


def _source_fps(cap: BaseCameraSource | cv2.VideoCapture, default: float = 30.0) -> float:
    if hasattr(cap, "get_fps"):
        return float(cap.get_fps(default=default))
    fps = float(cap.get(cv2.CAP_PROP_FPS))
    return fps if (fps > 0 and fps == fps) else default


def open_source(args: argparse.Namespace) -> tuple[BaseCameraSource, bool]:
    """Buka sumber kamera (OpenCV / Hikrobot MVS SDK) atau file video."""
    src_str = str(args.source)
    if (
        getattr(args, "camera_config", None) is None
        and getattr(args, "camera_backend", "auto") != "opencv"
        and src_str.isdigit()
        and DEFAULT_CAMERA_CONFIG.is_file()
    ):
        args.camera_config = str(DEFAULT_CAMERA_CONFIG)
        print(f"[INFO] Memuat profil kamera otomatis: {DEFAULT_CAMERA_CONFIG.name}")
    elif getattr(args, "camera_config", None) and str(args.camera_config).lower() == "none":
        args.camera_config = None
    cap = create_camera_from_args(args)
    is_file = (
        cap.backend_name == "opencv"
        and not src_str.isdigit()
        and Path(src_str).is_file()
    )
    return cap, is_file


class DatasetWriter:
    """Menyimpan PNG berurutan dan menambah baris ke metadata.csv."""

    def __init__(self, output_dir: Path, prefix: str) -> None:
        self.output_dir = output_dir
        self.prefix = prefix
        output_dir.mkdir(parents=True, exist_ok=True)
        self.count = 0
        self._next_no = 1 + max(
            (int(p.stem.rsplit("_", 1)[-1])
             for p in output_dir.glob(f"{prefix}_*.png")
             if p.stem.rsplit("_", 1)[-1].isdigit()),
            default=0,
        )
        csv_path = output_dir / "metadata.csv"
        is_new = not csv_path.exists() or csv_path.stat().st_size == 0
        self._fh = open(csv_path, "a", newline="", encoding="utf-8")
        self._writer = csv.writer(self._fh)
        if is_new:
            self._writer.writerow(CSV_HEADER)

    def save(self, frame: np.ndarray, frame_idx: int) -> tuple[str, float, float]:
        name = f"{self.prefix}_{self._next_no:05d}.png"
        if not cv2.imwrite(str(self.output_dir / name), frame):
            raise OSError(f"Gagal menulis {self.output_dir / name}")
        self._next_no += 1
        self.count += 1
        brightness, sharpness = compute_frame_metrics(frame)
        h, w = frame.shape[:2]
        self._writer.writerow([
            name, datetime.now().isoformat(timespec="milliseconds"), frame_idx,
            w, h, f"{brightness:.2f}", f"{sharpness:.2f}",
        ])
        self._fh.flush()
        return name, brightness, sharpness

    def close(self) -> None:
        self._fh.close()


def draw_overlay(frame: np.ndarray, show_grid: bool, line_frac: float) -> None:
    h, w = frame.shape[:2]
    if show_grid:
        for i in (1, 2):
            cv2.line(frame, (w * i // 3, 0), (w * i // 3, h), (255, 255, 255), 1)
            cv2.line(frame, (0, h * i // 3), (w, h * i // 3), (255, 255, 255), 1)
        y = int(np.clip(line_frac, 0.0, 1.0) * h)
        cv2.line(frame, (0, y), (w, y), (0, 255, 255), 2)
        cv2.putText(frame, "GARIS INSPEKSI", (8, max(14, y - 6)),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 255), 1, cv2.LINE_AA)


def draw_hud(frame: np.ndarray, lines: list[str]) -> None:
    for i, text in enumerate(lines):
        y = 20 + i * 20
        cv2.putText(frame, text, (8, y), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 0, 0), 3, cv2.LINE_AA)
        cv2.putText(frame, text, (8, y), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1, cv2.LINE_AA)


def run_no_gui(cap: BaseCameraSource | cv2.VideoCapture, writer: DatasetWriter, args: argparse.Namespace, is_file: bool) -> int:
    max_frames = args.max_frames if args.max_frames > 0 else DEFAULT_NO_GUI_FRAMES
    src_fps = _source_fps(cap)
    frame_idx = 0
    last_save_t: float | None = None
    fails = 0
    while writer.count < max_frames:
        ok, frame = cap.read()
        if not ok or frame is None:
            if is_file:
                break
            fails += 1
            if fails >= MAX_CONSECUTIVE_READ_FAIL:
                break
            continue
        fails = 0
        # File video: waktu mengikuti indeks frame; kamera/stream: jam dinding.
        now = frame_idx / src_fps if is_file else time.monotonic()
        if args.interval <= 0 or last_save_t is None or now - last_save_t >= args.interval:
            name, bright, sharp = writer.save(frame, frame_idx)
            last_save_t = now
            print(f"[{writer.count}/{max_frames}] {name}  kecerahan={bright:.1f}  ketajaman={sharp:.1f}")
        frame_idx += 1
    if writer.count == 0:
        print("ERROR: Tidak ada frame yang berhasil dibaca dari sumber.", file=sys.stderr)
        return 1
    return 0


def run_gui(cap: BaseCameraSource | cv2.VideoCapture, writer: DatasetWriter, args: argparse.Namespace, is_file: bool) -> int:
    src_fps = _source_fps(cap)
    backend_tag = getattr(cap, "backend_name", "opencv").upper()
    video_writer: cv2.VideoWriter | None = None
    recording = False
    auto = args.auto
    show_grid = True
    frame_idx = 0
    last_auto_t = (0.0 if is_file else time.monotonic()) - max(args.interval, 0.0)
    fails = 0
    last_msg = ""
    metrics = (0.0, 0.0)
    got_frame = False
    window_ready = False
    try:
        while True:
            ok, frame = cap.read()
            if not ok or frame is None:
                if is_file:
                    break
                fails += 1
                if fails >= MAX_CONSECUTIVE_READ_FAIL:
                    break
                if cv2.waitKey(10) & 0xFF in (27, ord("q"), ord("Q")):
                    break
                continue
            fails = 0
            got_frame = True

            if not window_ready:
                cv2.namedWindow(WINDOW_NAME, cv2.WINDOW_NORMAL)
                fh, fw = frame.shape[:2]
                scale = min(960.0 / max(fw, 1), 720.0 / max(fh, 1), 1.0)
                cv2.resizeWindow(WINDOW_NAME, max(320, int(fw * scale)), max(240, int(fh * scale)))
                window_ready = True

            if recording:
                if video_writer is None:
                    h, w = frame.shape[:2]
                    stamp = f"{datetime.now():%Y%m%d_%H%M%S}"
                    rec_path = writer.output_dir / f"recording_{stamp}.mp4"
                    rec_idx = 1
                    while rec_path.exists():
                        rec_path = writer.output_dir / f"recording_{stamp}_{rec_idx}.mp4"
                        rec_idx += 1
                    candidate_writer = cv2.VideoWriter(
                        str(rec_path),
                        cv2.VideoWriter_fourcc(*"mp4v"), src_fps, (w, h))
                    if not candidate_writer.isOpened():
                        candidate_writer.release()
                        recording = False
                        last_msg = f"ERROR: gagal membuka rekaman {rec_path.name}"
                        print(f"[ERROR] Gagal membuka VideoWriter: {rec_path}", file=sys.stderr)
                    else:
                        video_writer = candidate_writer
                        last_msg = f"Merekam: {rec_path.name}"
                if video_writer is not None:
                    video_writer.write(frame)

            if frame_idx % HUD_EVERY_N_FRAMES == 0:
                metrics = compute_frame_metrics(frame)

            # File video: waktu deterministik dari frame_idx / src_fps; kamera/stream: jam dinding.
            now = frame_idx / src_fps if is_file else time.monotonic()
            do_save = False
            if auto and (args.interval <= 0 or now - last_auto_t >= args.interval):
                do_save = True
                last_auto_t = now

            display = frame.copy()
            draw_overlay(display, show_grid, args.inspection_line)
            limit = f"/{args.max_frames}" if args.max_frames > 0 else ""
            draw_hud(display, [
                f"Backend: {backend_tag}   Tersimpan: {writer.count}{limit}   Frame: {frame_idx}",
                f"Kecerahan: {metrics[0]:.1f}   Ketajaman: {metrics[1]:.1f}",
                f"AUTO: {'ON' if auto else 'OFF'}   REC: {'ON' if recording else 'OFF'}   GRID: {'ON' if show_grid else 'OFF'}",
                "SPACE/S=simpan A=auto R=rekam G=grid Q/ESC=keluar",
                last_msg,
            ])
            cv2.imshow(WINDOW_NAME, display)
            key = cv2.waitKey(1) & 0xFF

            if key in (27, ord("q"), ord("Q")):
                break
            if key in (32, ord("s"), ord("S")):
                do_save = True
            elif key in (ord("a"), ord("A")):
                auto = not auto
                last_auto_t = now - max(args.interval, 0.0)
            elif key in (ord("g"), ord("G")):
                show_grid = not show_grid
            elif key in (ord("r"), ord("R")):
                recording = not recording
                if not recording and video_writer is not None:
                    video_writer.release()
                    video_writer = None

            if do_save:
                name, bright, sharp = writer.save(frame, frame_idx)
                last_msg = f"Disimpan: {name}"
                print(f"[{writer.count}] {name}  kecerahan={bright:.1f}  ketajaman={sharp:.1f}")
                if 0 < args.max_frames <= writer.count:
                    break
            frame_idx += 1
    finally:
        if video_writer is not None:
            video_writer.release()
        cv2.destroyAllWindows()
    if not got_frame:
        print("ERROR: Tidak ada frame yang berhasil dibaca dari sumber.", file=sys.stderr)
        return 1
    return 0


def main() -> int:
    args = parse_args()
    if args.list_cameras:
        print_available_cameras(sdk_path=args.sdk_path)
        return 0

    out_dir = (Path(args.output_dir) if args.output_dir
               else RESULT_DIR / f"dataset_{datetime.now():%Y%m%d_%H%M%S}")

    try:
        cap, is_file = open_source(args)
    except (RuntimeError, OSError, ImportError, ValueError) as exc:
        print(f"ERROR: Gagal inisialisasi kamera ({args.camera_backend}): {exc}", file=sys.stderr)
        return 1

    writer: DatasetWriter | None = None
    try:
        if not cap.is_opened():
            print(
                f"ERROR: Sumber '{args.camera_serial or args.source}' ({args.camera_backend}) tidak dapat dibuka.",
                file=sys.stderr,
            )
            return 1

        print(f"Kamera aktif   : {cap.device_label}")
        writer = DatasetWriter(out_dir, args.prefix)
        print(f"Folder keluaran: {out_dir}")
        if args.no_gui:
            code = run_no_gui(cap, writer, args, is_file)
        else:
            code = run_gui(cap, writer, args, is_file)
        print(f"Selesai. {writer.count} frame tersimpan di {out_dir}")
        return code
    finally:
        cap.release()
        if writer is not None:
            writer.close()


if __name__ == "__main__":
    sys.exit(main())
