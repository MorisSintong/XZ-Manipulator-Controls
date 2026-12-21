"""Final Before-vs-After CalculiX static FEA in PLA+ (E=3000 MPa, nu=0.35, rho=1.24 g/cm^3).

Compares baseline vs redesigned parts under identical boundary conditions and loads:
  1. ZGantry: cantilever moment M=1.8 N*m (+-42 N couple on elbow seats) + 12 N shear
  2. Z-StepperMount: floating 450mm column load F=30 N -Z on NEMA17 flange
  3. ZaxisTopMount: radial/axial bearing reaction F=15 N -Z at bearing seat (X=61)
  4. X-Carriage: end-effector payload + vacuum/pick load F=10 N -Z at rotary spindle bore

Run via: uv run --with gmsh python -m Hardware.CAD.Archive.Redesign_Legacy.run_final_fea
"""

from __future__ import annotations

import json
from pathlib import Path

from Hardware.CAD.Archive.Redesign_Legacy.run_fea_study import run_static_fea

OUT_DIR = Path(__file__).resolve().parent
PROTO_DIR = OUT_DIR / "prototypes"
PARTS_DIR = OUT_DIR.parents[1] / "Production/Frame/parts"

E_PLA_PLUS = 3000.0
RHO_PLA_PLUS = 1.24e-3


