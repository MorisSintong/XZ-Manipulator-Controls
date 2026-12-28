"""
===============================================================================
  2_evaluate.py — PROGRAM EVALUASI KUANTITATIF MODEL
  Mengisi Tabel 3.3, 3.4, 3.6 (mAP, Precision, Recall, F1, Confusion Matrix)
  Tugas Akhir: Quality Control Kapasitor Berdasarkan Polaritas
  Husein Alhamid (4212301035)
===============================================================================
"""

import argparse
import io
import sys
from pathlib import Path

if sys.stdout.encoding != 'utf-8':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

from ultralytics import YOLO

ROOT_DIR = Path(__file__).parent.parent.resolve()
DEFAULT_MODEL = ROOT_DIR / "03_Models" / "best.pt"
DATA_YAML = ROOT_DIR / "02_Dataset" / "Kapasitor_Labeling_1500.v1i.yolo26" / "data.yaml"
OUTPUT_DIR = ROOT_DIR / "05_Hasil_Pengujian"

def evaluate(args):
    model_path = Path(args.weights)
    data_yaml = Path(args.data)
    if not model_path.exists():
        print(f"[ERROR] Bobot model tidak ditemukan: {model_path}")
        sys.exit(1)
    if not data_yaml.is_file():
        print(f"[ERROR] File konfigurasi dataset tidak ditemukan atau bukan file: {data_yaml}")
        sys.exit(1)
    data_yaml = data_yaml.resolve()

    print("=" * 70)
    print("  EVALUASI PERFORMA MODEL YOLO26 PADA DATASET UJI")
    print("  Tugas Akhir Machine Vision - Husein Alhamid (4212301035)")
    print("=" * 70)
    print(f"  Model Weights : {model_path}")
    print(f"  Dataset Config: {data_yaml}")
    print(f"  Split         : {args.split}")
    print("=" * 70)

    model = YOLO(str(model_path))
    metrics = model.val(
        data=str(data_yaml),
        split=args.split,
        imgsz=args.imgsz,
        iou=0.6,
        plots=True,
        project=str(OUTPUT_DIR),
        name="evaluation_metrics",
        exist_ok=True
    )

    map50 = metrics.box.map50
    map50_95 = metrics.box.map
    prec = metrics.box.mp
    rec = metrics.box.mr
    f1 = float(metrics.box.f1.mean())

    print("\n" + "=" * 70)
    print("  HASIL EVALUASI UNTUK NASKAH TUGAS AKHIR")
    print("=" * 70)
    print(f"  mAP@0.5               : {map50:.4f} ({map50*100:.2f}%)")
    print(f"  mAP@0.5:0.95          : {map50_95:.4f} ({map50_95*100:.2f}%)")
    print(f"  Precision (Rata-rata) : {prec:.4f} ({prec*100:.2f}%)")
    print(f"  Recall (Rata-rata)    : {rec:.4f} ({rec*100:.2f}%)")
    print(f"  F1-Score (Rata-rata)  : {f1:.4f} ({f1*100:.2f}%)")
    print("=" * 70)

    # Breakdown per kelas
    class_names = metrics.names
    print("\n  BREAKDOWN PER KELAS:")
    print(f"  {'Kelas':<25} | {'Precision':<10} | {'Recall':<10} | {'mAP50':<10} | {'mAP50-95':<10}")
    print("  " + "-" * 68)

    per_class_lines = []
    for pos, c in enumerate(metrics.box.ap_class_index):
        cls_name = class_names[int(c)]
        p_c = metrics.box.p[pos]
        r_c = metrics.box.r[pos]
        map50_c = metrics.box.ap50[pos]
        map_c = metrics.box.ap[pos]
        print(f"  {cls_name:<25} | {p_c:<10.4f} | {r_c:<10.4f} | {map50_c:<10.4f} | {map_c:<10.4f}")
        per_class_lines.append(f"{cls_name:<25} | P: {p_c:.4f} | R: {r_c:.4f} | mAP50: {map50_c:.4f} | mAP50-95: {map_c:.4f}")

    # Simpan laporan teks
    laporan_path = OUTPUT_DIR / "laporan_metrik_evaluasi.txt"
    with open(laporan_path, 'w', encoding='utf-8') as f:
        f.write("=================================================================\n")
        f.write("HASIL PENGUJIAN METRIK MACHINE VISION - HUSEIN ALHAMID (4212301035)\n")
        f.write("=================================================================\n")
        f.write(f"Model Checkpoint : {model_path.name}\n")
        f.write(f"Dataset Evaluasi : {data_yaml.parent.name} ({args.split} split)\n")
        f.write(f"Dataset Path     : {data_yaml}\n")
        f.write(f"mAP@0.5          : {map50:.4f} ({map50*100:.2f}%)\n")
        f.write(f"mAP@0.5:0.95     : {map50_95:.4f} ({map50_95*100:.2f}%)\n")
        f.write(f"Precision (Avg)  : {prec:.4f} ({prec*100:.2f}%)\n")
        f.write(f"Recall (Avg)     : {rec:.4f} ({rec*100:.2f}%)\n")
        f.write(f"F1-Score (Avg)   : {f1:.4f} ({f1*100:.2f}%)\n\n")
        f.write("RINCIAN PER KELAS:\n")
        f.writelines(f"  - {line}\n" for line in per_class_lines)
        f.write("=================================================================\n")

    print(f"\n[✓] Laporan metrik tersimpan di: {laporan_path}")
    print(f"[✓] Grafik visual (Confusion Matrix, PR Curve, F1 Curve) di: {OUTPUT_DIR / 'evaluation_metrics'}")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Evaluasi Model YOLO26")
    parser.add_argument('--data', type=str, default=str(DATA_YAML), help='Path file data.yaml dataset')
    parser.add_argument('--weights', type=str, default=str(DEFAULT_MODEL), help='Path model .pt')
    parser.add_argument('--imgsz', type=int, default=640, help='Ukuran gambar inferensi (default: 640)')
    parser.add_argument('--split', type=str, default='test', choices=['val', 'test'], help='Dataset split')
    args = parser.parse_args()
    evaluate(args)
