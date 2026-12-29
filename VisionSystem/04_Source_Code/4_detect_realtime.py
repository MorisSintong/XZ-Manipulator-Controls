"""
===============================================================================
  4_detect_realtime.py — SISTEM DETEKSI REAL-TIME + KOMUNIKASI UART STM32
  Tugas Akhir: Quality Control Kapasitor Berdasarkan Polaritas
  Husein Alhamid (4212301035)
===============================================================================

  REVISION v2.0 (Remediation):
  - Integrated ConveyorTracker for spatial object tracking and debounce
  - Upgraded to binary framed UART protocol with CRC16 checksum
  - Added pixel-to-mm coordinate mapping for STM32 Cartesian manipulator
  - Each capacitor triggers EXACTLY ONE UART command when crossing inspection line
  - Prevents frame-rate UART flooding
===============================================================================
"""

import argparse
import csv
import io
import json
import math
import sys
import threading
import time
from collections import deque
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

if sys.stdout.encoding != "utf-8":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

import cv2
import numpy as np
import torch
from ultralytics import YOLO

ROOT_DIR = Path(__file__).parent.parent.resolve()

from utils.angle_calculator import (
    analisis_sudut_kontur,
    estimate_body_diameter_mm,
    evaluasi_qc_dan_servo,
    extract_padded_roi_with_origin,
    gambar_anotasi,
    suppress_overlapping_boxes,
)
from utils.camera_source import (
    create_camera_from_args,
    list_hikrobot_devices,
)
from utils.conveyor_tracker import VALID_FLOW_DIRS, ConveyorTracker
from utils.uart_handler import KoneksiUART
from utils.uart_protocol import (
    DEFAULT_MACHINE_X_MAX_MM,
    DEFAULT_MACHINE_X_MIN_MM,
    DEFAULT_SIZE_MEDIUM_MAX_MM,
    DEFAULT_SIZE_SMALL_MAX_MM,
    SIZE_BUCKET_DEFAULT,
    SIZE_BUCKET_NAMES,
    PixelToConveyorMapper,
    XSafetyGuard,
    classify_diameter_bucket,
    format_ascii_debug,
)

DEFAULT_MODEL = ROOT_DIR / "03_Models" / "best.pt"
DEFAULT_CAMERA_CONFIG = ROOT_DIR / "camera_config.json"
DEFAULT_HOMOGRAPHY = ROOT_DIR / "homography.json"
DEFAULT_SESSIONS_DIR = ROOT_DIR / "05_Hasil_Pengujian" / "sessions"
MAX_CONSECUTIVE_TIMEOUTS = 10
PENDING_PICK_MAXLEN = 16
PREVIEW_MAX_W = 960
PREVIEW_MAX_H = 720
FIRMWARE_STATE_NAMES = {
    0: "UNHOMED",
    1: "HOMING",
    2: "READY",
    3: "BUSY",
    4: "ESTOP",
    5: "FAULT",
}
VISION_EVENT_COLUMNS = [
    "event_index",
    "timestamp_utc",
    "frame_idx",
    "track_id",
    "wire_obj_id",
    "yolo_class_id",
    "final_class_id",
    "class_name",
    "conf",
    "px_x",
    "px_y",
    "x_grid_mm",
    "x_machine_mm",
    "y_mm",
    "diameter_mm",
    "size_bucket",
    "angle_raw_deg",
    "angle_smoothed_deg",
    "angle_samples",
    "sudut_ref_deg",
    "deviasi_deg",
    "correction_cw_deg",
    "wire_corr_deg",
    "status_qc",
    "action",
    "uart_sent",
    "fps_avg",
    "yolo_ms",
    "homography_active",
]


def _normalize_wire_corr_deg(corr_cw_deg: float) -> float:
    """Konversi koreksi CW [0, 360) ke konvensi wire bertanda [-180.0, +180.0]."""
    units = round(float(corr_cw_deg) * 10) % 3600
    if units > 1800:
        units -= 3600
    return units / 10.0


class _SessionLogger:
    """Pencatat CSV event per-objek & metadata sesi pengujian untuk analisis TA."""

    def __init__(self, session_dir: Path, meta: dict):
        self.session_dir = session_dir
        self.session_dir.mkdir(parents=True, exist_ok=True)
        self.csv_path = self.session_dir / "vision_events.csv"
        self.meta_path = self.session_dir / "session_meta.json"
        self.meta = dict(meta)
        self.meta["started_utc"] = datetime.now(timezone.utc).isoformat()
        self.counts = {
            "triggered_total": 0,
            "pass_skipped": 0,
            "pick_pass": 0,
            "pick_reorient": 0,
            "pick_reject": 0,
            "x_blocked": 0,
            "uart_sent": 0,
            "uart_dropped": 0,
        }
        self._event_index = 0
        self._file = self.csv_path.open("w", newline="", encoding="utf-8")
        self._writer = csv.DictWriter(self._file, fieldnames=VISION_EVENT_COLUMNS)
        self._writer.writeheader()
        self._file.flush()

    def log_event(self, row: dict) -> None:
        self._event_index += 1
        out = {
            "event_index": self._event_index,
            "timestamp_utc": datetime.now(timezone.utc).isoformat(),
            **row,
        }
        self._writer.writerow(out)
        self._file.flush()

    def close(self, extra_summary: dict | None = None) -> None:
        self._file.close()
        payload = {
            **self.meta,
            "ended_utc": datetime.now(timezone.utc).isoformat(),
            "counts": self.counts,
        }
        if extra_summary:
            payload["summary"] = extra_summary
        self.meta_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")


