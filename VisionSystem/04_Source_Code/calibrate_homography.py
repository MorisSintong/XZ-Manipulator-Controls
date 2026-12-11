"""
Kalibrasi Homography 3x3 (Kamera Piksel -> Koordinat Konveyor mm)
Tugas Akhir: Quality Control Kapasitor Berdasarkan Polaritas

Contoh penggunaan:
    uv run --project VisionSystem python VisionSystem/04_Source_Code/calibrate_homography.py ^
        --px "100,100;540,110;560,400;90,390" ^
        --mm "0,0;100,0;100,60;0,60" ^
        --output VisionSystem/homography.json
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

SOURCE_DIR = Path(__file__).resolve().parent
if str(SOURCE_DIR) not in sys.path:
    sys.path.insert(0, str(SOURCE_DIR))

from utils.uart_protocol import PixelToConveyorMapper


def _parse_point_list(raw: str) -> list[tuple[float, float]]:
    pts: list[tuple[float, float]] = []
    for item in raw.split(";"):
        token = item.strip()
        if not token:
            continue
        parts = [p.strip() for p in token.split(",")]
        if len(parts) != 2:
            raise ValueError(f"Format titik tidak valid: {token!r} (gunakan 'x,y;x2,y2;...')")
        pts.append((float(parts[0]), float(parts[1])))
    return pts


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Hitung dan simpan matriks homography 3x3 (px -> mm) ke JSON"
    )
    parser.add_argument(
        "--points-json",
        type=str,
        default=None,
        help="File JSON berisi {'pixel_points': [[x,y],...], 'world_mm_points': [[X,Y],...]}",
    )
    parser.add_argument(
        "--px",
        type=str,
        default=None,
        help="Daftar titik piksel dipisah ';', mis. '100,100;540,110;560,400;90,390'",
    )
    parser.add_argument(
        "--mm",
        type=str,
        default=None,
        help="Daftar titik dunia (mm) dipisah ';', mis. '0,0;100,0;100,60;0,60'",
    )
    parser.add_argument(
        "--output",
        type=str,
        required=True,
        help="Path output JSON kalibrasi homography (untuk --homography di 4_detect_realtime.py)",
    )
    args = parser.parse_args()

    if args.points_json:
        data = json.loads(Path(args.points_json).read_text(encoding="utf-8"))
        px_pts = [tuple(map(float, p)) for p in data["pixel_points"]]
        mm_pts = [tuple(map(float, p)) for p in data["world_mm_points"]]
    elif args.px and args.mm:
        px_pts = _parse_point_list(args.px)
        mm_pts = _parse_point_list(args.mm)
    else:
        parser.error("Berikan --points-json ATAU pasangan --px dan --mm.")

    mapper = PixelToConveyorMapper.from_point_correspondences(px_pts, mm_pts)
    out_path = mapper.save_homography(
        args.output, pixel_points=px_pts, world_mm_points=mm_pts
    )
    print(f"[✓] Homography tersimpan: {out_path}")
    print(f"    Titik kalibrasi : {len(px_pts)}")
    print(f"    RMS error       : {mapper.homography_rms_error_mm:.4f} mm")
    for idx, ((px, py), (wx, wy)) in enumerate(zip(px_pts, mm_pts, strict=True), start=1):
        mx, my = mapper.pixel_to_mm(px, py)
        err = ((mx - wx) ** 2 + (my - wy) ** 2) ** 0.5
        print(
            f"    #{idx}: px=({px:.1f}, {py:.1f}) -> mm=({mx:.2f}, {my:.2f}) "
            f"[target=({wx:.2f}, {wy:.2f}), err={err:.3f} mm]"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
