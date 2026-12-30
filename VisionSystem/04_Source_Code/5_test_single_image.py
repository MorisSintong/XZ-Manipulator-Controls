"""
===============================================================================
  5_test_single_image.py — PENGUJIAN CEPAT 1 GAMBAR SAMPEL
  Tugas Akhir: Quality Control Kapasitor Berdasarkan Polaritas
  Husein Alhamid (4212301035)
===============================================================================
"""

import argparse
import io
import sys
import time
from pathlib import Path

if sys.stdout.encoding != 'utf-8':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

import cv2
from ultralytics import YOLO

ROOT_DIR = Path(__file__).parent.parent.resolve()
sys.path.append(str(ROOT_DIR / "04_Source_Code"))

from utils.angle_calculator import (
    evaluasi_qc_dan_servo,
    extract_padded_roi,
    gambar_anotasi,
    suppress_overlapping_boxes,
)
from utils.conveyor_tracker import DEFAULT_PASS_TOLERANCE_DEG
from utils.uart_handler import KoneksiUART
from utils.uart_protocol import (
    DEFAULT_MACHINE_X_MAX_MM,
    DEFAULT_MACHINE_X_MIN_MM,
    PixelToConveyorMapper,
    XSafetyGuard,
)

DEFAULT_MODEL = ROOT_DIR / "03_Models" / "best.pt"
DEFAULT_HOMOGRAPHY = ROOT_DIR / "homography.json"
DEFAULT_SAMPLE_DIR = ROOT_DIR / "05_Hasil_Pengujian" / "sample_images"


def get_default_image() -> Path | None:
    if DEFAULT_SAMPLE_DIR.exists():
        for ext in ('*.png', '*.jpg', '*.jpeg', '*.bmp', '*.webp'):
            files = sorted(DEFAULT_SAMPLE_DIR.glob(ext))
            if files:
                return files[0]
    return None


DEFAULT_IMAGE = get_default_image()
OUTPUT_IMAGE = ROOT_DIR / "05_Hasil_Pengujian" / "hasil_single_test.png"


