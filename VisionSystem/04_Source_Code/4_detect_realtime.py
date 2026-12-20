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
import io
import sys
import threading
import time
from collections import deque
from pathlib import Path

if sys.stdout.encoding != "utf-8":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

import cv2
import torch
from ultralytics import YOLO

ROOT_DIR = Path(__file__).parent.parent.resolve()

from utils.angle_calculator import (
    evaluasi_qc_dan_servo,
    extract_padded_roi,
    gambar_anotasi,
)
from utils.camera_source import (
    create_camera_from_args,
    list_hikrobot_devices,
)
from utils.conveyor_tracker import ConveyorTracker
from utils.uart_handler import KoneksiUART
from utils.uart_protocol import (
    PixelToConveyorMapper,
    format_ascii_debug,
)

DEFAULT_MODEL = ROOT_DIR / "03_Models" / "best.pt"
DEFAULT_CAMERA_CONFIG = ROOT_DIR / "camera_config.json"
MAX_CONSECUTIVE_TIMEOUTS = 10
PREVIEW_MAX_W = 960
PREVIEW_MAX_H = 720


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
                    return detections
                except (RuntimeError, AttributeError, ValueError, TypeError) as exc:
                    print(f"[WARN] Replay CUDA Graph gagal ({exc}); fallback model.predict().")
                    self._disabled = True
                    self._graph = None
                    self.using_cuda_graph = False

        results = self.model.predict(
            frame, imgsz=self.imgsz, conf=conf, iou=iou, verbose=False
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
        return detections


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

    print("=" * 70)
    print("  DETEKSI REAL-TIME QC KAPASITOR v2.0 — HUSEIN ALHAMID")
    print("=" * 70)
    print(f"  Model Weights : {model_path.name}")
    print(f"  Camera Backend: {args.camera_backend.upper()}")
    print(f"  Camera Source : {args.camera_serial or args.source}")
    print(
        f"  Camera Config : {args.camera_config if (args.camera_config and args.camera_config.lower() != 'none') else 'Default (tanpa preset)'}"
    )
    print(f"  UART Port     : {args.uart_port if not args.no_uart else 'DISABLED'}")
    print("  Protocol      : Binary Framed (CRC16); debug display is local only")
    print(
        f"  Tracking      : Enabled (debounce, inspection line @ {args.inspection_line:.0%})"
    )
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

        # Inisialisasi UART ke STM32
        if not args.no_uart:
            uart = KoneksiUART(port=args.uart_port, baudrate=args.baudrate)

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

        # Inisialisasi Conveyor Tracker dengan circular-median angle smoothing
        tracker = ConveyorTracker(
            max_disappeared=args.max_disappeared,
            max_distance=args.max_distance,
            inspection_line_y=args.inspection_line,
            angle_window=args.angle_window,
        )

        print("\n[✓] Kamera aktif! Tekan 'Q' untuk keluar, 'S' untuk screenshot.")
        window_name = "QC Kapasitor Real-Time v2.0 (Husein TA)"
        window_initialized = False
        fps_history = deque(maxlen=30)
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
                frame_h, frame_w = frame.shape[:2]
                raw_boxes = detector.predict_boxes(frame, conf=args.conf, iou=args.iou)
                if not cg_announced:
                    accel_mode = (
                        "CUDA Graph FP32 (pipelined)"
                        if detector.using_cuda_graph
                        else "Standard YOLO predict"
                    )
                    print(f"  Inference Mode: {accel_mode}")
                    cg_announced = True

                # ─── Collect all detections & evaluate ROIs BEFORE in-place annotation ───
                frame_detections = []
                for (x1, y1, x2, y2), cls_id, conf_val in raw_boxes:
                    cls_name = class_names.get(cls_id, str(cls_id))
                    roi = extract_padded_roi(frame, (x1, y1, x2, y2))
                    (
                        sudut_act,
                        s_ref,
                        dev,
                        kor_servo,
                        arah,
                        st_qc,
                        aksi,
                        _uart_msg_legacy,
                    ) = evaluasi_qc_dan_servo(cls_id, cls_name, roi)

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
                    )

                # ─── Update tracker and send UART only for newly triggered objects ───
                triggered = tracker.update(frame_detections, frame_h)

                for obj in triggered:
                    # Convert pixel centroid to conveyor mm coordinates
                    cx, cy = obj["centroid"]
                    try:
                        x_mm, y_mm = coord_mapper.pixel_to_mm(cx, cy)
                    except ValueError as exc:
                        print(
                            f"[WARN] Track #{obj['track_id']} dilewati, pemetaan gagal: {exc}"
                        )
                        continue

                    if uart:
                        # Send binary framed packet with CRC16
                        wire_id = obj["track_id"] % 65536
                        berhasil = uart.kirim_deteksi(
                            obj_id=wire_id,
                            class_id=obj["class_id"],
                            x_mm=x_mm,
                            y_mm=y_mm,
                            angle_deg=obj["angle"],
                            servo_correction_deg=obj["correction"],
                            force=True,
                        )
                        if berhasil:
                            debug_str = format_ascii_debug(
                                wire_id,
                                obj["class_id"],
                                x_mm,
                                y_mm,
                                obj["angle"],
                                obj["correction"],
                            )
                            print(
                                f"[UART → STM32] Track #{obj['track_id']}: {debug_str.strip()}"
                            )

                        else:
                            if tracker.untrigger(obj["track_id"]):
                                print(
                                    f"[UART] Track #{obj['track_id']} NOT queued (re-armed): {uart.diagnostic_health}"
                                )
                            else:
                                print(
                                    f"[UART] Track #{obj['track_id']} dropped after max retries: {uart.diagnostic_health}"
                                )

                # ─── Draw inspection line on frame ───
                insp_y = int(args.inspection_line * frame_h)
                cv2.line(
                    annotated_frame,
                    (0, insp_y),
                    (frame_w, insp_y),
                    (0, 255, 255),
                    1,
                    cv2.LINE_AA,
                )
                cv2.putText(
                    annotated_frame,
                    "INSPECTION LINE",
                    (10, insp_y - 8),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.4,
                    (0, 255, 255),
                    1,
                    cv2.LINE_AA,
                )

                now_t = time.perf_counter()
                fps = 1.0 / (now_t - prev_loop_t + 1e-9)
                prev_loop_t = now_t
                fps_history.append(fps)
                avg_fps = sum(fps_history) / len(fps_history)

                # Status Header Bar (skala adaptif agar tetap terbaca pada sensor resolusi tinggi)
                ui_scale = max(1.0, frame_w / 1000.0)
                bar_h = int(35 * ui_scale)
                cv2.rectangle(
                    annotated_frame, (0, 0), (frame_w, bar_h), (15, 15, 15), -1
                )

                uart_status = "UART: OFF"
                c_uart = (120, 120, 120)
                if uart:
                    if uart.is_ready:
                        uart_status = f"STM32: READY ({uart.port})"
                        c_uart = (34, 197, 94)  # Hijau
                    elif uart.is_connected:
                        uart_status = f"STM32: WAIT ({uart.port})"
                        c_uart = (0, 165, 255)  # Oranye
                    else:
                        uart_status = "STM32: OFF"
                        c_uart = (120, 120, 120)

                track_count = len(tracker.tracks)
                header_text = f"QC Kapasitor v2.0 | {cap.backend_name.upper()} | FPS: {avg_fps:.1f} | {uart_status} | Tracks: {track_count} | [Q] Quit [S] SS"
                cv2.putText(
                    annotated_frame,
                    header_text,
                    (int(10 * ui_scale), int(24 * ui_scale)),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.48 * ui_scale,
                    c_uart,
                    max(1, round(ui_scale)),
                    cv2.LINE_AA,
                )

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
                    cv2.resizeWindow(window_name, disp_w, disp_h)
                    window_initialized = True

                cv2.imshow(window_name, display_frame)
                key = cv2.waitKey(1) & 0xFF
                if key == ord("q"):
                    break
                elif key == ord("s"):
                    ss_dir = ROOT_DIR / "05_Hasil_Pengujian"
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
        cv2.destroyAllWindows()
        if uart:
            uart.tutup()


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
        "--weights", type=str, default=str(DEFAULT_MODEL), help="Path model .pt"
    )
    parser.add_argument(
        "--imgsz",
        type=int,
        default=640,
        help="Ukuran input inferensi YOLO (default: 640, sesuai training)",
    )
    parser.add_argument("--conf", type=float, default=0.40, help="Confidence threshold")
    parser.add_argument("--iou", type=float, default=0.45, help="NMS IoU threshold")
    parser.add_argument(
        "--no-uart", action="store_true", help="Nonaktifkan komunikasi UART ke STM32"
    )
    parser.add_argument(
        "--uart-port",
        type=str,
        default="AUTO",
        help="Port UART serial (misal AUTO, COM3, COM4)",
    )
    parser.add_argument(
        "--baudrate", type=int, default=115200, help="Baudrate UART (default: 115200)"
    )
    # Conveyor tracker parameters
    parser.add_argument(
        "--inspection-line",
        type=float,
        default=0.5,
        help="Inspection line Y fraction (0.0=top, 1.0=bottom)",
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
        help="Path file kalibrasi homography 3x3 (.json atau .npy) untuk pemetaan px -> mm",
    )
    args = parser.parse_args()
    detect_realtime(args)
