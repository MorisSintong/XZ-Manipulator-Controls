"""
Debugger Sudut & Polaritas ROI (Langkah demi Langkah)
=====================================================
Menampilkan setiap tahap pengukuran sudut kapasitor pada ``angle_calculator.py``
dalam satu montase 2x3 (960x640):

    (1) ROI asli + kotak + panah polaritas + titik pt1/pt2
    (2) Grayscale + GaussianBlur 5x5
    (3) Mask Otsu BINARY            (4) Mask Otsu BINARY_INV
    (5) Kontur terpilih + sumbu mayor
    (6) Panel metrik (sudut, deviasi, koreksi servo, status, b1, b2, kontras, waktu)

Contoh:
    python debug_angle_roi.py --input crop_elco.png
    python debug_angle_roi.py --input folder_roi --class-name Elco_Salah --no-gui
"""

from __future__ import annotations

import argparse
import csv
import math
import sys
import time
from pathlib import Path
from typing import Any

import cv2
import numpy as np

SRC_DIR = Path(__file__).resolve().parents[1]
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from utils.angle_calculator import (
    _MORPH_KERNEL,
    evaluasi_qc_dan_servo,
)

RESULT_DIR = Path(__file__).resolve().parents[2] / "05_Hasil_Pengujian"
IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".bmp", ".tif", ".tiff", ".webp"}
TILE = 320
MONTAGE_SIZE = (3 * TILE, 2 * TILE)  # (lebar, tinggi) = 960x640

CSV_HEADER = ["filename", "width", "height", "angle_deg", "deviasi_deg", "koreksi_cw_deg",
              "status_qc", "b1", "b2", "contrast", "t_ms"]

WHITE = (255, 255, 255)
GREEN = (34, 197, 94)
RED = (38, 38, 239)
YELLOW = (0, 255, 255)
CYAN = (255, 255, 0)
ORANGE = (0, 165, 255)


def _valid_roi(roi: np.ndarray | None) -> bool:
    return roi is not None and roi.size > 0 and roi.shape[0] >= 5 and roi.shape[1] >= 5


def _to_bgr(img: np.ndarray) -> np.ndarray:
    if img.ndim == 2:
        return cv2.cvtColor(img, cv2.COLOR_GRAY2BGR)
    if img.shape[2] == 4:
        return cv2.cvtColor(img, cv2.COLOR_BGRA2BGR)
    return img


