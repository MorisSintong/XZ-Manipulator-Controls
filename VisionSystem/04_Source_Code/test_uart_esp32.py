"""
===============================================================================
  test_uart_esp32.py — PROGRAM PENGUJIAN KOMUNIKASI SERIAL UART KE ESP32
  Tugas Akhir: Quality Control Kapasitor Berdasarkan Polaritas
  Husein Alhamid (4212301035)
===============================================================================
"""

import argparse
import sys
import time
from pathlib import Path

ROOT_DIR = Path(__file__).parent.parent.resolve()
sys.path.append(str(ROOT_DIR / "04_Source_Code"))

import serial
from utils.angle_calculator import normalisasi_sudut_360
from utils.conveyor_tracker import DEFAULT_PASS_TOLERANCE_DEG
from utils.uart_handler import KoneksiUART, cari_port_esp32
from utils.uart_protocol import format_ascii_debug


def main():
    parser = argparse.ArgumentParser(description="Test Komunikasi Serial UART STM32/ESP32 (default: STATUS-only)")
    parser.add_argument('--port', type=str, default="AUTO", help='Port COM STM32/ESP32 (misal AUTO, COM3, COM4)')
    parser.add_argument('--baudrate', type=int, default=115200, help='Baudrate serial (default: 115200)')
    parser.add_argument('--angle', type=float, default=180.0, help='Sudut koreksi CW yang ingin diuji (0, 90, 180, -90, dsb.; dipakai bersama --send-pick)')
    parser.add_argument('--x-mm', type=float, default=100.0, help='Koordinat X uji dalam mm (default: 100.0, aman di dalam [10.0, 213.9])')
    parser.add_argument('--y-mm', type=float, default=70.0, help='Koordinat Y uji dalam mm (default: 70.0)')
    parser.add_argument('--send-pick', action='store_true', help='PERINGATAN: kirim perintah PICK fisik (0x01 / ASCII K,S,R) setelah handshake STATUS READY')
    parser.add_argument('--esp32-ascii', action='store_true', help='Kirim teks legacy ASCII langsung ke bridge ESP32 (PING; tambah --send-pick untuk K<id>,S<sudut>,R<koreksi>)')
    args = parser.parse_args()

    print("=" * 65)
    print("  PENGUJIAN KOMUNIKASI SERIAL UART ESP32")
    print("=" * 65)

    detected = cari_port_esp32()
    target_port = args.port if args.port.upper() != "AUTO" else detected
    print(f"  Deteksi Otomatis Port : {detected if detected else '(Tidak terdeteksi port aktif)'}")
    print(f"  Port yang Digunakan   : {target_port or '(tidak ada)'}")
    print(f"  Baudrate              : {args.baudrate} bps")
    print("=" * 65)
    if not target_port:
        print("\n[!] Tidak ada port tunggal yang dapat dipilih otomatis (0 atau >1 port).")
        print("    Gunakan --port COMx secara eksplisit.")
        sys.exit(1)

    koreksi_norm = normalisasi_sudut_360(args.angle)
    dev = (koreksi_norm + 180.0) % 360.0 - 180.0
    if abs(dev) < DEFAULT_PASS_TOLERANCE_DEG:
        cls_id = 1
        koreksi = 0.0
    else:
        cls_id = 2
        koreksi = koreksi_norm
    sudut_act = normalisasi_sudut_360(-koreksi_norm)

    if args.esp32_ascii:
        try:
            ser = serial.Serial(port=target_port, baudrate=args.baudrate, timeout=0.5)
        except serial.SerialException as exc:
            print(f"\n[!] Gagal membuka port ESP32 {target_port}: {exc}")
            sys.exit(1)
        try:
            time.sleep(1.5)
            print("\n[1] Mengirim sinyal uji 'PING' ke ESP32 (legacy ASCII, STATUS-only)...")
            ser.write(b"PING\n")
            time.sleep(0.5)
            ack = ser.readline().decode("utf-8", errors="ignore").strip()
            print(f"    [ESP32 Respon]: {ack}" if ack else "    (Belum ada respon teks dari ESP32)")

            if not args.send_pick:
                print("\n[OK] Mode STATUS-only selesai (tidak mengirim perintah PICK).")
                print("     Tambahkan --send-pick jika ingin mengirim paket gerak K,S,R.")
                return

            print("\n[PERINGATAN GERAK FISIK] --send-pick aktif: perintah ini dapat menggerakkan aktuator.")
            paket = f"K{cls_id},S{sudut_act:.1f},R{koreksi:.1f}\n"
            print(f"\n[2] Mengirim paket legacy ASCII: {paket.strip()}")
            ser.write(paket.encode("ascii"))
            t_start = time.time()
            dapat_ack = False
            while time.time() - t_start < 2.5:
                ack = ser.readline().decode("utf-8", errors="ignore").strip()
                if ack:
                    print(f"    [ESP32 ACK] -> {ack}")
                    dapat_ack = True
                    break
                time.sleep(0.1)
            if dapat_ack:
                print("\n[OK] SUKSES! ESP32 menerima paket legacy ASCII.")
            else:
                print("\n[i] Data telah dikirim. Pastikan firmware ESP32 mendukung format 'K<id>,S<sudut>,R<koreksi>'.")
        finally:
            ser.close()
        return

    uart = KoneksiUART(port=target_port, baudrate=args.baudrate)
    try:
        if not uart.is_connected:
            print("\n[!] PERINGATAN: Perangkat UART belum terhubung ke komputer.")
            print("    1. Pastikan kabel USB sudah dicolokkan ke port USB PC.")
            print("    2. Periksa driver USB-UART / Virtual COM di Device Manager.")
            print("    3. Gunakan --port COMx jika lebih dari satu port aktif.\n")
            sys.exit(1)

        print("\n[1] Meminta STATUS biner 18-byte (0x02) & menunggu STM32 READY (maks 3.0 dtk)...")
        hb_ok = uart.kirim_status()
        print(f"    Status request queued: {hb_ok}")
        deadline = time.monotonic() + 3.0
        while not uart.is_ready and time.monotonic() < deadline:
            time.sleep(0.1)

        health = uart.diagnostic_health
        print(
            f"    Transport health: ready={health.get('ready')} fault={health.get('fault')} "
            f"admission_failures={health.get('admission_failures')} decoder_errors={health.get('decoder_errors')}"
        )
        if not uart.is_ready:
            print("\n[ERROR] Timeout menunggu STM32 READY setelah 3.0 detik.")
            sys.exit(1)

        if not args.send_pick:
            print("\n[OK] Pemeriksaan komunikasi STATUS-only berhasil (tidak mengirim PICK).")
            print("     Tambahkan --send-pick untuk menguji paket PICK fisik (0x01).")
            return

        print("\n[PERINGATAN GERAK FISIK] --send-pick aktif: paket 0x01 dapat menggerakkan aktuator X/Z/R!")
        dbg = format_ascii_debug(1, cls_id, args.x_mm, args.y_mm, sudut_act, koreksi)
        print(f"\n[2] Mengirim paket deteksi biner 18-byte (0x01): {dbg.strip()}")
        det_ok = uart.kirim_deteksi(
            obj_id=1,
            class_id=cls_id,
            x_mm=args.x_mm,
            y_mm=args.y_mm,
            angle_deg=sudut_act,
            servo_correction_deg=koreksi,
            force=True,
        )
        drain_deadline = time.monotonic() + 2.0
        while uart.has_inflight_pick and time.monotonic() < drain_deadline:
            time.sleep(0.05)
        health = uart.diagnostic_health
        print(f"    Detection queued: {det_ok}")
        print(
            f"    Transport health: ready={health.get('ready')} fault={health.get('fault')} "
            f"admission_failures={health.get('admission_failures')} decoder_errors={health.get('decoder_errors')}"
        )
        if det_ok:
            print("\n[OK] Paket biner 18-byte diterima antrean TX.")
        else:
            print("\n[i] Paket tidak masuk antrean TX (STM32 belum READY atau terjadi admission failure).")
            sys.exit(1)
    finally:
        uart.tutup()


if __name__ == "__main__":
    main()
