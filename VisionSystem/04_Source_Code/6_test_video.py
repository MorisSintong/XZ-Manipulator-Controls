"""
===============================================================================
  6_test_video.py — PENGUJIAN DETEKSI QC KAPASITOR VIA FILE VIDEO + UART ESP32
  Tugas Akhir: Quality Control Kapasitor Berdasarkan Polaritas
  Husein Alhamid (4212301035)
===============================================================================

  Deskripsi:
  Script ini membaca file video (.mp4, .avi, .mov, .mkv), menjalankan inferensi
  YOLO frame-per-frame, mengirim data koreksi ke ESP32 via UART, dan menampilkan
  visualisasi real-time serta rekap CSV.

  Output UART akan muncul di Serial Monitor Arduino IDE (jika ESP32 terhubung).

  Cara menjalankan:
    python 6_test_video.py --video "path/ke/video.mp4"
    python 6_test_video.py --video "path/ke/video.mp4" --uart-port COM3
    python 6_test_video.py --video "path/ke/video.mp4" --no-uart
    python 6_test_video.py --video "path/ke/video.mp4" --save-video --speed 0.5

===============================================================================
"""

import argparse
import csv
import io
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Any

if sys.stdout.encoding != 'utf-8':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

import cv2
from ultralytics import YOLO

# Import helper modul
ROOT_DIR = Path(__file__).parent.parent.resolve()
sys.path.append(str(ROOT_DIR / "04_Source_Code"))

from utils.angle_calculator import (
    evaluasi_qc_dan_servo,
    extract_padded_roi,
    gambar_anotasi,
    suppress_overlapping_boxes,
)
from utils.conveyor_tracker import (
    DEFAULT_PASS_TOLERANCE_DEG,
    VALID_FLOW_DIRS,
    ConveyorTracker,
)
from utils.uart_handler import KoneksiUART
from utils.uart_protocol import (
    PixelToConveyorMapper,
    XSafetyGuard,
    format_ascii_debug,
)

DEFAULT_MODEL = ROOT_DIR / "03_Models" / "best.pt"
DEFAULT_HOMOGRAPHY = ROOT_DIR / "homography.json"
DEFAULT_OUTPUT_DIR = ROOT_DIR / "05_Hasil_Pengujian" / "video_test_results"

# Ekstensi video yang didukung
VIDEO_EXTENSIONS = {'.mp4', '.avi', '.mov', '.mkv', '.wmv', '.flv', '.webm'}


def format_waktu(detik: float) -> str:
    """Format detik ke MM:SS.mmm"""
    total_ms = round(max(detik, 0.0) * 1000)
    m, ms = divmod(total_ms, 60_000)
    return f"{m:02d}:{ms / 1000:06.3f}"