def main():
    summary = {}

    # 1. ZGantry
    def zg_fixed(xmin, ymin, zmin, xmax, ymax, zmax, cx, cy, cz, area):
        return abs(xmin - 48.0) < 0.25 and abs(xmax - 48.0) < 0.25 and area > 20.0

    def zg_pos_y(xmin, ymin, zmin, xmax, ymax, zmax, cx, cy, cz, area):
        return abs(cx - 64.0) < 3.5 and abs(cy - 21.5) < 3.5 and 9.5 <= cz <= 16.5 and area > 5.0

    def zg_neg_y(xmin, ymin, zmin, xmax, ymax, zmax, cx, cy, cz, area):
        return abs(cx - 64.0) < 3.5 and abs(cy + 21.5) < 3.5 and 9.5 <= cz <= 16.5 and area > 5.0

    zg_loads = [("POSY", zg_pos_y, (0.0, 0.0, -48.0)), ("NEGY", zg_neg_y, (0.0, 0.0, 36.0))]

    print("=== 1. ZGANTRY (PLA+ E=3000 MPa, M=1.8 N*m + 12 N shear) ===")
    summary["ZGantry"] = {}
    for label, path in [("baseline", PROTO_DIR / "baseline_zgantry.step"), ("redesign", PARTS_DIR / "ZGantry.step")]:
        r = run_static_fea(path, zg_fixed, zg_loads, mesh_max_mm=4.5, e_mpa=E_PLA_PLUS)
        r["mass_pla_plus_g"] = round(r["vol_mm3"] * RHO_PLA_PLUS, 2)
        summary["ZGantry"][label] = r
        print(f"  {label:<10s} mass={r['mass_pla_plus_g']:5.1f}g  disp={r['max_disp_mm']:.4f} mm  p99_vM={r['p99_vm_mpa']:5.2f} MPa  peak_vM={r['max_vm_mpa']:5.2f} MPa")

    # 2. Z-StepperMount
    def zs_fixed(xmin, ymin, zmin, xmax, ymax, zmax, cx, cy, cz, area):
        return abs(cx) < 5.0 and abs(cy) >= 19.8 and area > 5.0

    def zs_load(xmin, ymin, zmin, xmax, ymax, zmax, cx, cy, cz, area):
        return cx > 38.0 and abs(zmax - zmin) < 0.35 and -91.5 <= cz <= -87.0 and area > 100.0

    zs_loads = [("MOTOR", zs_load, (0.0, 0.0, -30.0))]

    print("\n=== 2. Z-STEPPERMOUNT (PLA+ E=3000 MPa, floating 450mm column, F=30 N -Z) ===")
    summary["Z-StepperMount"] = {}
    for label, path in [("baseline", PROTO_DIR / "baseline_zstepper.step"), ("redesign", PARTS_DIR / "Z-StepperMount.step")]:
        r = run_static_fea(path, zs_fixed, zs_loads, mesh_max_mm=4.5, e_mpa=E_PLA_PLUS)
        r["mass_pla_plus_g"] = round(r["vol_mm3"] * RHO_PLA_PLUS, 2)
        summary["Z-StepperMount"][label] = r
        print(f"  {label:<10s} mass={r['mass_pla_plus_g']:5.1f}g  disp={r['max_disp_mm']:.4f} mm  p99_vM={r['p99_vm_mpa']:5.2f} MPa  peak_vM={r['max_vm_mpa']:5.2f} MPa")

    # 3. ZaxisTopMount
    def zt_fixed(xmin, ymin, zmin, xmax, ymax, zmax, cx, cy, cz, area):
        return cx < 20.5 and abs(zmin - 150.0) < 0.3 and abs(zmax - 150.0) < 0.3 and area > 20.0

    def zt_load(xmin, ymin, zmin, xmax, ymax, zmax, cx, cy, cz, area):
        return abs(cx - 61.0) < 3.0 and abs(abs(cy) - 18.0) < 3.0 and 150.0 <= cz <= 156.5 and area > 5.0

    zt_loads = [("BEARING", zt_load, (0.0, 0.0, -15.0))]

    print("\n=== 3. ZAXISTOPMOUNT (PLA+ E=3000 MPa, F=15 N -Z at bearing seat) ===")
    summary["ZaxisTopMount"] = {}
    for label, path in [("baseline", PROTO_DIR / "baseline_ztop.step"), ("redesign", PARTS_DIR / "ZaxisTopMount.step")]:
        if not path.exists():
            continue
        r = run_static_fea(path, zt_fixed, zt_loads, mesh_max_mm=4.5, e_mpa=E_PLA_PLUS)
        r["mass_pla_plus_g"] = round(r["vol_mm3"] * RHO_PLA_PLUS, 2)
        summary["ZaxisTopMount"][label] = r
        print(f"  {label:<10s} mass={r['mass_pla_plus_g']:5.1f}g  disp={r['max_disp_mm']:.4f} mm  p99_vM={r['p99_vm_mpa']:5.2f} MPa  peak_vM={r['max_vm_mpa']:5.2f} MPa")

    # 4. X-Carriage
    def xc_fixed(xmin, ymin, zmin, xmax, ymax, zmax, cx, cy, cz, area):
        return abs(xmin - 108.0) < 0.25 and abs(xmax - 108.0) < 0.25 and area > 20.0

    def xc_load(xmin, ymin, zmin, xmax, ymax, zmax, cx, cy, cz, area):
        return abs(cx - 151.4) < 12.0 and abs(cy - 96.73) < 12.0 and 2.5 <= cz <= 8.5 and area > 5.0

    xc_loads = [("PAYLOAD", xc_load, (0.0, 0.0, -10.0))]

    print("\n=== 4. X-CARRIAGE (PLA+ E=3000 MPa, F=10 N -Z at end-effector plate) ===")
    summary["X-Carriage"] = {}
    for label, path in [("baseline", PROTO_DIR / "baseline_xcarriage.step"), ("redesign", OUT_DIR / "parts/X-Carriage.step")]:
        if not path.exists():
            continue
        r = run_static_fea(path, xc_fixed, xc_loads, mesh_max_mm=4.5, e_mpa=E_PLA_PLUS)
        r["mass_pla_plus_g"] = round(r["vol_mm3"] * RHO_PLA_PLUS, 2)
        summary["X-Carriage"][label] = r
        print(f"  {label:<10s} mass={r['mass_pla_plus_g']:5.1f}g  disp={r['max_disp_mm']:.4f} mm  p99_vM={r['p99_vm_mpa']:5.2f} MPa  peak_vM={r['max_vm_mpa']:5.2f} MPa")

    (OUT_DIR / "final_fea_report.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print("\nSaved Hardware/CAD/Archive/Redesign_Legacy/final_fea_report.json")


if __name__ == "__main__":
    main()