def _letterbox_fast(im, imgsz: int = 640, stride: int = 32):
    """Letterbox cepat identik dengan Ultralytics LetterBox (tanpa padding bila rasio pas)."""
    h, w = im.shape[:2]
    r = min(imgsz / h, imgsz / w)
    nw, nh = round(w * r), round(h * r)
    dw = ((nw + stride - 1) // stride) * stride - nw
    dh = ((nh + stride - 1) // stride) * stride - nh
    resized = (
        cv2.resize(im, (nw, nh), interpolation=cv2.INTER_LINEAR)
        if (w, h) != (nw, nh)
        else im
    )
    if dw == 0 and dh == 0:
        return resized
    top = dh // 2
    bottom = dh - top
    left = dw // 2
    right = dw - left
    return cv2.copyMakeBorder(
        resized,
        top,
        bottom,
        left,
        right,
        cv2.BORDER_CONSTANT,
        value=(114, 114, 114),
    )


def _box_iou(
    box_a: tuple[int, int, int, int], box_b: tuple[int, int, int, int]
) -> float:
    """Hitung Intersection-over-Union dua bounding box (x1, y1, x2, y2)."""
    ax1, ay1, ax2, ay2 = box_a
    bx1, by1, bx2, by2 = box_b
    iw = max(0, min(ax2, bx2) - max(ax1, bx1))
    ih = max(0, min(ay2, by2) - max(ay1, by1))
    inter = iw * ih
    if inter <= 0:
        return 0.0
    area_a = max(0, ax2 - ax1) * max(0, ay2 - ay1)
    area_b = max(0, bx2 - bx1) * max(0, by2 - by1)
    union = area_a + area_b - inter
    return (inter / union) if union > 0 else 0.0


def _has_surrounding_clutter(
    frame: np.ndarray,
    bbox: tuple[int, int, int, int],
    bg_gray: int,
    *,
    diff_thresh: int = 10,
    min_clutter_frac: float = 0.08,
) -> bool:
    """Deteksi apakah ada tangan/objek asing di sekitar bbox yang dapat mengganggu receptive field YOLO."""
    fh, fw = frame.shape[:2]
    x1, y1, x2, y2 = bbox
    bw, bh = x2 - x1, y2 - y1
    if bw < 8 or bh < 8:
        return False
    margin = max(40, int(0.6 * max(bw, bh)))
    rx1, ry1 = max(0, x1 - margin), max(0, y1 - margin)
    rx2, ry2 = min(fw, x2 + margin), min(fh, y2 + margin)
    ring_h, ring_w = ry2 - ry1, rx2 - rx1
    if ring_h <= bh and ring_w <= bw:
        return False
    ring_mask = np.ones((ring_h, ring_w), dtype=bool)
    ring_mask[y1 - ry1 : y2 - ry1, x1 - rx1 : x2 - rx1] = False
    ring_patch = frame[ry1:ry2, rx1:rx2]
    ring_gray = (
        cv2.cvtColor(ring_patch, cv2.COLOR_BGR2GRAY)
        if ring_patch.ndim == 3
        else ring_patch
    )
    vals = ring_gray[ring_mask]
    if vals.size == 0:
        return False
    clutter_frac = float((np.abs(vals.astype(np.int16) - bg_gray) > diff_thresh).mean())
    return clutter_frac >= min_clutter_frac


def _reverify_cluttered_non_elco(
    frame: np.ndarray,
    raw_boxes: list[tuple[tuple[int, int, int, int], int, float]],
    detector: Any,
    *,
    conf: float,
    iou: float,
    max_rechecks: int = 2,
) -> list[tuple[tuple[int, int, int, int], int, float]]:
    """
    Verifikasi ulang deteksi Bukan_Kapasitor (cls 0) bila terdapat tangan/clutter di sekitarnya.

    Menempelkan isi bbox asli ke kanvas bersih sewarna sabuk (menghapus konteks tangan di
    luar bbox) lalu menjalankan ulang detektor (memakai ulang CUDA Graph yang sama).
    Objek non-elco asli tetap terbaca cls 0, sedangkan elco yang terganggu tangan kembali
    terbaca sebagai kelas elco (1 atau 2).
    """
    if not raw_boxes or not any(cls_id == 0 for _, cls_id, _ in raw_boxes):
        return raw_boxes

    fh, fw = frame.shape[:2]
    sample = frame[::8, ::8]
    if frame.ndim == 3 and frame.shape[2] >= 3:
        bg_bgr = tuple(int(np.percentile(sample[:, :, ch], 25)) for ch in range(3))
        bg_gray = round(0.114 * bg_bgr[0] + 0.587 * bg_bgr[1] + 0.299 * bg_bgr[2])
    else:
        bg_gray = int(np.percentile(sample, 25))
        bg_bgr = (bg_gray,)

    verified = list(raw_boxes)
    rechecks = 0
    for idx, (bbox, cls_id, _conf_val) in enumerate(raw_boxes):
        if cls_id != 0 or rechecks >= max_rechecks:
            continue
        x1, y1, x2, y2 = bbox
        bw, bh = x2 - x1, y2 - y1
        if bw > int(0.45 * fw) or bh > int(0.45 * fh):
            continue
        if not _has_surrounding_clutter(frame, bbox, bg_gray):
            continue
        rechecks += 1
        iso = np.empty_like(frame)
        iso[:] = bg_bgr if frame.ndim == 3 else bg_gray
        iso[y1:y2, x1:x2] = frame[y1:y2, x1:x2]
        re_boxes = detector.predict_boxes(iso, conf=conf, iou=iou)
        best_elco: tuple[tuple[int, int, int, int], int, float] | None = None
        for re_bbox, re_cls, re_conf in re_boxes:
            if re_cls in (1, 2) and re_conf >= conf and _box_iou(bbox, re_bbox) >= 0.45:
                if best_elco is None or re_conf > best_elco[2]:
                    best_elco = (re_bbox, re_cls, re_conf)
        if best_elco is not None:
            verified[idx] = best_elco
    return verified


class _FastYOLODetector:
    """Wrapper inferensi YOLO dengan FP32 CUDA Graph (presisi bit-identik, bebas overhead WDDM)."""

    def __init__(self, model: YOLO, imgsz: int = 640):
        self.model = model
        self.imgsz = int(imgsz)
        self.using_cuda_graph = False
        self._disabled = not torch.cuda.is_available()
        self._nn_mod = None
        self._stride = 32
        self._is_end2end = False
        self._nms_mod = None
        self._ops_mod = None
        self._graph = None
        self._shape = None
        self._pinned_host = None
        self._static_u8 = None
        self._static_in = None
        self._static_out = None

    def _init_cuda_graph(self, frame, conf: float, iou: float) -> bool:
        try:
            from ultralytics.utils import nms, ops

            self.model.predict(
                frame,
                device=0,
                imgsz=self.imgsz,
                conf=conf,
                iou=iou,
                agnostic_nms=True,
                verbose=False,
            )
            ab = getattr(getattr(self.model, "predictor", None), "model", None)
            if ab is None:
                print("[WARN] Akselerasi CUDA Graph dilewati (AutoBackend tidak tersedia); fallback model.predict().")
                self._disabled = True
                return False
            nn_mod = getattr(getattr(ab, "backend", None), "model", None)
            if nn_mod is None or not isinstance(nn_mod, torch.nn.Module):
                print("[WARN] Akselerasi CUDA Graph dilewati (backend bukan PyTorch nn.Module); fallback model.predict().")
                self._disabled = True
                return False
            self._nn_mod = nn_mod.eval().cuda()
            self._stride = int(getattr(ab, "stride", 32))
            self._is_end2end = bool(
                getattr(ab, "end2end", getattr(self._nn_mod, "end2end", False))
            )
            self._nms_mod = nms
            self._ops_mod = ops
            return self._capture_for_shape(frame)
        except (RuntimeError, ImportError, AttributeError, ValueError, TypeError) as exc:
            print(f"[WARN] Akselerasi CUDA Graph dilewati ({exc}); fallback model.predict().")
            self._disabled = True
            return False

    def _capture_for_shape(self, frame) -> bool:
        try:
            lb = _letterbox_fast(frame, self.imgsz, self._stride)
            lb_h, lb_w = lb.shape[:2]
            with torch.inference_mode():
                self._pinned_host = torch.empty(
                    (lb_h, lb_w, 3), dtype=torch.uint8, pin_memory=True
                )
                self._pinned_host.copy_(torch.from_numpy(lb))
                self._static_u8 = torch.empty(
                    (lb_h, lb_w, 3), dtype=torch.uint8, device="cuda"
                )
                self._static_u8.copy_(self._pinned_host, non_blocking=True)
                self._static_in = (
                    self._static_u8.permute(2, 0, 1)
                    .flip(0)
                    .unsqueeze(0)
                    .float()
                    .mul_(1.0 / 255.0)
                    .contiguous()
                )
                stream = torch.cuda.Stream()
                stream.wait_stream(torch.cuda.current_stream())
                with torch.cuda.stream(stream):
                    for _ in range(3):
                        _ = self._nn_mod(self._static_in)
                torch.cuda.current_stream().wait_stream(stream)
                graph = torch.cuda.CUDAGraph()
                with torch.cuda.graph(graph):
                    inp = (
                        self._static_u8.permute(2, 0, 1)
                        .flip(0)
                        .unsqueeze(0)
                        .float()
                        .mul_(1.0 / 255.0)
                    )
                    self._static_out = self._nn_mod(inp)
                torch.cuda.synchronize()
                self._graph = graph
                self._shape = (lb_h, lb_w)
                self.using_cuda_graph = True
                return True
        except (RuntimeError, AttributeError, ValueError, TypeError) as exc:
            print(f"[WARN] Capture CUDA Graph gagal ({exc}); fallback model.predict().")
            self._disabled = True
            self._graph = None
            self.using_cuda_graph = False
            return False

    def predict_boxes(
        self, frame, conf: float, iou: float
    ) -> list[tuple[tuple[int, int, int, int], int, float]]:
        frame_h, frame_w = frame.shape[:2]
        if not self._disabled:
            if self._graph is None:
                self._init_cuda_graph(frame, conf, iou)
            if not self._disabled and self._graph is not None:
                lb = _letterbox_fast(frame, self.imgsz, self._stride)
                if lb.shape[:2] != self._shape:
                    self._capture_for_shape(frame)
            if not self._disabled and self._graph is not None:
                try:
                    with torch.inference_mode():
                        self._pinned_host.copy_(torch.from_numpy(lb))
                        self._static_u8.copy_(self._pinned_host, non_blocking=True)
                        self._graph.replay()
                        preds = self._nms_mod.non_max_suppression(
                            self._static_out,
                            conf,
                            iou,
                            agnostic=True,
                            max_det=300,
                            end2end=self._is_end2end,
                        )[0]
                        if len(preds) == 0:
                            return []
                        preds = preds.clone()
                        preds[:, :4] = self._ops_mod.scale_boxes(
                            self._shape, preds[:, :4], frame.shape
                        )
                        arr = preds.cpu().numpy()
                    detections: list[tuple[tuple[int, int, int, int], int, float]] = []
                    for row in arr:
                        x1 = min(max(int(row[0]), 0), frame_w)
                        y1 = min(max(int(row[1]), 0), frame_h)
                        x2 = min(max(int(row[2]), 0), frame_w)
                        y2 = min(max(int(row[3]), 0), frame_h)
                        detections.append(((x1, y1, x2, y2), int(row[5]), float(row[4])))
                    return suppress_overlapping_boxes(detections, iou)
                except (RuntimeError, AttributeError, ValueError, TypeError) as exc:
                    print(f"[WARN] Replay CUDA Graph gagal ({exc}); fallback model.predict().")
                    self._disabled = True
                    self._graph = None
                    self.using_cuda_graph = False

        results = self.model.predict(
            frame,
            imgsz=self.imgsz,
            conf=conf,
            iou=iou,
            agnostic_nms=True,
            verbose=False,
        )
        detections = []
        for r in results:
            b = r.boxes
            if b is None or len(b) == 0:
                continue
            xyxy_all = b.xyxy.cpu().numpy().astype(int)
            cls_all = b.cls.int().tolist()
            conf_all = b.conf.tolist()
            for xyxy, cls_id, conf_val in zip(xyxy_all, cls_all, conf_all):
                x1 = min(max(int(xyxy[0]), 0), frame_w)
                y1 = min(max(int(xyxy[1]), 0), frame_h)
                x2 = min(max(int(xyxy[2]), 0), frame_w)
                y2 = min(max(int(xyxy[3]), 0), frame_h)
                detections.append(((x1, y1, x2, y2), cls_id, conf_val))
        return suppress_overlapping_boxes(detections, iou)


class _LatestFrameGrabber:
    """Thread pembaca frame terbaru agar cap.read() berjalan paralel dengan inferensi GPU."""

    def __init__(self, cap):
        self._cap = cap
        self._cond = threading.Condition()
        self._stop = threading.Event()
        self._latest_frame = None
        self._seq = 0
        self._failed_reads = 0
        self._thread = threading.Thread(target=self._run, daemon=True)

    def start(self) -> None:
        self._thread.start()

    def _run(self) -> None:
        while not self._stop.is_set():
            ok, frame = self._cap.read()
            with self._cond:
                if ok and frame is not None:
                    self._latest_frame = frame
                    self._seq += 1
                    self._failed_reads = 0
                    self._cond.notify_all()
                else:
                    self._failed_reads += 1
                    self._cond.notify_all()
            if not ok and getattr(self._cap, "backend_name", "") != "sdk":
                time.sleep(0.01)

    def read_next(self, last_seq: int, timeout_s: float = 1.0):
        with self._cond:
            if not self._cond.wait_for(
                lambda: self._seq > last_seq
                or self._failed_reads > 0
                or self._stop.is_set(),
                timeout=timeout_s,
            ):
                return False, None, last_seq
            if self._seq > last_seq and self._latest_frame is not None:
                return True, self._latest_frame, self._seq
            self._failed_reads = 0
            return False, None, last_seq

    def stop(self) -> None:
        self._stop.set()
        with self._cond:
            self._cond.notify_all()
        self._thread.join(timeout=1.5)


def print_available_cameras(sdk_path: str | None = None) -> None:
    """Tampilkan daftar kamera Hikrobot MVS SDK yang terdeteksi."""
    print("=" * 70)
    print("  DAFTAR KAMERA HIKROBOT MVS SDK")
    print("=" * 70)
    try:
        devices = list_hikrobot_devices(sdk_path=sdk_path)
    except (RuntimeError, OSError, ImportError) as exc:
        print(f"  [!] Tidak dapat mengakses MVS SDK: {exc}")
        print("  [i] Untuk kamera OpenCV biasa, gunakan --camera-backend opencv --source 0")
        return

    if not devices:
        print("  (Tidak ada kamera Hikrobot USB3/GigE yang terdeteksi)")
        return

    for dev in devices:
        print(
            f"  [{dev.index}] {dev.transport:<4} | Model: {dev.model_name:<18} | "
            f"Serial: {dev.serial_number}"
        )


def detect_realtime(args):
    if args.list_cameras:
        print_available_cameras(sdk_path=args.sdk_path)
        return

    if not (
        math.isfinite(args.size_small_max_mm)
        and math.isfinite(args.size_medium_max_mm)
        and 0.0 < args.size_small_max_mm < args.size_medium_max_mm
    ):
        print(
            "[ERROR] Ambang bucket ukuran tidak valid: "
            f"--size-small-max-mm={args.size_small_max_mm}, "
            f"--size-medium-max-mm={args.size_medium_max_mm} "
            "(harus finite dengan 0 < small < medium)"
        )
        sys.exit(2)

    model_path = Path(args.weights)
    if not model_path.exists():
        print(f"[ERROR] Bobot model tidak ditemukan: {model_path}")
        sys.exit(1)

    # Otomatis muat VisionSystem/camera_config.json bila ada & tidak dinonaktifkan
    if (
        args.camera_config is None
        and args.camera_backend != "opencv"
        and str(args.source).isdigit()
        and DEFAULT_CAMERA_CONFIG.is_file()
    ):
        args.camera_config = str(DEFAULT_CAMERA_CONFIG)

    # Otomatis muat VisionSystem/homography.json bila ada & tidak dinonaktifkan
    if args.homography is None and DEFAULT_HOMOGRAPHY.is_file():
        args.homography = str(DEFAULT_HOMOGRAPHY)
    elif args.homography and args.homography.lower() == "none":
        args.homography = None

    session_dir: Path | None = None
    if not args.no_log:
        if args.session_dir:
            session_dir = Path(args.session_dir)
        else:
            stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            session_dir = DEFAULT_SESSIONS_DIR / f"session_{stamp}"

    print("=" * 70)
    print("  DETEKSI REAL-TIME QC KAPASITOR v2.1 — HUSEIN ALHAMID")
    print("=" * 70)
    print(f"  Model Weights : {model_path.name} (conf >= {args.conf:.2f})")
    print(f"  Camera Backend: {args.camera_backend.upper()}")
    print(f"  Camera Source : {args.camera_serial or args.source}")
    print(
        f"  Camera Config : {args.camera_config if (args.camera_config and args.camera_config.lower() != 'none') else 'Default (tanpa preset)'}"
    )
    print(f"  UART Port     : {args.uart_port if not args.no_uart else 'DISABLED'}")
    print("  Protocol      : Binary Framed (CRC16); debug display is local only")
    print(
        f"  Tracking      : flow={args.flow_dir.upper()} | line @ {args.inspection_line:.0%} | window={args.angle_window}"
    )
    print(
        f"  Elco Benar    : {'PICK ke bin PASS (--pick-pass)' if args.pick_pass else 'LEWAT tanpa di-pick (default)'}"
    )
    if session_dir is not None:
        print(f"  Session Log   : {session_dir}")
    print("=" * 70)

    model = YOLO(str(model_path))
    class_names = model.names
    detector = _FastYOLODetector(model, imgsz=args.imgsz)

    # Buka Kamera (OpenCV atau Hikrobot MVS SDK)
    try:
        cap = create_camera_from_args(args)
    except (RuntimeError, OSError, ImportError, ValueError) as exc:
        print(f"[ERROR] Gagal inisialisasi kamera ({args.camera_backend}): {exc}")
        sys.exit(1)

    uart = None
    session_logger = None
    video_writer = None
    try:
        if not cap.is_opened():
            print(
                f"[ERROR] Tidak dapat membuka sumber kamera ({args.camera_backend}): "
                f"{args.camera_serial or args.source}"
            )
            sys.exit(1)
        print(f"  Active Camera : {cap.device_label} (Sensor FPS: {cap.get_fps():.2f})")

        if cap.backend_name == "opencv" and any(
            v is not None
            for v in (
                args.exposure,
                args.gain,
                args.pixel_format,
                args.offset_x,
                args.offset_y,
                args.binning_x,
                args.binning_y,
                args.wb_auto,
                args.user_set,
            )
        ):
            print(
                "[WARN] Parameter khusus SDK (--exposure/--gain/--pixel-format/--offset-x/"
                "--offset-y/--binning-x/--binning-y/--wb-auto/--user-set) diabaikan pada OpenCV."
            )

        # Inisialisasi Pixel-to-Conveyor Mapper (linear atau kalibrasi homography 3x3)
        coord_mapper = PixelToConveyorMapper(
            pixels_per_mm_x=args.px_per_mm_x, pixels_per_mm_y=args.px_per_mm_y
        )
        if args.homography:
            coord_mapper.load_homography(args.homography)
            rms_note = (
                f" (RMS={coord_mapper.homography_rms_error_mm:.3f} mm)"
                if coord_mapper.homography_rms_error_mm is not None
                else ""
            )
            print(f"[✓] Homography aktif: {args.homography}{rms_note}")
        elif not args.no_uart:
            print(
                "[WARN] Homography BELUM aktif (fallback linear "
                f"{args.px_per_mm_x}x{args.px_per_mm_y} px/mm). "
                "Kalibrasi VisionSystem/homography.json sebelum uji pick fisik!"
            )

        x_offset_mm = 0.0
        if args.x_offset_mm is not None:
            x_offset_mm = float(args.x_offset_mm)
        elif (
            coord_mapper.belt_metadata is not None
            and "x_offset_mm" in coord_mapper.belt_metadata
        ):
            x_offset_mm = float(coord_mapper.belt_metadata["x_offset_mm"])

        x_guard: XSafetyGuard | None = None
        if coord_mapper.homography is not None and not args.no_x_guard:
            try:
                x_guard = XSafetyGuard.from_homography_metadata(
                    coord_mapper.belt_metadata,
                    belt_x_min_mm=args.belt_x_min_mm,
                    belt_x_max_mm=args.belt_x_max_mm,
                    belt_margin_mm=args.belt_margin_mm,
                    x_offset_mm=x_offset_mm,
                    machine_x_min_mm=args.x_machine_min_mm,
                    machine_x_max_mm=args.x_machine_max_mm,
                )
            except ValueError as exc:
                print(f"[ERROR] Konfigurasi pengaman batas X tidak valid: {exc}")
                sys.exit(2)
            print(
                f"[✓] Pengaman batas X aktif: "
                f"X_grid=[{x_guard.effective_grid_x_min_mm:.1f}, {x_guard.effective_grid_x_max_mm:.1f}] mm "
                f"(sabuk [{x_guard.belt_x_min_mm:.1f}, {x_guard.belt_x_max_mm:.1f}] mm, "
                f"margin {x_guard.belt_margin_mm:.1f} mm, X0={x_guard.x_offset_mm:+.1f} mm, "
                f"soft-limit mesin [{x_guard.machine_x_min_mm:.1f}, {x_guard.machine_x_max_mm:.1f}] mm)"
            )
        elif args.no_x_guard:
            print(
                f"[WARN] Pengaman batas X sisi host DINONAKTIFKAN (--no-x-guard); "
                f"transformasi X0={x_offset_mm:+.1f} mm tetap aktif."
            )

        x_ruler_ticks: list[tuple[int, int]] = []
        x_guard_lines: list[tuple[str, tuple[int, int], tuple[int, int]]] = []
        if coord_mapper.homography is not None:
            _ruler_mm = (0, 20, 40, 60, 80, 100, 120, 140, 160, 180, 190, 200)
            _h_inv = np.linalg.inv(coord_mapper.homography)
            _ruler_pts = np.array(
                [[[float(xm), 0.0]] for xm in _ruler_mm], dtype=np.float64
            )
            _ruler_px = cv2.perspectiveTransform(_ruler_pts, _h_inv).reshape(-1, 2)
            x_ruler_ticks = [
                (xm, round(float(pt[0])))
                for xm, pt in zip(_ruler_mm, _ruler_px, strict=True)
            ]
            if x_guard is not None:
                for lbl, gx in (
                    (f"X_MIN {x_guard.effective_grid_x_min_mm:.1f}", x_guard.effective_grid_x_min_mm),
                    (f"X_MAX {x_guard.effective_grid_x_max_mm:.1f}", x_guard.effective_grid_x_max_mm),
                ):
                    seg = cv2.perspectiveTransform(
                        np.array([[[gx, -25.0]], [[gx, 160.0]]], dtype=np.float64),
                        _h_inv,
                    ).reshape(2, 2)
                    x_guard_lines.append(
                        (
                            lbl,
                            (round(float(seg[0, 0])), round(float(seg[0, 1]))),
                            (round(float(seg[1, 0])), round(float(seg[1, 1]))),
                        )
                    )

        if session_dir is not None:
            session_logger = _SessionLogger(
                session_dir,
                {
                    "weights": str(model_path),
                    "camera_backend": cap.backend_name,
                    "camera_device": cap.device_label,
                    "camera_config": args.camera_config,
                    "conf": args.conf,
                    "iou": args.iou,
                    "flow_dir": args.flow_dir,
                    "inspection_line": args.inspection_line,
                    "angle_window": args.angle_window,
                    "pick_pass": args.pick_pass,
                    "homography": args.homography,
                    "homography_rms_mm": coord_mapper.homography_rms_error_mm,
                    "x_guard": x_guard.to_metadata() if x_guard is not None else None,
                    "uart_port": None if args.no_uart else args.uart_port,
                    "steps_per_rev": args.steps_per_rev,
                    "corr_timeout_s": args.corr_timeout,
                },
            )

        # Inisialisasi UART ke STM32 (dengan config xz_firmware 128 ustep = 25600 steps/rev)
        if not args.no_uart:
            diag_cfg = {
                "config_id": 1,
                "qualified": True,
                "x_lead_um": 40000,
                "z_lead_um": 8000,
                "steps_per_rev": args.steps_per_rev,
            }
            stm32_csv = (
                session_dir / "stm32_diag.csv" if session_dir is not None else None
            )
            uart = KoneksiUART(
                port=args.uart_port,
                baudrate=args.baudrate,
                csv_path=stm32_csv,
                config=diag_cfg,
                timeout=args.corr_timeout,
            )

        # Inisialisasi Conveyor Tracker dengan arah aliran & circular-median angle smoothing
        tracker = ConveyorTracker(
            max_disappeared=args.max_disappeared,
            max_distance=args.max_distance,
            inspection_line_y=args.inspection_line,
            angle_window=args.angle_window,
            flow_dir=args.flow_dir,
        )

        print(
            "\n[✓] Kamera aktif! Kontrol: [H] Home | [N] Home+Ack R-Neutral | [A] Abort | [S] Screenshot | [Q] Keluar"
        )
        window_name = "QC Kapasitor Real-Time v2.1 (Husein TA)"
        window_initialized = False
        window_pos: tuple[int, int] | None = None
        if args.window_pos:
            parts = [p.strip() for p in args.window_pos.split(",")]
            if len(parts) != 2:
                print(f"[ERROR] Format --window-pos harus 'X,Y', diterima {args.window_pos!r}.")
                sys.exit(2)
            window_pos = (int(parts[0]), int(parts[1]))
        window_size: tuple[int, int] | None = None
        if args.window_size:
            parts = [p.strip() for p in args.window_size.split(",")]
            if len(parts) != 2:
                print(f"[ERROR] Format --window-size harus 'W,H', diterima {args.window_size!r}.")
                sys.exit(2)
            window_size = (max(320, int(parts[0])), max(240, int(parts[1])))
        if window_pos is not None and sys.platform == "win32":
            try:
                import ctypes

                ctypes.windll.user32.SetProcessDPIAware()
            except (AttributeError, OSError):
                pass
        fps_history = deque(maxlen=30)
        pending_picks: deque[dict] = deque(maxlen=PENDING_PICK_MAXLEN)
        non_elco_inflight = False
        non_elco_cooldown_until = 0.0

        def _clear_pending_picks(reason: str) -> int:
            dropped_count = len(pending_picks)
            while pending_picks:
                dropped_item = pending_picks.popleft()
                if session_logger is not None:
                    session_logger.counts["uart_dropped"] += 1
                    session_logger.log_event(
                        {
                            **dropped_item["event_base"],
                            "action": dropped_item["action"],
                            "uart_sent": False,
                        }
                    )
            if dropped_count:
                print(
                    f"[UART] Antrean FIFO host ({dropped_count} item) dikosongkan ({reason})."
                )
            return dropped_count
        auto_home_sent = False
        frame_idx = 0
        counts_ui = {"pass": 0, "reorient": 0, "reject": 0, "blocked": 0}
        cam_src = getattr(cap, "source", None)
        is_live_camera = (
            cap.backend_name == "sdk"
            or isinstance(cam_src, int)
            or (
                isinstance(cam_src, str)
                and cam_src.lower().startswith(("rtsp://", "http://", "https://"))
            )
        )
        grabber = _LatestFrameGrabber(cap) if is_live_camera else None
        if grabber is not None:
            grabber.start()
        last_frame_seq = 0
        consecutive_timeouts = 0
        prev_loop_t = time.perf_counter()
        cg_announced = False

        try:
            while True:
                if grabber is not None:
                    ret, frame, last_frame_seq = grabber.read_next(
                        last_frame_seq, timeout_s=1.0
                    )
                else:
                    ret, frame = cap.read()
                if not ret or frame is None:
                    if is_live_camera:
                        consecutive_timeouts += 1
                        print(
                            f"[WARN] Frame timeout ({consecutive_timeouts}/{MAX_CONSECUTIVE_TIMEOUTS}) "
                            f"dari {cap.device_label}"
                        )
                        if consecutive_timeouts >= MAX_CONSECUTIVE_TIMEOUTS:
                            print(
                                "[ERROR] Terlalu banyak frame timeout berturut-turut; menghentikan loop."
                            )
                            break
                        if cap.backend_name != "sdk":
                            time.sleep(0.05)
                        if cv2.waitKey(1) & 0xFF == ord("q"):
                            break
                        continue
                    break
                consecutive_timeouts = 0
                frame_idx += 1
                frame_h, frame_w = frame.shape[:2]

                t_yolo0 = time.perf_counter()
                raw_boxes = detector.predict_boxes(
                    frame, conf=args.conf, iou=args.iou
                )
                # Filter deteksi hantu di luar sabuk fisik 190 mm (rel logam kiri/kanan)
                # secara post-inference tanpa memodifikasi piksel input YOLO.
                if x_guard is not None and coord_mapper.homography is not None:
                    in_belt_boxes = []
                    for box_item in raw_boxes:
                        bx1, by1, bx2, by2 = box_item[0]
                        try:
                            b_mm = coord_mapper.pixel_to_mm(
                                (bx1 + bx2) / 2.0, (by1 + by2) / 2.0
                            )
                        except ValueError:
                            b_mm = None
                        if b_mm is not None and (
                            b_mm[0] < x_guard.belt_x_min_mm
                            or b_mm[0] > x_guard.belt_x_max_mm
                        ):
                            continue
                        in_belt_boxes.append(box_item)
                    raw_boxes = in_belt_boxes
                raw_boxes = _reverify_cluttered_non_elco(
                    frame, raw_boxes, detector, conf=args.conf, iou=args.iou
                )
                raw_boxes = suppress_overlapping_boxes(raw_boxes, args.iou)
                yolo_ms = (time.perf_counter() - t_yolo0) * 1000.0
                if not cg_announced:
                    accel_mode = (
                        "CUDA Graph FP32 (pipelined)"
                        if detector.using_cuda_graph
                        else "Standard YOLO predict"
                    )
                    print(f"  Inference Mode: {accel_mode}")
                    cg_announced = True

                # ─── Clear stale FIFO picks on safety fault, homing, or R-neutral latch ───
                uart_blocking_reason: str | None = None
                if uart is not None and uart.is_connected:
                    _u_health = uart.diagnostic_health
                    _u_state = _u_health.get("firmware_state")
                    _u_bits = int(_u_health.get("status_bits") or 0)
                    if _u_health.get("fault"):
                        uart_blocking_reason = "fault"
                    elif _u_state == 5:
                        uart_blocking_reason = "firmware_fault"
                    elif _u_state == 4:
                        uart_blocking_reason = "estop"
                    elif _u_state == 1:
                        uart_blocking_reason = "homing"
                    elif _u_bits & (1 << 18):
                        uart_blocking_reason = "r_neutral_required"
                if uart_blocking_reason is not None and pending_picks:
                    _clear_pending_picks(uart_blocking_reason)

                # ─── Auto-HOME sekali bila --auto-home dan STM32 melaporkan UNHOMED ───
                if (
                    args.auto_home
                    and not auto_home_sent
                    and uart
                    and uart.is_connected
                    and uart.diagnostic_health.get("firmware_state") == 0
                ):
                    _clear_pending_picks("auto-home")
                    if uart.kirim_home():
                        auto_home_sent = True
                        print("[UART → STM32] Auto-HOME (0x04) dikirim ke STM32.")

                # ─── Collect all detections & evaluate ROIs BEFORE in-place annotation ───
                frame_detections = []
                for (x1, y1, x2, y2), cls_id, conf_val in raw_boxes:
                    cx_det = (x1 + x2) / 2.0
                    cy_det = (y1 + y2) / 2.0
                    try:
                        pos_mm = coord_mapper.pixel_to_mm(cx_det, cy_det)
                    except ValueError:
                        pos_mm = None

                    # Abaikan deteksi hantu yang pusatnya di luar sabuk konveyor fisik 190 mm (rel logam)
                    if (
                        pos_mm is not None
                        and x_guard is not None
                        and (
                            pos_mm[0] < x_guard.belt_x_min_mm
                            or pos_mm[0] > x_guard.belt_x_max_mm
                        )
                    ):
                        continue

                    cls_name = class_names.get(cls_id, str(cls_id))
                    roi, roi_origin = extract_padded_roi_with_origin(frame, (x1, y1, x2, y2))
                    nama_lower = cls_name.lower()
                    is_elco = ("benar" in nama_lower) or ("salah" in nama_lower)
                    diag = (
                        analisis_sudut_kontur(roi)
                        if is_elco and roi.size > 0 and roi.shape[0] >= 5 and roi.shape[1] >= 5
                        else None
                    )
                    (
                        sudut_act,
                        s_ref,
                        dev,
                        kor_servo,
                        arah,
                        st_qc,
                        aksi,
                        _uart_msg_legacy,
                    ) = evaluasi_qc_dan_servo(cls_id, cls_name, roi, analysis=diag)
                    diameter_mm = (
                        estimate_body_diameter_mm(diag, roi_origin, coord_mapper)
                        if is_elco and coord_mapper.homography is not None
                        else None
                    )

                    out_of_x = (
                        pos_mm is not None
                        and x_guard is not None
                        and not x_guard.evaluate(pos_mm[0]).allowed
                    )

                    frame_detections.append(
                        {
                            "bbox": (x1, y1, x2, y2),
                            "class_id": cls_id,
                            "class_name": cls_name,
                            "conf": conf_val,
                            "angle": sudut_act,
                            "correction": kor_servo,
                            "sudut_ref": s_ref,
                            "deviasi": dev,
                            "arah": arah,
                            "status_qc": st_qc,
                            "aksi": aksi,
                            "diameter_mm": diameter_mm,
                            "pos_mm": pos_mm,
                            "out_of_x": out_of_x,
                        }
                    )

                annotated_frame = frame
                for det in frame_detections:
                    gambar_anotasi(
                        annotated_frame,
                        det["bbox"],
                        det["class_name"],
                        det["conf"],
                        det["angle"],
                        det["deviasi"],
                        det["correction"],
                        det["status_qc"],
                        det["aksi"],
                        sudut_ref=det["sudut_ref"],
                        inplace=True,
                        pos_mm=det["pos_mm"],
                        out_of_x_bounds=det["out_of_x"],
                    )

                # ─── Update tracker (mendukung aliran kiri→kanan / kanan→kiri / atas→bawah / bawah→atas) ───
                triggered = tracker.update(frame_detections, frame_h, frame_w)

                now_t = time.perf_counter()
                fps = 1.0 / (now_t - prev_loop_t + 1e-9)
                prev_loop_t = now_t
                fps_history.append(fps)
                avg_fps = sum(fps_history) / len(fps_history)

                for obj in triggered:
                    cx, cy = obj["centroid"]
                    try:
                        x_mm, y_mm = coord_mapper.pixel_to_mm(cx, cy)
                    except ValueError as exc:
                        print(
                            f"[WARN] Track #{obj['track_id']} dilewati, pemetaan gagal: {exc}"
                        )
                        continue

                    wire_id = obj["track_id"] % 65536
                    final_cls = int(obj["class_id"])
                    angle_deg = float(obj["angle"]) if obj["angle"] is not None else 0.0
                    corr_cw_deg = (
                        float(obj.get("correction", 0.0)) if final_cls == 2 else 0.0
                    )
                    wire_corr_deg = _normalize_wire_corr_deg(corr_cw_deg)
                    diam_mm = obj.get("diameter_mm")
                    if (
                        not args.enable_size_buckets
                        or coord_mapper.homography is None
                        or final_cls == 0
                    ):
                        size_bucket = SIZE_BUCKET_DEFAULT
                    else:
                        size_bucket = classify_diameter_bucket(
                            diam_mm,
                            small_max_mm=args.size_small_max_mm,
                            medium_max_mm=args.size_medium_max_mm,
                        )
                    event_base = {
                        "frame_idx": frame_idx,
                        "track_id": obj["track_id"],
                        "wire_obj_id": wire_id,
                        "yolo_class_id": obj.get("yolo_class_id", final_cls),
                        "final_class_id": final_cls,
                        "class_name": obj.get("class_name", ""),
                        "conf": round(float(obj.get("conf", 0.0)), 4),
                        "px_x": round(float(cx), 2),
                        "px_y": round(float(cy), 2),
                        "x_grid_mm": round(float(x_mm), 3),
                        "x_machine_mm": round(float(x_mm + x_offset_mm), 3),
                        "y_mm": round(float(y_mm), 3),
                        "diameter_mm": (
                            round(float(diam_mm), 2) if diam_mm is not None else ""
                        ),
                        "size_bucket": SIZE_BUCKET_NAMES.get(size_bucket, str(size_bucket)),
                        "angle_raw_deg": (
                            round(float(obj["angle_raw"]), 2)
                            if obj.get("angle_raw") is not None
                            else ""
                        ),
                        "angle_smoothed_deg": round(angle_deg, 2),
                        "angle_samples": int(obj.get("angle_samples", 0)),
                        "sudut_ref_deg": round(float(obj.get("sudut_ref", 0.0)), 2),
                        "deviasi_deg": round(float(obj.get("deviasi", 0.0)), 2),
                        "correction_cw_deg": round(corr_cw_deg, 2),
                        "wire_corr_deg": round(wire_corr_deg, 2),
                        "status_qc": obj.get("status_qc", ""),
                        "fps_avg": round(avg_fps, 2),
                        "yolo_ms": round(yolo_ms, 2),
                        "homography_active": coord_mapper.homography is not None,
                    }

                    if session_logger is not None:
                        session_logger.counts["triggered_total"] += 1

                    # Elco Benar (class 1): default dibiarkan lewat tanpa di-pick
                    if final_cls == 1 and not args.pick_pass:
                        counts_ui["pass"] += 1
                        if session_logger is not None:
                            session_logger.counts["pass_skipped"] += 1
                            session_logger.log_event(
                                {
                                    **event_base,
                                    "action": "PASS_SKIP_PICK",
                                    "uart_sent": False,
                                }
                            )
                        print(
                            f"[PASS → LEWAT] Track #{obj['track_id']} | "
                            f"X:{x_mm:.1f} Y:{y_mm:.1f} ANG:{angle_deg:.1f}° (dibiarkan lewat)"
                        )
                        continue

                    # Pengaman batas X sisi host: tolak target PICK di luar sabuk 190 mm / batas X mesin
                    x_send_mm = x_mm + x_offset_mm
                    if x_guard is not None:
                        x_dec = x_guard.evaluate(x_mm)
                        if not x_dec.allowed:
                            counts_ui["blocked"] += 1
                            print(
                                f"[SAFETY BLOCK X] Track #{obj['track_id']} | "
                                f"X_grid={x_mm:.1f} mm, X_machine={x_dec.x_machine_mm:.1f} mm "
                                f"({x_dec.reason}) — TIDAK dikirim ke STM32"
                            )
                            if session_logger is not None:
                                session_logger.counts["x_blocked"] += 1
                                session_logger.log_event(
                                    {
                                        **event_base,
                                        "action": "BLOCKED_X_LIMIT",
                                        "uart_sent": False,
                                    }
                                )
                            continue
                        x_send_mm = x_dec.x_machine_mm
                        event_base["x_machine_mm"] = round(float(x_send_mm), 3)

                    if final_cls == 1:
                        action = "PICK_PASS"
                        counts_ui["pass"] += 1
                        if session_logger is not None:
                            session_logger.counts["pick_pass"] += 1
                    elif final_cls == 2:
                        action = "PICK_REORIENT"
                        counts_ui["reorient"] += 1
                        if session_logger is not None:
                            session_logger.counts["pick_reorient"] += 1
                    else:
                        action = "PICK_REJECT"
                        counts_ui["reject"] += 1
                        if session_logger is not None:
                            session_logger.counts["pick_reject"] += 1

                    if uart is None:
                        debug_str = format_ascii_debug(
                            wire_id, final_cls, x_send_mm, y_mm, angle_deg, wire_corr_deg
                        )
                        print(f"[SIM {action}] Track #{obj['track_id']}: {debug_str.strip()}")
                        if session_logger is not None:
                            session_logger.log_event(
                                {**event_base, "action": action, "uart_sent": False}
                            )
                        continue

                    # Jangan masukkan deteksi baru ke FIFO saat STM32 fault / homing / R-neutral
                    if uart_blocking_reason is not None:
                        print(
                            f"[UART BLOCKED:{uart_blocking_reason}] Track #{obj['track_id']} "
                            "tidak dimasukkan ke antrean FIFO."
                        )
                        if session_logger is not None:
                            session_logger.counts["uart_dropped"] += 1
                            session_logger.log_event(
                                {**event_base, "action": action, "uart_sent": False}
                            )
                        continue

                    # Masukkan ke antrean FIFO host agar tidak ditolak saat STM32 sedang sibuk
                    if len(pending_picks) == PENDING_PICK_MAXLEN:
                        dropped = pending_picks.popleft()
                        print(
                            f"[WARN] Antrean PICK host penuh ({PENDING_PICK_MAXLEN}); "
                            f"Track #{dropped['track_id']} dibuang."
                        )
                        if session_logger is not None:
                            session_logger.counts["uart_dropped"] += 1
                            session_logger.log_event(
                                {
                                    **dropped["event_base"],
                                    "action": dropped["action"],
                                    "uart_sent": False,
                                }
                            )
                    pending_picks.append(
                        {
                            "track_id": obj["track_id"],
                            "wire_id": wire_id,
                            "class_id": final_cls,
                            "size_bucket": size_bucket,
                            "x_mm": x_send_mm,
                            "y_mm": y_mm,
                            "angle_deg": angle_deg,
                            "corr_cw_deg": corr_cw_deg,
                            "wire_corr_deg": wire_corr_deg,
                            "action": action,
                            "event_base": event_base,
                            "retries": 0,
                        }
                    )

                # Anchor 1.05 s HE2 cooldown to firmware completion (not queue admission)
                if non_elco_inflight and uart is not None and not uart.has_inflight_pick:
                    non_elco_inflight = False
                    non_elco_cooldown_until = time.monotonic() + 1.05

                # ─── Kirim 1 PICK dari FIFO hanya saat STM32 READY, tidak in-flight, & HE2 selesai ───
                if (
                    uart is not None
                    and pending_picks
                    and uart.is_ready
                    and not uart.has_inflight_pick
                    and not non_elco_inflight
                    and time.monotonic() >= non_elco_cooldown_until
                ):
                    item = pending_picks.popleft()
                    berhasil = uart.kirim_deteksi(
                        obj_id=item["wire_id"],
                        class_id=item["class_id"],
                        x_mm=item["x_mm"],
                        y_mm=item["y_mm"],
                        angle_deg=item["angle_deg"],
                        servo_correction_deg=item["corr_cw_deg"],
                        size_bucket=item["size_bucket"],
                        force=True,
                    )
                    if berhasil:
                        if item["class_id"] == 0:
                            # Wait for firmware COMMAND_RESULT, then hold 1.05 s for HE2 pulse
                            non_elco_inflight = True
                        debug_str = format_ascii_debug(
                            item["wire_id"],
                            item["class_id"],
                            item["x_mm"],
                            item["y_mm"],
                            item["angle_deg"],
                            item["wire_corr_deg"],
                        )
                        print(
                            f"[UART → STM32 {item['action']}] Track #{item['track_id']}: {debug_str.strip()}"
                        )
                        if session_logger is not None:
                            session_logger.counts["uart_sent"] += 1
                            session_logger.log_event(
                                {
                                    **item["event_base"],
                                    "action": item["action"],
                                    "uart_sent": True,
                                }
                            )
                    else:
                        item["retries"] += 1
                        health = uart.diagnostic_health
                        if health.get("fault") or item["retries"] >= 20:
                            print(
                                f"[UART] Track #{item['track_id']} gagal dikirim (dropped): {health}"
                            )
                            if session_logger is not None:
                                session_logger.counts["uart_dropped"] += 1
                                session_logger.log_event(
                                    {
                                        **item["event_base"],
                                        "action": item["action"],
                                        "uart_sent": False,
                                    }
                                )
                        else:
                            pending_picks.appendleft(item)

                # ─── Draw inspection line on frame (vertikal utk kiri↔kanan, horizontal utk atas↔bawah) ───
                if tracker.is_horizontal:
                    insp_x = int(args.inspection_line * frame_w)
                    cv2.line(
                        annotated_frame,
                        (insp_x, 0),
                        (insp_x, frame_h),
                        (0, 255, 255),
                        2,
                        cv2.LINE_AA,
                    )
                    arrow_lbl = "-->" if args.flow_dir == "right" else "<--"
                    cv2.putText(
                        annotated_frame,
                        f"INSPECTION LINE ({arrow_lbl})",
                        (min(insp_x + 8, max(10, frame_w - 220)), int(60 * max(1.0, frame_w / 1000.0))),
                        cv2.FONT_HERSHEY_SIMPLEX,
                        0.5,
                        (0, 255, 255),
                        1,
                        cv2.LINE_AA,
                    )
                else:
                    insp_y = int(args.inspection_line * frame_h)
                    cv2.line(
                        annotated_frame,
                        (0, insp_y),
                        (frame_w, insp_y),
                        (0, 255, 255),
                        2,
                        cv2.LINE_AA,
                    )
                    arrow_lbl = "v" if args.flow_dir == "down" else "^"
                    cv2.putText(
                        annotated_frame,
                        f"INSPECTION LINE ({arrow_lbl})",
                        (10, max(20, insp_y - 8)),
                        cv2.FONT_HERSHEY_SIMPLEX,
                        0.5,
                        (0, 255, 255),
                        1,
                        cv2.LINE_AA,
                    )

                # Garis batas pengaman sumbu X (zona aman sabuk 190 mm & soft-limit manipulator)
                for lbl, p0, p1 in x_guard_lines:
                    cv2.line(annotated_frame, p0, p1, (0, 100, 255), 1, cv2.LINE_AA)
                    lbl_x = max(4, min(frame_w - 110, p1[0] + 4))
                    cv2.putText(
                        annotated_frame,
                        lbl,
                        (lbl_x, int(68 * max(1.0, frame_w / 1000.0))),
                        cv2.FONT_HERSHEY_SIMPLEX,
                        0.42,
                        (0, 140, 255),
                        1,
                        cv2.LINE_AA,
                    )

                # Skala penggaris sumbu X (mm) di bagian bawah frame saat homography aktif
                for x_tick, ux_i in x_ruler_ticks:
                    if 0 <= ux_i < frame_w:
                        is_major = x_tick in (0, 100, 190, 200)
                        tick_col = (0, 255, 255) if is_major else (160, 160, 160)
                        tick_h = 16 if is_major else 9
                        cv2.line(
                            annotated_frame,
                            (ux_i, frame_h - tick_h),
                            (ux_i, frame_h - 1),
                            tick_col,
                            2 if is_major else 1,
                            cv2.LINE_AA,
                        )
                        if x_tick in (0, 20, 40, 60, 80, 100, 120, 140, 160, 180, 200):
                            cv2.putText(
                                annotated_frame,
                                f"{x_tick}",
                                (max(2, min(frame_w - 30, ux_i - 10)), frame_h - tick_h - 5),
                                cv2.FONT_HERSHEY_SIMPLEX,
                                0.42,
                                tick_col,
                                1,
                                cv2.LINE_AA,
                            )

                # Status Header Bar (skala adaptif agar tetap terbaca pada sensor resolusi tinggi)
                ui_scale = max(1.0, frame_w / 1000.0)
                bar_h = int(38 * ui_scale)
                cv2.rectangle(
                    annotated_frame, (0, 0), (frame_w, bar_h), (15, 15, 15), -1
                )

                uart_status = "UART: OFF"
                c_uart = (150, 150, 150)
                if uart:
                    health = uart.diagnostic_health
                    fw_state = health.get("firmware_state")
                    fw_name = FIRMWARE_STATE_NAMES.get(fw_state, "WAIT")
                    status_bits = int(health.get("status_bits") or 0)
                    r_neutral_req = bool(status_bits & (1 << 18))
                    if health.get("fault"):
                        uart_status = f"STM32: ERR ({uart.port})"
                        c_uart = (38, 38, 239)
                    elif r_neutral_req:
                        uart_status = f"STM32: R_NEUTRAL! [N] ({uart.port})"
                        c_uart = (0, 140, 255)
                    elif uart.is_ready and uart.has_inflight_pick:
                        uart_status = f"STM32: BUSY ({uart.port})"
                        c_uart = (0, 215, 255)
                    elif uart.is_ready:
                        uart_status = f"STM32: READY ({uart.port})"
                        c_uart = (34, 197, 94)
                    elif uart.is_connected:
                        uart_status = f"STM32: {fw_name} ({uart.port})"
                        c_uart = (0, 165, 255)
                    else:
                        uart_status = "STM32: OFF"
                        c_uart = (120, 120, 120)

                header_text = (
                    f"{cap.backend_name.upper()} | FPS:{avg_fps:.1f} | {uart_status} | "
                    f"Q:{len(pending_picks)} | P:{counts_ui['pass']} R:{counts_ui['reorient']} "
                    f"X:{counts_ui['reject']} B:{counts_ui['blocked']} | "
                    "[H]Home [N]R-Ack [A]Abort [S]SS [Q]Quit"
                )
                cv2.putText(
                    annotated_frame,
                    header_text,
                    (int(10 * ui_scale), int(25 * ui_scale)),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.44 * ui_scale,
                    c_uart,
                    max(1, round(ui_scale)),
                    cv2.LINE_AA,
                )

                if args.record_video and session_dir is not None:
                    if video_writer is None:
                        rec_fps = min(max(cap.get_fps() or 25.0, 10.0), 60.0)
                        rec_path = session_dir / "recording.mp4"
                        video_writer = cv2.VideoWriter(
                            str(rec_path),
                            cv2.VideoWriter.fourcc(*"mp4v"),
                            rec_fps,
                            (frame_w, frame_h),
                        )
                        print(f"[✓] Merekam video ke: {rec_path} ({rec_fps:.1f} FPS)")
                    video_writer.write(annotated_frame)

                if frame_w > PREVIEW_MAX_W or frame_h > PREVIEW_MAX_H:
                    fit_scale = min(
                        PREVIEW_MAX_W / max(frame_w, 1),
                        PREVIEW_MAX_H / max(frame_h, 1),
                    )
                    disp_w = max(320, int(frame_w * fit_scale))
                    disp_h = max(240, int(frame_h * fit_scale))
                    display_frame = cv2.resize(
                        annotated_frame,
                        (disp_w, disp_h),
                        interpolation=cv2.INTER_NEAREST,
                    )
                else:
                    disp_w, disp_h = frame_w, frame_h
                    display_frame = annotated_frame

                if not window_initialized:
                    cv2.namedWindow(window_name, cv2.WINDOW_NORMAL)
                    target_w, target_h = window_size if window_size is not None else (disp_w, disp_h)
                    cv2.resizeWindow(window_name, target_w, target_h)
                    if window_pos is not None:
                        cv2.moveWindow(window_name, window_pos[0], window_pos[1])
                    window_initialized = True

                cv2.imshow(window_name, display_frame)
                key = cv2.waitKey(1) & 0xFF
                if key == ord("q"):
                    break
                elif key == ord("h"):
                    _clear_pending_picks("manual-home")
                    if uart and uart.is_connected:
                        if uart.kirim_home():
                            print("[UART → STM32] Perintah HOME (0x04) dikirim; antrean host dikosongkan.")
                        else:
                            print(f"[UART] Gagal kirim HOME (0x04): {uart.diagnostic_health}")
                    else:
                        print("[INFO] UART tidak aktif — perintah HOME diabaikan.")
                elif key == ord("n"):
                    _clear_pending_picks("r-neutral-home")
                    if uart and uart.is_connected:
                        if uart.kirim_home_ack_r_neutral():
                            print(
                                "[UART → STM32] Perintah HOME+ACK R-NEUTRAL (0x04 'RN'/'OK') dikirim "
                                "(pastikan nozzle R sudah diputar manual ke netral); antrean host dikosongkan."
                            )
                        else:
                            print(
                                f"[UART] Gagal kirim HOME+ACK R-NEUTRAL: {uart.diagnostic_health}"
                            )
                    else:
                        print("[INFO] UART tidak aktif — perintah HOME+ACK R-NEUTRAL diabaikan.")
                elif key == ord("a"):
                    _clear_pending_picks("abort")
                    if uart and uart.is_connected:
                        if uart.kirim_abort():
                            print("[UART → STM32] Perintah ABORT (0x03) dikirim; antrean host dikosongkan.")
                        else:
                            print(f"[UART] Gagal kirim ABORT (0x03): {uart.diagnostic_health}")
                    else:
                        print("[INFO] Antrean host dikosongkan (UART tidak aktif).")
                elif key == ord("s"):
                    ss_dir = (
                        session_dir
                        if session_dir is not None
                        else ROOT_DIR / "05_Hasil_Pengujian"
                    )
                    ss_dir.mkdir(parents=True, exist_ok=True)
                    ss_path = ss_dir / f"screenshot_{int(time.time())}.jpg"
                    if cv2.imwrite(str(ss_path), annotated_frame):
                        print(f"[✓] Screenshot tersimpan: {ss_path}")
                    else:
                        print(f"[ERROR] Gagal menyimpan screenshot: {ss_path}")
        finally:
            if grabber is not None:
                grabber.stop()

    finally:
        cap.release()
        if video_writer is not None:
            video_writer.release()
        cv2.destroyAllWindows()
        final_uart_health = uart.diagnostic_health if uart else None
        if uart:
            uart.tutup()
        if session_logger is not None:
            session_logger.close(
                extra_summary={
                    "frames_processed": frame_idx if "frame_idx" in locals() else 0,
                    "pending_remaining": len(pending_picks)
                    if "pending_picks" in locals()
                    else 0,
                    "uart_health": final_uart_health,
                }
            )
            print(f"[✓] Log sesi tersimpan di: {session_logger.session_dir}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Deteksi Real-Time QC Kapasitor + UART STM32 v2.0"
    )
    parser.add_argument(
        "--camera-backend",
        type=str,
        default="auto",
        choices=["auto", "opencv", "sdk"],
        help="Backend kamera: auto (SDK jika terdeteksi, fallback OpenCV), opencv, atau sdk (Hikrobot MVS)",
    )
    parser.add_argument(
        "--source",
        type=str,
        default="0",
        help="Index kamera (0/1/2) atau RTSP/Video path",
    )
    parser.add_argument(
        "--camera-serial",
        type=str,
        default=None,
        help="Serial number kamera Hikrobot SDK (opsional)",
    )
    parser.add_argument(
        "--sdk-path",
        type=str,
        default=None,
        help="Path instalasi Hikrobot MVS SDK / MvImport (opsional)",
    )
    parser.add_argument(
        "--width", type=int, default=None, help="Lebar resolusi kamera (opsional)"
    )
    parser.add_argument(
        "--height", type=int, default=None, help="Tinggi resolusi kamera (opsional)"
    )
    parser.add_argument(
        "--offset-x",
        type=int,
        default=None,
        help="OffsetX ROI hardware kamera SDK dalam piksel (opsional)",
    )
    parser.add_argument(
        "--offset-y",
        type=int,
        default=None,
        help="OffsetY ROI hardware kamera SDK dalam piksel (opsional)",
    )
    parser.add_argument(
        "--binning-x",
        type=int,
        default=None,
        help="Faktor hardware BinningHorizontal kamera SDK, mis. 1/2/4 (opsional)",
    )
    parser.add_argument(
        "--binning-y",
        type=int,
        default=None,
        help="Faktor hardware BinningVertical kamera SDK, mis. 1/2/4 (opsional)",
    )
    parser.add_argument(
        "--camera-config",
        type=str,
        default=None,
        help="Path file preset JSON kamera SDK (otomatis memuat camera_config.json jika ada; isi 'none' untuk menonaktifkan)",
    )
    parser.add_argument(
        "--fps", type=float, default=None, help="Target FPS kamera (opsional)"
    )
    parser.add_argument(
        "--exposure",
        type=float,
        default=None,
        help="ExposureTime manual dalam us untuk kamera SDK (opsional)",
    )
    parser.add_argument(
        "--gain",
        type=float,
        default=None,
        help="Gain manual dalam dB untuk kamera SDK (opsional)",
    )
    parser.add_argument(
        "--pixel-format",
        type=str,
        default=None,
        help="PixelFormat SDK, mis. BGR8Packed / BayerGR8 (opsional)",
    )
    parser.add_argument(
        "--grab-strategy",
        type=str,
        default="latest",
        choices=["latest", "one_by_one", "latest_images", "upcoming"],
        help="Strategi antrian buffer MVS SDK (default: latest untuk lag minimum)",
    )
    parser.add_argument(
        "--wb-auto",
        type=str,
        default=None,
        choices=["Off", "Once", "Continuous"],
        help="Mode BalanceWhiteAuto kamera SDK: Off / Once / Continuous (opsional)",
    )
    parser.add_argument(
        "--user-set",
        type=str,
        default=None,
        help="Muat profil UserSet tersimpan di flash kamera SDK, mis. UserSet1 (opsional)",
    )
    parser.add_argument(
        "--list-cameras",
        action="store_true",
        help="Tampilkan daftar kamera Hikrobot MVS yang terdeteksi lalu keluar",
    )
    parser.add_argument(
        "--size-small-max-mm",
        type=float,
        default=DEFAULT_SIZE_SMALL_MAX_MM,
        help=f"Batas atas diameter bucket SMALL dalam mm (default: {DEFAULT_SIZE_SMALL_MAX_MM})",
    )
    parser.add_argument(
        "--size-medium-max-mm",
        type=float,
        default=DEFAULT_SIZE_MEDIUM_MAX_MM,
        help=f"Batas atas diameter bucket MEDIUM dalam mm (default: {DEFAULT_SIZE_MEDIUM_MAX_MM})",
    )
    parser.add_argument(
        "--enable-size-buckets",
        action="store_true",
        help="Aktifkan pengiriman bucket ukuran (bits 4..5 class_id) ke xz_firmware (memerlukan firmware terbaru & pick_depth_by_size terkalibrasi)",
    )
    parser.add_argument(
        "--weights", type=str, default=str(DEFAULT_MODEL), help="Path model .pt"
    )
    parser.add_argument(
        "--imgsz",
        type=int,
        default=640,
        help="Ukuran input inferensi YOLO (default: 640, sesuai training)",
    )
    parser.add_argument(
        "--conf",
        type=float,
        default=0.55,
        help="Confidence threshold (default: 0.55 hasil kualifikasi 2026-12-19)",
    )
    parser.add_argument("--iou", type=float, default=0.45, help="NMS IoU threshold")
    parser.add_argument(
        "--no-uart", action="store_true", help="Nonaktifkan komunikasi UART ke STM32"
    )
    parser.add_argument(
        "--uart-port",
        type=str,
        default="AUTO",
        help="Port UART serial (misal AUTO, COM3, COM11)",
    )
    parser.add_argument(
        "--baudrate", type=int, default=115200, help="Baudrate UART (default: 115200)"
    )
    parser.add_argument(
        "--auto-home",
        action="store_true",
        help="Kirim perintah HOME (0x04) otomatis saat STM32 terdeteksi UNHOMED",
    )
    parser.add_argument(
        "--pick-pass",
        action="store_true",
        help="Ikut kirim PICK untuk Elco Benar (class 1); default dibiarkan lewat tanpa di-pick",
    )
    parser.add_argument(
        "--steps-per-rev",
        type=int,
        default=25600,
        help="Microsteps per putaran motor STM32 untuk metrik CSV (25600=xz_firmware 128 ustep; 3200=16 ustep)",
    )
    parser.add_argument(
        "--corr-timeout",
        type=float,
        default=45.0,
        help="Timeout korelasi balasan STM32 dalam detik (default: 45.0 s untuk HOME penuh + standby + WAIT_PLC + pick)",
    )
    # Conveyor tracker parameters
    parser.add_argument(
        "--flow-dir",
        type=str,
        default="down",
        choices=list(VALID_FLOW_DIRS),
        help="Arah gerak sabuk konveyor pada layar (default: down = atas ke bawah sesuai arah konveyor)",
    )
    parser.add_argument(
        "--inspection-line",
        type=float,
        default=0.5,
        help="Posisi garis inspeksi sepanjang arah aliran (0.0..1.0; X untuk right/left, Y untuk down/up)",
    )
    parser.add_argument(
        "--max-disappeared",
        type=int,
        default=15,
        help="Max frames before dropping track",
    )
    parser.add_argument(
        "--max-distance",
        type=float,
        default=80.0,
        help="Max centroid matching distance (pixels)",
    )
    parser.add_argument(
        "--angle-window",
        type=int,
        default=5,
        help="Jumlah frame untuk circular-median smoothing sudut sebelum trigger (default: 5)",
    )
    # Coordinate mapping parameters
    parser.add_argument(
        "--px-per-mm-x", type=float, default=5.0, help="Pixels per mm on X axis"
    )
    parser.add_argument(
        "--px-per-mm-y", type=float, default=5.0, help="Pixels per mm on Y axis"
    )
    parser.add_argument(
        "--homography",
        type=str,
        default=None,
        help="Path file kalibrasi homography 3x3 (.json/.npy; otomatis memuat VisionSystem/homography.json bila ada, isi 'none' untuk menonaktifkan)",
    )
    # X-axis safety guard parameters (190 mm belt + XZ manipulator soft limits)
    parser.add_argument(
        "--x-offset-mm",
        type=float,
        default=None,
        help="Offset asal mesin X0 (mm) pada P1 sehingga X_machine = X0 + X_grid (default: dari homography.json atau 0.0)",
    )
    parser.add_argument(
        "--belt-x-min-mm",
        type=float,
        default=None,
        help="Tepi kiri sabuk konveyor dalam koordinat grid X (mm; default: dari homography.json atau 2.4)",
    )
    parser.add_argument(
        "--belt-x-max-mm",
        type=float,
        default=None,
        help="Tepi kanan sabuk konveyor dalam koordinat grid X (mm; default: dari homography.json atau 191.9)",
    )
    parser.add_argument(
        "--belt-margin-mm",
        type=float,
        default=None,
        help="Margin aman dari tepi kiri/kanan sabuk dalam mm (default: dari homography.json atau 5.0)",
    )
    parser.add_argument(
        "--x-machine-min-mm",
        type=float,
        default=DEFAULT_MACHINE_X_MIN_MM,
        help=f"Soft-limit minimum sumbu X manipulator dalam mm (default: {DEFAULT_MACHINE_X_MIN_MM}, selaras xz_config.h)",
    )
    parser.add_argument(
        "--x-machine-max-mm",
        type=float,
        default=DEFAULT_MACHINE_X_MAX_MM,
        help=f"Soft-limit maksimum sumbu X manipulator dalam mm (default: {DEFAULT_MACHINE_X_MAX_MM}, hard span 223.5 mm, selaras xz_config.h)",
    )
    parser.add_argument(
        "--no-x-guard",
        action="store_true",
        help="Nonaktifkan pengaman batas X sisi host (tidak disarankan untuk operasi dengan STM32)",
    )
    # Session logging / thesis data capture
    parser.add_argument(
        "--session-dir",
        type=str,
        default=None,
        help="Direktori output sesi pengujian (vision_events.csv, stm32_diag.csv, session_meta.json)",
    )
    parser.add_argument(
        "--no-log",
        action="store_true",
        help="Nonaktifkan penyimpanan otomatis vision_events.csv & session_meta.json",
    )
    parser.add_argument(
        "--record-video",
        action="store_true",
        help="Rekam video ber-anotasi (recording.mp4) ke direktori sesi",
    )
    parser.add_argument(
        "--window-pos",
        type=str,
        default=None,
        help="Posisi jendela preview 'X,Y' piksel (mis. '2200,10' untuk layar extend)",
    )
    parser.add_argument(
        "--window-size",
        type=str,
        default=None,
        help="Ukuran jendela preview 'W,H' piksel (mis. '1360,1020' rasio 4:3)",
    )
    args = parser.parse_args()
    detect_realtime(args)