def _find_best_rect(blurred: np.ndarray, roi_area: int) -> dict[str, Any]:
    """Salinan logika pemilihan kontur ``hitung_sudut_kontur`` (INV dulu, lalu BINARY)."""
    masks: dict[str, np.ndarray] = {}
    best: dict[str, Any] = {"rect": None, "cnt": None, "mask": None}
    best_aspect = 0.0
    for name, ttype in (("BINARY_INV", cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU),
                        ("BINARY", cv2.THRESH_BINARY + cv2.THRESH_OTSU)):
        _, thresh = cv2.threshold(blurred, 0, 255, ttype)
        thresh = cv2.morphologyEx(thresh, cv2.MORPH_CLOSE, _MORPH_KERNEL, iterations=2)
        masks[name] = thresh
        contours, _ = cv2.findContours(thresh, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        if not contours:
            continue
        cnt = max(contours, key=cv2.contourArea)
        area = cv2.contourArea(cnt)
        if area > 0.9 * roi_area or area < 0.05 * roi_area:
            continue
        rect = cv2.minAreaRect(cnt)
        (_, _), (rw, rh), _ = rect
        if min(rw, rh) < 1:
            continue
        aspect = max(rw, rh) / (min(rw, rh) + 1e-6)
        if aspect > best_aspect:
            best_aspect = aspect
            best = {"rect": rect, "cnt": cnt, "mask": name}
    best["masks"] = masks
    return best


def _polarity_points(rect: tuple, gray: np.ndarray) -> dict[str, Any]:
    """Titik sampel polaritas, identik dengan ``hitung_sudut_kontur``."""
    h_roi, w_roi = gray.shape[:2]
    (cx, cy), (rw, rh), angle_rect = rect
    if rw < rh:
        angle_geom = (angle_rect + 90.0) % 180.0
        length = rh
    else:
        angle_geom = angle_rect % 180.0
        length = rw
    rad = math.radians(angle_geom)
    dist = (length / 2.0) * 0.6
    dx, dy = math.cos(rad) * dist, math.sin(rad) * dist
    pt1 = (int(np.clip(cx + dx, 0, w_roi - 1)), int(np.clip(cy + dy, 0, h_roi - 1)))
    pt2 = (int(np.clip(cx - dx, 0, w_roi - 1)), int(np.clip(cy - dy, 0, h_roi - 1)))
    ps = max(2, int(length * 0.08))

    def brightness(p: tuple[int, int]) -> float:
        patch = gray[max(0, p[1] - ps):min(h_roi, p[1] + ps + 1),
                     max(0, p[0] - ps):min(w_roi, p[0] + ps + 1)]
        return float(np.mean(patch)) if patch.size > 0 else 0.0

    return {"pt1": pt1, "pt2": pt2, "b1": brightness(pt1), "b2": brightness(pt2),
            "center": (cx, cy), "angle_geom": angle_geom, "length": length}


def _put(img: np.ndarray, text: str, org: tuple[int, int], color: tuple = WHITE,
         scale: float = 0.45) -> None:
    cv2.putText(img, text, org, cv2.FONT_HERSHEY_SIMPLEX, scale, (0, 0, 0), 3, cv2.LINE_AA)
    cv2.putText(img, text, org, cv2.FONT_HERSHEY_SIMPLEX, scale, color, 1, cv2.LINE_AA)


class _Tile:
    """Kanvas 320x320 berisi citra yang diskalakan (letterbox) + pemetaan koordinat."""

    def __init__(self, img: np.ndarray | None, title: str) -> None:
        self.canvas = np.zeros((TILE, TILE, 3), np.uint8)
        self.scale, self.ox, self.oy = 1.0, 0, 0
        if img is not None:
            h, w = img.shape[:2]
            self.scale = min(TILE / w, TILE / h)
            nw, nh = max(1, int(w * self.scale)), max(1, int(h * self.scale))
            resized = cv2.resize(_to_bgr(img), (nw, nh), interpolation=cv2.INTER_NEAREST)
            self.ox, self.oy = (TILE - nw) // 2, (TILE - nh) // 2
            self.canvas[self.oy:self.oy + nh, self.ox:self.ox + nw] = resized
        cv2.rectangle(self.canvas, (0, 0), (TILE - 1, 22), (30, 30, 30), -1)
        cv2.rectangle(self.canvas, (0, 0), (TILE - 1, TILE - 1), (90, 90, 90), 1)
        cv2.putText(self.canvas, title, (6, 16), cv2.FONT_HERSHEY_SIMPLEX, 0.45, YELLOW, 1, cv2.LINE_AA)

    def pt(self, p: tuple[float, float]) -> tuple[int, int]:
        return round(p[0] * self.scale + self.ox), round(p[1] * self.scale + self.oy)

    def note(self, text: str, color: tuple = ORANGE) -> None:
        cv2.rectangle(self.canvas, (0, TILE - 24), (TILE - 1, TILE - 1), (30, 30, 30), -1)
        cv2.putText(self.canvas, text, (6, TILE - 8), cv2.FONT_HERSHEY_SIMPLEX, 0.38, color, 1, cv2.LINE_AA)


def _fmt(v: float | None, spec: str = ".2f") -> str:
    return "-" if v is None else format(v, spec)


def _metrics_tile(res: dict[str, Any], class_name: str) -> np.ndarray:
    tile = _Tile(None, "(6) Metrik")
    lines = [
        f"Kelas       : {class_name}",
        f"Ukuran ROI  : {res['width']}x{res['height']}",
        f"sudut_act   : {_fmt(res['angle_deg'])}",
        f"deviasi     : {_fmt(res['deviasi_deg'])}",
        f"koreksi_servo: {_fmt(res['koreksi_cw_deg'])} CW",
        f"status_qc   : {res['status_qc']}",
        f"b1          : {_fmt(res['b1'], '.1f')}",
        f"b2          : {_fmt(res['b2'], '.1f')}",
        f"contrast    : {_fmt(res['contrast'], '.1f')}",
        f"t_ms        : {res['t_ms']:.3f}",
        f"metode      : {res['metode']}",
    ]
    ok = res["angle_deg"] is not None
    for i, text in enumerate(lines):
        color = WHITE
        if text.startswith("status_qc"):
            color = GREEN if res["status_qc"].startswith("BENAR") else (RED if ok else ORANGE)
        _put(tile.canvas, text, (10, 44 + i * 24), color, 0.45)
    return tile.canvas


def diagnose_roi(roi_bgr: np.ndarray, class_name: str = "Elco_Benar") -> dict[str, Any]:
    """Jalankan evaluasi QC pada ROI dan bangun montase diagnostik 960x640 (BGR).

    Kunci hasil: ``angle_deg, deviasi_deg, koreksi_cw_deg, arah_servo, status_qc, aksi,
    b1, b2, contrast, t_ms, width, height, metode, montage``.
    ``angle_deg`` bernilai ``None`` bila ROI kosong / <5x5 (status ``UKUR GAGAL``).
    """
    valid = _valid_roi(roi_bgr)
    height, width = (roi_bgr.shape[:2] if roi_bgr is not None and roi_bgr.ndim >= 2 else (0, 0))

    t0 = time.perf_counter()
    sudut, _ref, dev, kor, arah, status, aksi, _uart = evaluasi_qc_dan_servo(
        1, class_name, roi_bgr if valid else None)
    t_ms = (time.perf_counter() - t0) * 1000.0

    res: dict[str, Any] = {
        "angle_deg": sudut, "deviasi_deg": None if sudut is None else dev,
        "koreksi_cw_deg": None if sudut is None else kor, "arah_servo": arah,
        "status_qc": status, "aksi": aksi, "b1": None, "b2": None, "contrast": None,
        "t_ms": t_ms, "width": int(width), "height": int(height), "metode": "ROI tidak valid",
    }

    if not valid:
        blank = [_Tile(None, t) for t in (
            "(1) ROI asli", "(2) Gray + Blur 5x5", "(3) Otsu BINARY",
            "(4) Otsu BINARY_INV", "(5) Kontur + sumbu mayor")]
        for tile in blank:
            tile.note("ROI TIDAK VALID (<5x5 / kosong)")
        tiles = [t.canvas for t in blank] + [_metrics_tile(res, class_name)]
        res["montage"] = _assemble(tiles)
        return res

    roi = _to_bgr(roi_bgr)
    gray = cv2.cvtColor(roi, cv2.COLOR_BGR2GRAY)
    blurred = cv2.GaussianBlur(gray, (5, 5), 0)
    best = _find_best_rect(blurred, roi.shape[0] * roi.shape[1])
    masks = best["masks"]
    rect, cnt = best["rect"], best["cnt"]

    t1 = _Tile(roi, "(1) ROI asli")
    t2 = _Tile(blurred, "(2) Gray + Blur 5x5")
    t3 = _Tile(masks["BINARY"], "(3) Otsu BINARY" + (" *" if best["mask"] == "BINARY" else ""))
    t4 = _Tile(masks["BINARY_INV"], "(4) Otsu BINARY_INV" + (" *" if best["mask"] == "BINARY_INV" else ""))
    t5 = _Tile(roi, "(5) Kontur + sumbu mayor")

    if rect is None:
        res["metode"] = "fallback PCA (kontur tidak valid)" if sudut is not None else "gagal"
        t1.note("Tidak ada kontur valid")
        t5.note("Tidak ada kontur valid -> fallback PCA")
    else:
        res["metode"] = "kontur minAreaRect"
        pol = _polarity_points(rect, gray)
        b1, b2 = pol["b1"], pol["b2"]
        res.update(b1=b1, b2=b2, contrast=abs(b1 - b2))

        box = np.array([t1.pt(p) for p in cv2.boxPoints(rect)], np.int32)
        cv2.polylines(t1.canvas, [box], True, CYAN, 1, cv2.LINE_AA)
        pin_is_pt1 = b2 <= b1
        tail, head = (pol["pt2"], pol["pt1"]) if pin_is_pt1 else (pol["pt1"], pol["pt2"])
        cv2.arrowedLine(t1.canvas, t1.pt(tail), t1.pt(head), GREEN, 2, cv2.LINE_AA, tipLength=0.25)
        cv2.circle(t1.canvas, t1.pt(pol["pt1"]), 5, RED, 2, cv2.LINE_AA)
        cv2.circle(t1.canvas, t1.pt(pol["pt2"]), 5, YELLOW, 2, cv2.LINE_AA)
        _put(t1.canvas, "pt1", (t1.pt(pol["pt1"])[0] + 7, t1.pt(pol["pt1"])[1]), RED, 0.4)
        _put(t1.canvas, "pt2", (t1.pt(pol["pt2"])[0] + 7, t1.pt(pol["pt2"])[1]), YELLOW, 0.4)
        t1.note(f"b1={b1:.0f} b2={b2:.0f} | panah -> sisi kaki (lebih terang)", WHITE)

        cv2.drawContours(t5.canvas, [np.array([t5.pt(p[0]) for p in cnt], np.int32)], -1, GREEN, 2)
        rad = math.radians(pol["angle_geom"])
        half = pol["length"] / 2.0
        cx, cy = pol["center"]
        cv2.line(t5.canvas,
                 t5.pt((cx - math.cos(rad) * half, cy - math.sin(rad) * half)),
                 t5.pt((cx + math.cos(rad) * half, cy + math.sin(rad) * half)),
                 RED, 2, cv2.LINE_AA)
        t5.note(f"sumbu mayor {pol['angle_geom']:.1f} deg | mask {best['mask']}", WHITE)

    res["montage"] = _assemble([t1.canvas, t2.canvas, t3.canvas, t4.canvas, t5.canvas,
                                _metrics_tile(res, class_name)])
    return res


def _assemble(tiles: list[np.ndarray]) -> np.ndarray:
    return np.vstack([np.hstack(tiles[:3]), np.hstack(tiles[3:])])


def collect_images(path: Path) -> list[Path]:
    if path.is_dir():
        return sorted(p for p in path.iterdir() if p.suffix.lower() in IMAGE_EXTS)
    return [path] if path.is_file() else []


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Debug pengukuran sudut & polaritas ROI langkah demi langkah.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    parser.add_argument("--input", required=True, help="Path satu gambar ROI atau folder berisi gambar")
    parser.add_argument("--output-dir", default=str(RESULT_DIR / "debug_angle"),
                        help="Folder keluaran montase (default: 05_Hasil_Pengujian/debug_angle)")
    parser.add_argument("--class-name", default="Elco_Benar",
                        help="Nama kelas untuk evaluasi QC (default: Elco_Benar)")
    parser.add_argument("--csv", default=None,
                        help="Path CSV ringkasan (default: <output-dir>/angle_debug_summary.csv)")
    parser.add_argument("--no-gui", action="store_true",
                        help="Simpan montase saja tanpa cv2.imshow")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    images = collect_images(Path(args.input))
    if not images:
        print(f"ERROR: Tidak ada gambar ditemukan di '{args.input}'.", file=sys.stderr)
        return 1

    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    csv_path = Path(args.csv) if args.csv else out_dir / "angle_debug_summary.csv"
    csv_path.parent.mkdir(parents=True, exist_ok=True)

    with open(csv_path, "w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(CSV_HEADER)
        try:
            for img_path in images:
                roi = cv2.imread(str(img_path))
                if roi is None:
                    print(f"[LEWAT] Gagal membaca {img_path.name}", file=sys.stderr)
                    continue
                res = diagnose_roi(roi, args.class_name)
                cv2.imwrite(str(out_dir / f"{img_path.stem}_debug.png"), res["montage"])
                writer.writerow([
                    img_path.name, res["width"], res["height"],
                    *("" if res[k] is None else res[k] for k in
                      ("angle_deg", "deviasi_deg", "koreksi_cw_deg")),
                    res["status_qc"],
                    *("" if res[k] is None else f"{res[k]:.2f}" for k in ("b1", "b2", "contrast")),
                    f"{res['t_ms']:.3f}",
                ])
                print(f"{img_path.name}: sudut={_fmt(res['angle_deg'])} "
                      f"deviasi={_fmt(res['deviasi_deg'])} status={res['status_qc']} "
                      f"t={res['t_ms']:.2f}ms")
                if not args.no_gui:
                    cv2.imshow("Debug Sudut ROI  (tombol apa saja=lanjut, Q/ESC=keluar)", res["montage"])
                    if cv2.waitKey(0) & 0xFF in (27, ord("q"), ord("Q")):
                        break
        finally:
            if not args.no_gui:
                cv2.destroyAllWindows()
    print(f"Ringkasan CSV: {csv_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