def run_video_test(args):
    # ─── Validasi input video ───
    video_path = Path(args.video)
    if not video_path.exists():
        print(f"[ERROR] File video tidak ditemukan: {video_path}")
        sys.exit(1)
    if video_path.suffix.lower() not in VIDEO_EXTENSIONS:
        print(f"[ERROR] Format file tidak didukung: {video_path.suffix}")
        print(f"        Format yang didukung: {', '.join(sorted(VIDEO_EXTENSIONS))}")
        sys.exit(1)

    if args.speed <= 0:
        print(f"[ERROR] --speed harus > 0 (diberikan: {args.speed})")
        sys.exit(1)

    if args.legacy_uart and not args.no_uart:
        print("[ERROR] --legacy-uart ASCII tidak didukung oleh KoneksiUART biner 18-byte.")
        print("        Hapus --legacy-uart untuk protokol biner, atau gunakan --no-uart untuk mode offline.")
        sys.exit(2)

    # ─── Validasi model ───
    model_path = Path(args.weights)
    if not model_path.exists():
        print(f"[ERROR] Bobot model tidak ditemukan: {model_path}")
        sys.exit(1)

    # ─── Header informasi ───
    print("=" * 75)
    print("  PENGUJIAN DETEKSI QC KAPASITOR VIA VIDEO — HUSEIN ALHAMID")
    print("=" * 75)
    print(f"  File Video       : {video_path.name}")
    print(f"  Model Weights    : {model_path.name}")
    print(f"  Confidence       : {args.conf}")
    print(f"  UART Port        : {args.uart_port if not args.no_uart else 'DISABLED (mode offline)'}")
    print(f"  Kecepatan        : {args.speed}x")
    print(f"  Simpan Video     : {'Ya' if args.save_video else 'Tidak'}")
    print("=" * 75)

    # ─── Load model YOLO ───
    model = YOLO(str(model_path))
    class_names = model.names

    # ─── Buka video ───
    cap = cv2.VideoCapture(str(video_path))
    if not cap.isOpened():
        print(f"[ERROR] Tidak dapat membuka file video: {video_path}")
        sys.exit(1)

    video_writer = None
    out_video_path: Path | None = None
    uart = None
    uart_was_connected = False
    uart_port_label = ""
    uart_health_summary: dict[str, Any] = {}
    t_start_global = time.time()
    frame_count = 0
    total_deteksi = 0
    total_frames = 0
    hasil_rekap: list[list[Any]] = []
    csv_headers = [
        "No", "Frame", "Timestamp_Video", "Waktu_Inferensi_ms", "ID_Objek",
        "Kelas_Prediksi", "Confidence", "BBox_xyxy",
        "Sudut_Aktual_deg", "Sudut_Ref_deg", "Deviasi_deg",
        "Koreksi_Servo_deg", "Arah_Servo", "Status_QC",
        "Aksi_Sistem", "Perintah_UART", "ESP32_ACK"
    ]
    out_dir = Path(args.output)
    csv_file = out_dir / f"rekap_video_{video_path.stem}.csv"
    try:
        # Ambil properti video
        video_fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
        total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        video_width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        video_height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        durasi_video = total_frames / video_fps if video_fps > 0 else 0

        print(f"\n  Resolusi Video   : {video_width} x {video_height}")
        print(f"  FPS Video        : {video_fps:.1f}")
        print(f"  Total Frame      : {total_frames}")
        print(f"  Durasi Video     : {format_waktu(durasi_video)}")
        print("=" * 75)

        # ─── Setup output ───
        out_dir.mkdir(parents=True, exist_ok=True)
        screenshot_dir = out_dir / "screenshots"
        screenshot_dir.mkdir(parents=True, exist_ok=True)

        # Video writer (opsional, nama file bebas bentrok)
        if args.save_video:
            stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            candidate = out_dir / f"result_{video_path.stem}_{stamp}.mp4"
            suffix_idx = 1
            while candidate.exists():
                candidate = out_dir / f"result_{video_path.stem}_{stamp}_{suffix_idx}.mp4"
                suffix_idx += 1
            out_video_path = candidate
            fourcc = cv2.VideoWriter.fourcc(*'mp4v')
            video_writer = cv2.VideoWriter(
                str(out_video_path), fourcc, video_fps,
                (video_width, video_height)
            )
            if not video_writer.isOpened():
                print(f"[ERROR] Gagal membuka VideoWriter untuk: {out_video_path}")
                video_writer = None
                out_video_path = None
                sys.exit(1)
            print(f"  Output Video     : {out_video_path}")

        # ─── Inisialisasi Tracker, Coordinate Mapper, & Pengaman Batas X ───
        if args.homography is None and DEFAULT_HOMOGRAPHY.is_file():
            args.homography = str(DEFAULT_HOMOGRAPHY)
        elif args.homography and args.homography.lower() == "none":
            args.homography = None

        coord_mapper = PixelToConveyorMapper(
            pixels_per_mm_x=args.px_per_mm_x,
            pixels_per_mm_y=args.px_per_mm_y
        )
        if args.homography:
            coord_mapper.load_homography(args.homography)
            print(f"[✓] Homography aktif: {args.homography}")

        x_offset_mm = (
            float(args.x_offset_mm)
            if args.x_offset_mm is not None
            else float((coord_mapper.belt_metadata or {}).get("x_offset_mm", 0.0))
        )
        x_guard: XSafetyGuard | None = None
        if coord_mapper.homography is not None and not args.no_x_guard:
            try:
                x_guard = XSafetyGuard.from_homography_metadata(
                    coord_mapper.belt_metadata,
                    x_offset_mm=x_offset_mm,
                )
            except ValueError as exc:
                print(f"[ERROR] Konfigurasi pengaman batas X tidak valid: {exc}")
                sys.exit(2)
            print(
                f"[✓] Pengaman batas X aktif: X_grid=[{x_guard.effective_grid_x_min_mm:.1f}, "
                f"{x_guard.effective_grid_x_max_mm:.1f}] mm (X0={x_guard.x_offset_mm:+.1f} mm)"
            )
        elif args.no_x_guard and x_offset_mm != 0.0:
            print(f"[i] Offset X0={x_offset_mm:+.1f} mm tetap diterapkan meski --no-x-guard aktif.")

        uart_pick_allowed = (coord_mapper.homography is not None and x_guard is not None) or args.allow_uncalibrated_uart
        if not args.no_uart and not uart_pick_allowed:
            print(
                "[SAFETY INHIBIT] Homography atau pengaman batas X tidak aktif; "
                "pengiriman PICK fisik diblokir (gunakan --allow-uncalibrated-uart untuk override)."
            )

        tracker = ConveyorTracker(
            max_disappeared=args.max_disappeared,
            max_distance=args.max_distance,
            inspection_line_y=args.inspection_line,
            angle_window=args.angle_window,
            flow_dir=args.flow_dir,
        ) if not args.no_tracker else None

        # ─── Inisialisasi UART ke ESP32 ───
        if not args.no_uart:
            uart = KoneksiUART(port=args.uart_port, baudrate=args.baudrate)
            if uart.is_connected:
                print(f"\n[✓] ESP32 terhubung pada {uart.port} @ {args.baudrate} bps")
                print("    Data koreksi akan dikirim ke ESP32.")
                print("    Output ESP32 akan muncul di Serial Monitor Arduino IDE.")
            else:
                print("\n[!] ESP32 tidak terhubung. Berjalan dalam mode SIMULASI.")
                print("    Data UART akan ditampilkan di terminal ini saja.")
        else:
            print("\n[i] Mode OFFLINE (tanpa UART). Hanya inferensi dan visualisasi.")

        paused = False

        # Hitung delay antar-frame untuk kontrol playback
        delay_base_ms = int(1000.0 / video_fps) if video_fps > 0 else 33

        print(f"\n[✓] Memulai pengujian video... (Total: {total_frames} frame)")
        print("    Kontrol: [SPASI] Pause/Resume | [Q] Keluar | [S] Screenshot")
        print("    " + "-" * 71)
        print(f"    {'Frame':<8} | {'Waktu':<12} | {'Kelas':<22} | {'Conf':<6} | {'Status QC':<25} | {'UART':<20}")
        print("    " + "-" * 71)

        t_start_global = time.time()

        while True:
            # ─── Handle pause ───
            if paused:
                key = cv2.waitKey(50) & 0xFF
                if key == ord(' '):
                    paused = False
                    print("    [▶] RESUMED")
                elif key == ord('q'):
                    print("    [✕] Dihentikan oleh pengguna (saat pause).")
                    break
                continue

            # ─── Baca frame ───
            ret, frame = cap.read()
            if not ret:
                print("\n    [✓] Seluruh frame video telah diproses.")
                break

            frame_count += 1
            frame_h, frame_w = frame.shape[:2]
            timestamp_video = (frame_count - 1) / video_fps if video_fps > 0 else 0.0

            # ─── Inferensi YOLO ───
            t0 = time.perf_counter()
            results = model.predict(
                frame, conf=args.conf, iou=args.iou, agnostic_nms=True, verbose=False
            )
            t_inf_ms = (time.perf_counter() - t0) * 1000.0

            annotated_frame = frame.copy()
            frame_detections: list[dict[str, Any]] = []

            raw_boxes: list[tuple[tuple[int, int, int, int], int, float]] = []
            for r in results:
                for box in r.boxes:
                    xyxy = box.xyxy[0].cpu().numpy().astype(int)
                    raw_boxes.append(
                        (
                            (int(xyxy[0]), int(xyxy[1]), int(xyxy[2]), int(xyxy[3])),
                            int(box.cls[0].item()),
                            float(box.conf[0].item()),
                        )
                    )
            kept_boxes = suppress_overlapping_boxes(raw_boxes, iou_threshold=args.iou)

            for xyxy, cls_id, conf_val in kept_boxes:
                cls_name = class_names.get(cls_id, str(cls_id))
                roi = extract_padded_roi(frame, xyxy)
                sudut_act, s_ref, dev, kor_servo, arah, st_qc, aksi, uart_msg = evaluasi_qc_dan_servo(
                    cls_id, cls_name, roi
                )

                frame_detections.append({
                    'bbox': xyxy,
                    'class_id': cls_id,
                    'class_name': cls_name,
                    'conf': conf_val,
                    'angle': sudut_act,
                    'correction': kor_servo,
                    'sudut_ref': s_ref,
                    'deviasi': dev,
                    'arah': arah,
                    'status_qc': st_qc,
                    'aksi': aksi,
                    'uart_msg': uart_msg
                })

                # Gambar anotasi pada frame
                gambar_anotasi(
                    annotated_frame, xyxy, cls_name, conf_val,
                    sudut_act, dev, kor_servo, st_qc, aksi, sudut_ref=s_ref,
                    inplace=True
                )

            if tracker:
                # Spatial tracking & single-event debouncing at inspection line
                triggered = tracker.update(frame_detections, frame_h, frame_w)
                for obj in triggered:
                    total_deteksi += 1
                    cx, cy = obj['centroid']
                    try:
                        x_mm, y_mm = coord_mapper.pixel_to_mm(cx, cy)
                    except ValueError as exc:
                        print(f"    [WARN] Track #{obj['track_id']} dilewati, pemetaan gagal: {exc}")
                        continue
                    esp32_ack = ""

                    x_send_mm = x_mm + x_offset_mm
                    x_blocked = False
                    if x_guard is not None:
                        x_dec = x_guard.evaluate(x_mm)
                        if not x_dec.allowed:
                            x_blocked = True
                            esp32_ack = "BLOCKED_X_LIMIT"
                            print(
                                f"    [SAFETY BLOCK X] Track #{obj['track_id']} "
                                f"X={x_mm:.1f} mm ({x_dec.reason})"
                            )
                        else:
                            x_send_mm = x_dec.x_machine_mm

                    wire_id = obj['track_id'] % 65536
                    wire_cls_id = int(obj['class_id'])
                    wire_corr = 0.0 if wire_cls_id in (0, 1) else float(obj['correction'])
                    wire_uart_msg = format_ascii_debug(
                        wire_id, wire_cls_id, x_send_mm, y_mm, obj['angle'], wire_corr
                    ).strip()

                    if uart and uart.is_connected and not x_blocked:
                        if not uart_pick_allowed:
                            esp32_ack = "BLOCKED_UNCALIBRATED"
                            print(
                                f"    [SAFETY INHIBIT] Track #{obj['track_id']} TIDAK dikirim: "
                                "homography/x_guard tidak aktif"
                            )
                        elif uart.has_inflight_pick:
                            if tracker.untrigger(obj['track_id']):
                                esp32_ack = "INFLIGHT_RETRY"
                            else:
                                esp32_ack = "INFLIGHT_DROPPED"
                        else:
                            berhasil = uart.kirim_deteksi(
                                obj_id=wire_id,
                                class_id=wire_cls_id,
                                x_mm=x_send_mm,
                                y_mm=y_mm,
                                angle_deg=obj['angle'],
                                servo_correction_deg=wire_corr,
                                force=True,
                            )

                            if berhasil:
                                print(f"    [UART -> STM32] Frame {frame_count:>5} Track #{obj['track_id']}: {wire_uart_msg}")
                                esp32_ack = "QUEUED"
                            else:
                                if tracker.untrigger(obj['track_id']):
                                    esp32_ack = "NOT_READY_RETRY"
                                else:
                                    esp32_ack = "NOT_READY_DROPPED"
                    hasil_rekap.append([
                        total_deteksi, frame_count,
                        format_waktu(timestamp_video),
                        f"{t_inf_ms:.1f}", obj['track_id'],
                        obj['class_name'], f"{obj['conf']:.3f}",
                        f"[{obj['bbox'][0]},{obj['bbox'][1]},{obj['bbox'][2]},{obj['bbox'][3]}]",
                        f"{obj['angle']:.1f}", f"{obj['sudut_ref']:.1f}", f"{obj['deviasi']:+.1f}",
                        f"{wire_corr:+.1f}", obj['arah'], obj['status_qc'], obj['aksi'],
                        wire_uart_msg, esp32_ack
                    ])

                    print(f"    {frame_count:<8} | {format_waktu(timestamp_video):<12} | "
                          f"{obj['class_name']:<22} | {obj['conf']*100:>5.1f}% | {obj['status_qc']:<25} | Track #{obj['track_id']}")

                # Draw inspection line on frame
                if tracker.is_horizontal:
                    insp_x = int(args.inspection_line * frame_w)
                    cv2.line(annotated_frame, (insp_x, 0), (insp_x, frame_h), (0, 255, 255), 1, cv2.LINE_AA)
                    cv2.putText(annotated_frame, "INSPECTION LINE", (min(insp_x + 8, max(10, frame_w - 150)), 40),
                                cv2.FONT_HERSHEY_SIMPLEX, 0.4, (0, 255, 255), 1, cv2.LINE_AA)
                else:
                    insp_y = int(args.inspection_line * frame_h)
                    cv2.line(annotated_frame, (0, insp_y), (frame_w, insp_y), (0, 255, 255), 1, cv2.LINE_AA)
                    cv2.putText(annotated_frame, "INSPECTION LINE", (10, max(16, insp_y - 8)),
                                cv2.FONT_HERSHEY_SIMPLEX, 0.4, (0, 255, 255), 1, cv2.LINE_AA)
            else:
                # Mode tanpa tracker (legacy: proses setiap deteksi per-frame)
                for det in frame_detections:
                    total_deteksi += 1
                    esp32_ack = ""
                    if det['class_id'] == 0 or det['status_qc'] == "BUKAN ELCO (REJECT)":
                        wire_cls_id = 0
                        wire_corr = 0.0
                    elif abs(det['deviasi']) < DEFAULT_PASS_TOLERANCE_DEG:
                        wire_cls_id = 1
                        wire_corr = 0.0
                    else:
                        wire_cls_id = 2
                        wire_corr = float(det['correction'])

                    wire_uart_msg = (
                        f"K{wire_cls_id},S{det['angle']:.1f},R{wire_corr:.1f}"
                        if det['angle'] is not None
                        else ""
                    )
                    if uart and uart.is_connected and det['angle'] is not None:
                        if not uart_pick_allowed:
                            esp32_ack = "BLOCKED_UNCALIBRATED"
                        elif uart.has_inflight_pick:
                            esp32_ack = "INFLIGHT_SKIPPED"
                        else:
                            x1, y1, x2, y2 = det['bbox']
                            cx, cy = (x1 + x2) / 2.0, (y1 + y2) / 2.0
                            try:
                                x_mm, y_mm = coord_mapper.pixel_to_mm(cx, cy)
                            except ValueError:
                                esp32_ack = "MAP_ERR"
                                x_mm = None
                            if x_mm is not None:
                                x_send_mm = x_mm + x_offset_mm
                                x_blocked = False
                                if x_guard is not None:
                                    x_dec = x_guard.evaluate(x_mm)
                                    if not x_dec.allowed:
                                        x_blocked = True
                                        esp32_ack = "BLOCKED_X_LIMIT"
                                    else:
                                        x_send_mm = x_dec.x_machine_mm
                                if not x_blocked:
                                    wire_id = total_deteksi % 65536
                                    wire_uart_msg = format_ascii_debug(
                                        wire_id, wire_cls_id, x_send_mm, y_mm, det['angle'], wire_corr
                                    ).strip()
                                    berhasil = uart.kirim_deteksi(
                                        obj_id=wire_id,
                                        class_id=wire_cls_id,
                                        x_mm=x_send_mm,
                                        y_mm=y_mm,
                                        angle_deg=det['angle'],
                                        servo_correction_deg=wire_corr,
                                        force=True,
                                    )
                                    if berhasil:
                                        print(f"    [UART -> STM32] Frame {frame_count:>5}: {wire_uart_msg}")
                                        esp32_ack = "QUEUED"
                                    else:
                                        esp32_ack = "NOT_READY_OR_REJECTED"

                    hasil_rekap.append([
                        total_deteksi, frame_count,
                        format_waktu(timestamp_video),
                        f"{t_inf_ms:.1f}", total_deteksi,
                        det['class_name'], f"{det['conf']:.3f}",
                        f"[{det['bbox'][0]},{det['bbox'][1]},{det['bbox'][2]},{det['bbox'][3]}]",
                        f"{det['angle']:.1f}" if det['angle'] is not None else "N/A", f"{det['sudut_ref']:.1f}", f"{det['deviasi']:+.1f}",
                        f"{wire_corr:+.1f}", det['arah'], det['status_qc'], det['aksi'],
                        wire_uart_msg, esp32_ack
                    ])

                    print(f"    {frame_count:<8} | {format_waktu(timestamp_video):<12} | "
                          f"{det['class_name']:<22} | {det['conf']*100:>5.1f}% | {det['status_qc']:<25} | {wire_uart_msg:<20}")

            # ─── Status Header Bar pada frame ───
            _h, w = frame.shape[:2]
            cv2.rectangle(annotated_frame, (0, 0), (w, 40), (15, 15, 15), -1)

            # Progress bar
            progress = frame_count / total_frames if total_frames > 0 else 0
            bar_width = int(w * progress)
            cv2.rectangle(annotated_frame, (0, 36), (bar_width, 40), (34, 197, 94), -1)

            # UART status
            uart_status = "UART: OFF"
            c_uart = (120, 120, 120)
            if uart:
                if uart.is_connected:
                    uart_status = f"ESP32: ON ({uart.port})"
                    c_uart = (34, 197, 94)
                else:
                    uart_status = "ESP32: SIMULASI"
                    c_uart = (0, 165, 255)

            inf_fps = 1000.0 / t_inf_ms if t_inf_ms > 0 else 0
            header = (f"VIDEO TEST | Frame: {frame_count}/{total_frames} | "
                      f"{format_waktu(timestamp_video)} | "
                      f"Inf: {t_inf_ms:.0f}ms ({inf_fps:.0f}fps) | "
                      f"{uart_status} | Det: {total_deteksi}")
            cv2.putText(annotated_frame, header,
                        (10, 26), cv2.FONT_HERSHEY_SIMPLEX, 0.48, c_uart, 1, cv2.LINE_AA)

            # ─── Tampilkan frame ───
            cv2.imshow("Pengujian Video QC Kapasitor (Husein TA)", annotated_frame)

            # ─── Simpan frame ke video output ───
            if video_writer:
                video_writer.write(annotated_frame)

            # ─── Kontrol playback & keyboard ───
            effective_delay = max(1, int(delay_base_ms / args.speed))
            key = cv2.waitKey(effective_delay) & 0xFF

            if key == ord('q'):
                print(f"\n    [✕] Dihentikan oleh pengguna pada frame {frame_count}/{total_frames}.")
                break
            elif key == ord(' '):
                paused = True
                print(f"    [⏸] PAUSED pada frame {frame_count} ({format_waktu(timestamp_video)})")
            elif key == ord('s'):
                ss_path = screenshot_dir / f"ss_frame{frame_count}_{int(time.time())}.jpg"
                cv2.imwrite(str(ss_path), annotated_frame)
                print(f"    [📸] Screenshot tersimpan: {ss_path.name}")

    finally:
        cap.release()
        cv2.destroyAllWindows()
        if video_writer:
            video_writer.release()
        if uart:
            drain_deadline = time.monotonic() + 2.0
            while uart.has_inflight_pick and time.monotonic() < drain_deadline:
                time.sleep(0.05)
            uart_was_connected = uart.is_connected
            uart_port_label = uart.port
            uart_health_summary = dict(uart.diagnostic_health)
            uart.tutup()

    # ─── Simpan CSV rekap ───
    with open(csv_file, 'w', newline='', encoding='utf-8') as f:
        writer = csv.writer(f)
        writer.writerow(csv_headers)
        writer.writerows(hasil_rekap)

    durasi_total = time.time() - t_start_global

    # ─── Ringkasan Akhir ───
    print("\n" + "=" * 75)
    print("  PENGUJIAN VIDEO SELESAI")
    print("=" * 75)
    print(f"  File Video         : {video_path.name}")
    print(f"  Frame Diproses     : {frame_count} / {total_frames}")
    print(f"  Total Deteksi      : {total_deteksi} objek")
    print(f"  Durasi Pengujian   : {durasi_total:.2f} detik")
    print(f"  Kecepatan Rata²    : {frame_count / durasi_total:.1f} frame/detik" if durasi_total > 0 else "")
    print(f"  Laporan CSV        : {csv_file}")
    if out_video_path is not None:
        print(f"  Video Beranotasi   : {out_video_path}")
    if uart_was_connected:
        print(f"  UART STM32/ESP32   : Terhubung ke {uart_port_label}")
        print(
            f"                       health: ready={uart_health_summary.get('ready')} "
            f"fault={uart_health_summary.get('fault')} "
            f"admission_failures={uart_health_summary.get('admission_failures')} "
            f"decoder_errors={uart_health_summary.get('decoder_errors')}"
        )
    print("=" * 75 + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Pengujian Deteksi QC Kapasitor via File Video + UART ESP32"
    )
    parser.add_argument('--video', type=str, required=True,
                        help='Path ke file video (.mp4, .avi, .mov, .mkv)')
    parser.add_argument('--weights', type=str, default=str(DEFAULT_MODEL),
                        help='Path model .pt (default: best.pt)')
    parser.add_argument('--conf', type=float, default=0.55,
                        help='Confidence threshold (default: 0.55)')
    parser.add_argument('--iou', type=float, default=0.45,
                        help='NMS IoU threshold (default: 0.45)')
    parser.add_argument('--no-uart', action='store_true',
                        help='Nonaktifkan komunikasi UART ke ESP32 (mode offline)')
    parser.add_argument('--uart-port', type=str, default="AUTO",
                        help='Port UART serial ESP32 (misal AUTO, COM3, COM4)')
    parser.add_argument('--baudrate', type=int, default=115200,
                        help='Baudrate UART (default: 115200)')
    parser.add_argument('--speed', type=float, default=1.0,
                        help='Multiplier kecepatan playback (default: 1.0, lambat: 0.5)')
    parser.add_argument('--save-video', action='store_true',
                        help='Simpan video output beranotasi (.mp4)')
    parser.add_argument('--output', type=str, default=str(DEFAULT_OUTPUT_DIR),
                        help='Folder output hasil pengujian')
    # Conveyor tracker parameters
    parser.add_argument('--flow-dir', type=str, default='down', choices=list(VALID_FLOW_DIRS),
                        help='Arah gerak sabuk konveyor pada layar (default: down)')
    parser.add_argument('--inspection-line', type=float, default=0.5,
                        help='Inspection line fraction along flow axis (0.0..1.0)')
    parser.add_argument('--max-disappeared', type=int, default=15,
                        help='Max frames before dropping track')
    parser.add_argument('--max-distance', type=float, default=80.0,
                        help='Max centroid matching distance (pixels)')
    parser.add_argument('--no-tracker', action='store_true',
                        help='Nonaktifkan conveyor tracker (mode legacy per-frame)')
    # Coordinate mapping parameters
    parser.add_argument('--px-per-mm-x', type=float, default=5.0,
                        help='Pixels per mm on X axis')
    parser.add_argument('--px-per-mm-y', type=float, default=5.0,
                        help='Pixels per mm on Y axis')
    parser.add_argument('--angle-window', type=int, default=5,
                        help='Jumlah frame circular-median smoothing sudut (default: 5)')
    parser.add_argument('--homography', type=str, default=None,
                        help='Path file kalibrasi homography 3x3 (.json atau .npy) untuk pemetaan px -> mm')
    parser.add_argument('--x-offset-mm', type=float, default=None,
                        help='Offset asal mesin X0 (mm) pada P1')
    parser.add_argument('--no-x-guard', action='store_true',
                        help='Nonaktifkan pengaman batas X sisi host')
    parser.add_argument('--allow-uncalibrated-uart', action='store_true',
                        help='Izinkan pengiriman PICK UART walau homography/x_guard tidak aktif (BERISIKO)')
    parser.add_argument('--legacy-uart', action='store_true',
                        help='[DEPRECATED / DITOLAK] Format legacy ASCII UART tidak didukung oleh KoneksiUART biner')

    args = parser.parse_args()
    run_video_test(args)
