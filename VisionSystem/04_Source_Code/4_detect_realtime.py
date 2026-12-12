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
import time
from collections import deque
from pathlib import Path

if sys.stdout.encoding != "utf-8":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

import cv2
from ultralytics import YOLO

ROOT_DIR = Path(__file__).parent.parent.resolve()

from utils.angle_calculator import evaluasi_qc_dan_servo, gambar_anotasi
from utils.camera_source import create_camera_source, list_hikrobot_devices
from utils.conveyor_tracker import ConveyorTracker
from utils.uart_handler import KoneksiUART
from utils.uart_protocol import (
    PixelToConveyorMapper,
    format_ascii_debug,
)

DEFAULT_MODEL = ROOT_DIR / "03_Models" / "best.pt"
MAX_CONSECUTIVE_TIMEOUTS = 10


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

    print("=" * 70)
    print("  DETEKSI REAL-TIME QC KAPASITOR v2.0 — HUSEIN ALHAMID")
    print("=" * 70)
    print(f"  Model Weights : {model_path.name}")
    print(f"  Camera Backend: {args.camera_backend.upper()}")
    print(f"  Camera Source : {args.camera_serial or args.source}")
    print(f"  UART Port     : {args.uart_port if not args.no_uart else 'DISABLED'}")
    print("  Protocol      : Binary Framed (CRC16); debug display is local only")
    print(
        f"  Tracking      : Enabled (debounce, inspection line @ {args.inspection_line:.0%})"
    )
    print("=" * 70)

    model = YOLO(str(model_path))
    class_names = model.names

    # Buka Kamera (OpenCV atau Hikrobot MVS SDK)
    try:
        cap = create_camera_source(
            backend=args.camera_backend,
            source=args.source,
            serial_number=args.camera_serial,
            width=args.width,
            height=args.height,
            offset_x=args.offset_x,
            offset_y=args.offset_y,
            fps=args.fps,
            exposure_us=args.exposure,
            gain_db=args.gain,
            pixel_format=args.pixel_format,
            grab_strategy=args.grab_strategy,
            balance_white_auto=args.wb_auto,
            user_set=args.user_set,
            sdk_path=args.sdk_path,
        )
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
        print(f"  Active Camera : {cap.device_label}")

        if cap.backend_name == "opencv" and any(
            v is not None
            for v in (
                args.exposure,
                args.gain,
                args.pixel_format,
                args.offset_x,
                args.offset_y,
                args.wb_auto,
                args.user_set,
            )
        ):
            print(
                "[WARN] Parameter khusus SDK (--exposure/--gain/--pixel-format/--offset-x/"
                "--offset-y/--wb-auto/--user-set) diabaikan pada OpenCV."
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
        consecutive_timeouts = 0

        while True:
            t0 = time.perf_counter()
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
            results = model.predict(frame, conf=args.conf, iou=args.iou, verbose=False)
            annotated_frame = frame.copy()

            # ─── Collect all detections this frame ───
            frame_detections = []
            for r in results:
                b = r.boxes
                if b is None or len(b) == 0:
                    continue
                xyxy_all = b.xyxy.cpu().numpy().astype(int)
                cls_all = b.cls.int().tolist()
                conf_all = b.conf.tolist()
                for xyxy, cls_id, conf_val in zip(xyxy_all, cls_all, conf_all):
                    cls_name = class_names.get(cls_id, str(cls_id))
                    x1 = min(max(int(xyxy[0]), 0), frame_w)
                    y1 = min(max(int(xyxy[1]), 0), frame_h)
                    x2 = min(max(int(xyxy[2]), 0), frame_w)
                    y2 = min(max(int(xyxy[3]), 0), frame_h)

                    roi = frame[y1:y2, x1:x2]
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

                    # Draw annotation for ALL detections (visual feedback)
                    gambar_anotasi(
                        annotated_frame,
                        (x1, y1, x2, y2),
                        cls_name,
                        conf_val,
                        sudut_act,
                        dev,
                        kor_servo,
                        st_qc,
                        aksi,
                        sudut_ref=s_ref,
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

            fps = 1.0 / (time.perf_counter() - t0 + 1e-9)
            fps_history.append(fps)
            avg_fps = sum(fps_history) / len(fps_history)

            # Status Header Bar
            cv2.rectangle(annotated_frame, (0, 0), (frame_w, 35), (15, 15, 15), -1)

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
                (10, 24),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.48,
                c_uart,
                1,
                cv2.LINE_AA,
            )

            cv2.imshow("QC Kapasitor Real-Time v2.0 (Husein TA)", annotated_frame)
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