def test_single(args):
    model_path = Path(args.weights)
    if not args.image:
        print(
            "[ERROR] Tidak ada gambar sampel default di 05_Hasil_Pengujian/sample_images/. "
            "Jalankan dengan --image <path_gambar>."
        )
        sys.exit(1)
    image_path = Path(args.image)

    if not model_path.exists():
        print(f"[ERROR] Bobot model tidak ditemukan: {model_path}")
        sys.exit(1)
    if not image_path.exists():
        print(f"[ERROR] File gambar tidak ditemukan: {image_path}")
        sys.exit(1)

    if args.homography is None:
        if DEFAULT_HOMOGRAPHY.exists():
            args.homography = str(DEFAULT_HOMOGRAPHY)
    elif str(args.homography).strip().lower() == "none":
        args.homography = None

    print("=" * 65)
    print("  PENGUJIAN DETEKSI & SUDUT TUNGGAL (SINGLE IMAGE)")
    print("=" * 65)
    print(f"  Model  : {model_path.name}")
    print(f"  Gambar : {image_path.name}")
    print("=" * 65)

    model = YOLO(str(model_path))
    class_names = model.names

    img_bgr = cv2.imread(str(image_path))
    if img_bgr is None:
        raise FileNotFoundError(f"Gagal membaca gambar: {image_path}")
    results = model.predict(
        img_bgr, conf=args.conf, iou=args.iou, agnostic_nms=True, verbose=False
    )

    annotated_img = img_bgr.copy()
    raw_boxes = [
        (
            tuple(int(v) for v in box.xyxy[0].cpu().numpy().astype(int)),
            int(box.cls[0].item()),
            float(box.conf[0].item()),
        )
        for box in results[0].boxes
    ]
    kept_boxes = suppress_overlapping_boxes(raw_boxes, iou_threshold=args.iou)
    print(f"\n[HASIL] Ditemukan {len(kept_boxes)} objek:\n")

    coord_mapper = PixelToConveyorMapper()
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
            f"(X0={x_guard.x_offset_mm:+.1f} mm)"
        )
    elif args.no_x_guard and x_offset_mm != 0.0:
        print(f"[i] Offset X0={x_offset_mm:+.1f} mm tetap diterapkan meski --no-x-guard aktif.")

    uart_pick_allowed = (coord_mapper.homography is not None and x_guard is not None) or args.allow_uncalibrated_uart
    uart = None
    try:
        if args.send_uart:
            if not uart_pick_allowed:
                print(
                    "\n[SAFETY INHIBIT] Homography atau pengaman batas X tidak aktif; "
                    "pengiriman PICK fisik diblokir (gunakan --allow-uncalibrated-uart untuk override)."
                )
            uart = KoneksiUART(port=args.uart_port, baudrate=args.baudrate)
            if uart.is_connected:
                deadline = time.monotonic() + 3.0
                while not uart.is_ready and time.monotonic() < deadline:
                    time.sleep(0.05)
                if not uart.is_ready:
                    print("\n[UART] STM32 belum READY setelah 3.0 detik; paket tetap dicoba dikirim.")
            else:
                print(f"\n[UART] Gagal terhubung ke {uart.port_requested}. Cek kabel USB atau port COM.")

        for idx, (xyxy, cls_id, conf_val) in enumerate(kept_boxes, 1):
            cls_name = class_names.get(cls_id, str(cls_id))
            roi = extract_padded_roi(img_bgr, xyxy)
            sudut_act, s_ref, dev, kor_servo, arah, st_qc, aksi, _uart_msg = evaluasi_qc_dan_servo(
                cls_id, cls_name, roi, sudut_manual=args.angle
            )

            if cls_id == 0 or st_qc == "BUKAN ELCO (REJECT)":
                wire_cls_id = 0
                wire_corr = 0.0
            elif abs(dev) < DEFAULT_PASS_TOLERANCE_DEG:
                wire_cls_id = 1
                wire_corr = 0.0
            else:
                wire_cls_id = 2
                wire_corr = kor_servo

            wire_angle_str = f"{sudut_act:.1f}" if sudut_act is not None else "0.0"
            uart_msg = f"K{wire_cls_id},S{wire_angle_str},R{wire_corr:.1f}\n"

            cx = (xyxy[0] + xyxy[2]) / 2.0
            cy = (xyxy[1] + xyxy[3]) / 2.0
            try:
                pos_mm = coord_mapper.pixel_to_mm(cx, cy) if coord_mapper.homography is not None else None
            except ValueError:
                pos_mm = None

            x_dec = x_guard.evaluate(pos_mm[0]) if (x_guard is not None and pos_mm is not None) else None
            out_of_x = bool(x_dec is not None and not x_dec.allowed)

            sudut_str = f"{sudut_act:.1f}°" if sudut_act is not None else "N/A"
            print(f"  [{idx}] Kelas       : {cls_name} ({conf_val*100:.1f}%)")
            print(f"      Sudut Aktual: {sudut_str} (Input: {args.angle if args.angle is not None else sudut_str})")
            if pos_mm is not None:
                print(f"      Posisi (mm) : X={pos_mm[0]:.1f} | Y={pos_mm[1]:.1f}{' [LUAR BATAS X]' if out_of_x else ''}")
            print(f"      Status QC   : {st_qc}")
            print(f"      Deviasi     : {dev:+.1f}°")
            print(f"      Koreksi     : {kor_servo:+.1f}° ({arah})")
            print(f"      Aksi Sistem : {aksi}")
            print(f"      Data UART   : {uart_msg.strip()}")
            print("-" * 65)

            gambar_anotasi(
                annotated_img, xyxy, cls_name, conf_val,
                sudut_act, dev, kor_servo, st_qc, aksi, sudut_ref=s_ref,
                inplace=True,
                pos_mm=pos_mm,
                out_of_x_bounds=out_of_x,
            )

            if uart and uart.is_connected and sudut_act is not None:
                if not uart_pick_allowed:
                    print(
                        f"\n[SAFETY INHIBIT] Objek {idx} TIDAK dikirim: homography/x_guard tidak aktif "
                        "(tambahkan --allow-uncalibrated-uart untuk override)."
                    )
                    continue
                try:
                    x_mm, y_mm = pos_mm if pos_mm is not None else coord_mapper.pixel_to_mm(cx, cy)
                except ValueError as exc:
                    print(f"\n[UART] Objek {idx} dilewati, pemetaan gagal: {exc}")
                    continue
                x_send_mm = x_mm + x_offset_mm
                if x_guard is not None:
                    guard_dec = x_guard.evaluate(x_mm)
                    if not guard_dec.allowed:
                        print(
                            f"\n[SAFETY BLOCK X] Objek {idx} ditolak: "
                            f"X_grid={x_mm:.1f} mm ({guard_dec.reason}) — TIDAK dikirim ke STM32"
                        )
                        continue
                    x_send_mm = guard_dec.x_machine_mm
                admitted = uart.kirim_deteksi(
                    obj_id=idx,
                    class_id=wire_cls_id,
                    x_mm=x_send_mm,
                    y_mm=y_mm,
                    angle_deg=sudut_act,
                    servo_correction_deg=wire_corr,
                    force=True,
                )
                if admitted:
                    print(f"\n[UART -> STM32] Paket biner 18-byte masuk antrean TX (obj={idx}, cls={wire_cls_id}, X={x_send_mm:.1f} mm, angle={sudut_act:.1f}°, corr={wire_corr:+.1f}°)")
                else:
                    health = uart.diagnostic_health
                    print(f"\n[UART -> STM32] Paket ditolak antrean (ready={health.get('ready')}, admission_failures={health.get('admission_failures')})")
    finally:
        if uart:
            drain_deadline = time.monotonic() + 2.0
            while uart.has_inflight_pick and time.monotonic() < drain_deadline:
                time.sleep(0.05)
            uart.tutup()

    out_p = Path(args.output)
    out_p.parent.mkdir(parents=True, exist_ok=True)
    if cv2.imwrite(str(out_p), annotated_img):
        print(f"\n[✓] Gambar hasil anotasi disimpan di: {out_p}")
    else:
        print(f"\n[ERROR] Gagal menyimpan gambar hasil: {out_p}")

    if not args.no_show:
        cv2.imshow("Hasil Deteksi Tunggal (Tekan sembarang tombol untuk keluar)", annotated_img)
        cv2.waitKey(0)
        cv2.destroyAllWindows()

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Pengujian Single Image + Komunikasi UART STM32")
    parser.add_argument('--image', type=str, default=str(DEFAULT_IMAGE) if DEFAULT_IMAGE is not None else None, help='Path gambar')
    parser.add_argument('--weights', type=str, default=str(DEFAULT_MODEL), help='Path model .pt')
    parser.add_argument('--conf', type=float, default=0.55, help='Confidence threshold (default: 0.55)')
    parser.add_argument('--iou', type=float, default=0.45, help='NMS IoU threshold (default: 0.45)')
    parser.add_argument('--homography', type=str, default=None, help='Path file kalibrasi homography 3x3 (.json/.npy; otomatis memuat VisionSystem/homography.json bila ada, isi none untuk nonaktifkan)')
    parser.add_argument('--x-offset-mm', type=float, default=None, help='Offset asal mesin X0 (mm) pada P1')
    parser.add_argument('--belt-x-min-mm', type=float, default=None, help='Tepi kiri sabuk konveyor (mm)')
    parser.add_argument('--belt-x-max-mm', type=float, default=None, help='Tepi kanan sabuk konveyor (mm)')
    parser.add_argument('--belt-margin-mm', type=float, default=None, help='Margin aman tepi sabuk (mm)')
    parser.add_argument('--x-machine-min-mm', type=float, default=DEFAULT_MACHINE_X_MIN_MM, help=f'Soft-limit minimum X mesin (default: {DEFAULT_MACHINE_X_MIN_MM})')
    parser.add_argument('--x-machine-max-mm', type=float, default=DEFAULT_MACHINE_X_MAX_MM, help=f'Soft-limit maksimum X mesin (default: {DEFAULT_MACHINE_X_MAX_MM})')
    parser.add_argument('--no-x-guard', action='store_true', help='Nonaktifkan pengaman batas X sisi host')
    parser.add_argument('--allow-uncalibrated-uart', action='store_true', help='Izinkan pengiriman PICK UART walau homography/x_guard tidak aktif (BERISIKO)')
    parser.add_argument('--angle', type=float, default=None, help='Simulasi sudut manual (misal: -270, 90, 180)')
    parser.add_argument('--output', type=str, default=str(OUTPUT_IMAGE), help='Path simpan output')
    parser.add_argument('--no-show', action='store_true', help='Jangan tampilkan popup')
    parser.add_argument('--send-uart', action='store_true', help='Kirim hasil koreksi langsung ke ESP32 via UART')
    parser.add_argument('--uart-port', type=str, default="AUTO", help='Port UART ESP32 (AUTO, COM3, COM4, dsb.)')
    parser.add_argument('--baudrate', type=int, default=115200, help='Baudrate UART (default: 115200)')
    args = parser.parse_args()
    test_single(args)
