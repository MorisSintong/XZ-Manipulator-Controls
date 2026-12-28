"""
Debugger Sudut & Polaritas ROI (Langkah demi Langkah)
=====================================================
Menampilkan setiap tahap pengukuran sudut kapasitor pada ``angle_calculator.py``
dalam satu montase 2x3 (960x640):

    (1) ROI asli + kotak + panah polaritas + titik pt1/pt2
    (2) Grayscale + GaussianBlur 5x5
    (3) Mask BG_DIFF                (4) Mask Otsu (BINARY / BINARY_INV)
    (5) Kontur terpilih + sumbu mayor
    (6) Panel metrik (sudut, deviasi, koreksi servo, status, b1, b2, kontras, waktu)

Contoh:
    python debug_angle_roi.py --input crop_elco.png
    python debug_angle_roi.py --input folder_roi --class-name Elco_Salah --no-gui
"""

from __future__ import annotations

import argparse
import csv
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
    analisis_sudut_kontur,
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
    roi = _to_bgr(roi_bgr) if valid else None

    t0 = time.perf_counter()
    diag = analisis_sudut_kontur(roi, collect_debug=True) if roi is not None else None
    sudut, _ref, dev, kor, arah, status, aksi, _uart = evaluasi_qc_dan_servo(
        1, class_name, roi, analysis=diag
    )
    t_ms = (time.perf_counter() - t0) * 1000.0

    res: dict[str, Any] = {
        "angle_deg": sudut, "deviasi_deg": None if sudut is None else dev,
        "koreksi_cw_deg": None if sudut is None else kor, "arah_servo": arah,
        "status_qc": status, "aksi": aksi, "b1": None, "b2": None, "contrast": None,
        "t_ms": t_ms, "width": int(width), "height": int(height), "metode": "ROI tidak valid",
    }

    if not valid or roi is None or diag is None:
        blank = [_Tile(None, t) for t in (
            "(1) ROI asli", "(2) Gray + Blur 5x5", "(3) Mask BG_DIFF",
            "(4) Otsu Fallback", "(5) Kontur + sumbu mayor")]
        for tile in blank:
            tile.note("ROI TIDAK VALID (<5x5 / kosong)")
        tiles = [t.canvas for t in blank] + [_metrics_tile(res, class_name)]
        res["montage"] = _assemble(tiles)
        return res

    masks = diag.get("masks", {})
    mask_name = diag.get("mask_name", "NONE")
    selected_mask = diag.get("selected_mask")
    blurred = diag.get("blurred")
    if blurred is None:
        blurred = cv2.GaussianBlur(cv2.cvtColor(roi, cv2.COLOR_BGR2GRAY), (5, 5), 0)

    otsu_key = "BINARY" if mask_name == "BINARY" else "BINARY_INV"
    if otsu_key not in masks and "BINARY" in masks:
        otsu_key = "BINARY"

    t1 = _Tile(roi, "(1) ROI asli")
    t2 = _Tile(blurred, "(2) Gray + Blur 5x5")
    t3 = _Tile(
        masks.get("BG_DIFF"),
        "(3) Mask BG_DIFF" + (" *" if mask_name == "BG_DIFF" else ""),
    )
    t4 = _Tile(
        masks.get(otsu_key),
        f"(4) Otsu {otsu_key}" + (" *" if mask_name == otsu_key else ""),
    )
    t5 = _Tile(roi, "(5) Kontur + sumbu mayor")

    res["metode"] = diag.get("method", "gagal")
    if "b_lead" in diag and "b_body" in diag:
        b_lead = float(diag["b_lead"])
        b_body = float(diag["b_body"])
        res.update(b1=b_lead, b2=b_body, contrast=abs(b_lead - b_body))

        pt_lead = diag["pt_lead"]
        pt_body = diag["pt_body"]
        cv2.arrowedLine(
            t1.canvas, t1.pt(pt_body), t1.pt(pt_lead), GREEN, 2, cv2.LINE_AA, tipLength=0.25
        )
        cv2.circle(t1.canvas, t1.pt(pt_lead), 5, RED, 2, cv2.LINE_AA)
        cv2.circle(t1.canvas, t1.pt(pt_body), 5, YELLOW, 2, cv2.LINE_AA)
        _put(t1.canvas, "lead", (t1.pt(pt_lead)[0] + 7, t1.pt(pt_lead)[1]), RED, 0.4)
        _put(t1.canvas, "body", (t1.pt(pt_body)[0] + 7, t1.pt(pt_body)[1]), YELLOW, 0.4)
        ratio = float(diag.get("mass_ratio", 1.0))
        t1.note(f"b_lead={b_lead:.0f} b_body={b_body:.0f} r={ratio:.2f} ({diag.get('pol_cue', '')})", WHITE)

        if selected_mask is not None:
            inv_s = 1.0 / float(diag.get("scale", 1.0))
            contours, _ = cv2.findContours(
                selected_mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE
            )
            scaled_cnts = [
                np.array([t5.pt((float(p[0][0]) * inv_s, float(p[0][1]) * inv_s)) for p in c], np.int32)
                for c in contours
                if len(c) >= 3
            ]
            if scaled_cnts:
                cv2.drawContours(t5.canvas, scaled_cnts, -1, GREEN, 2)

        cx, cy = diag["center"]
        ux, uy = diag["dir"]
        s_body = float(diag["s_body"])
        s_lead = float(diag["s_lead"])
        p_body = (cx + ux * s_body, cy + uy * s_body)
        p_lead = (cx + ux * s_lead, cy + uy * s_lead)
        cv2.line(t5.canvas, t5.pt(p_body), t5.pt(p_lead), RED, 2, cv2.LINE_AA)
        t5.note(f"sudut {diag['angle_deg']:.1f} deg | {diag['method']}", WHITE)
    else:
        t1.note(f"Segmentasi terbatas ({res['metode']})")
        t5.note(f"Metode: {res['metode']}")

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
