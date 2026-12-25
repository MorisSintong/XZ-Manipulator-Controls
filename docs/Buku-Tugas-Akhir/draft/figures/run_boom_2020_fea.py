"""Run CalculiX C3D10 cantilever FEA on the actual 20x20 V-slot boom STEP.

Uses FreeCAD 26.3's bundled gmsh.exe and ccx.exe (CalculiX 2.23) so the solver
pipeline matches docs/testing/records/cad_redesign_comparison_20261221/.
Outputs docs/Buku-Tugas-Akhir/draft/figures/boom_2020_fea_results.json.
"""

from __future__ import annotations

import hashlib
import json
import math
import os
import subprocess
import tempfile
from pathlib import Path

import numpy as np

OUT_DIR = Path(__file__).resolve().parent
ROOT = OUT_DIR.parents[3]
STEP_PATH = ROOT / "Hardware/CAD/COTS/20x20_aluminium_vslot_extrusion.stp"
OUT_JSON = OUT_DIR / "boom_2020_fea_results.json"

FC_BIN = Path(r"C:\Program Files\FreeCAD 26.3\bin")
FREECAD_CMD = FC_BIN / "FreeCADCmd.exe"
GMSH_EXE = FC_BIN / "gmsh.exe"
CCX_EXE = FC_BIN / "ccx.exe"

# Extruded Aluminium 6063-T5 (matching Bab 3.5.1 E = 69 GPa)
E_MPA = 69000.0
NU = 0.33
RHO_G_CM3 = 2.70
YIELD_MPA = 145.0  # Al 6063-T5 minimum tensile yield strength

# Tabel 3.18 / run_comparison_study.py moving carriage + head load (3x Z accel + gravity)
M_CARRIAGE_KG = 0.67
A_EFF_M_S2 = 10.25665
F_OP_N = M_CARRIAGE_KG * A_EFF_M_S2  # 6.8719555 N
L_SOFT_MAX_MM = 213.9  # xz_config.h X soft limit max


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def prepare_centered_step(work: Path) -> dict:
    """Center the 300 mm V-slot extrusion at x,y in [-10,10], z in [0,300] and compute exact I."""
    centered = work / "boom_2020_centered.step"
    meta_file = work / "geom_meta.json"
    code = f"""
import json, FreeCAD as App, Part
s = Part.read({str(STEP_PATH)!r})
assert s.isValid() and len(s.Solids) == 1
bb = s.BoundBox
cx = 0.5 * (bb.XMin + bb.XMax)
cy = 0.5 * (bb.YMin + bb.YMax)
z0 = bb.ZMin
s2 = s.copy()
s2.translate(App.Vector(-cx, -cy, -z0))
s2.exportStep({str(centered)!r})
bb2 = s2.BoundBox
end_face = None
for f in s2.Faces:
    if abs(f.normalAt(0,0).z) > 0.999 and f.Area > 50 and abs(f.CenterOfMass.z) < 0.1:
        end_face = f
        break
assert end_face is not None
mp = end_face.MatrixOfInertia
meta = {{
    "volume_mm3": float(s2.Volume),
    "length_mm": float(bb2.ZLength),
    "width_x_mm": float(bb2.XLength),
    "height_y_mm": float(bb2.YLength),
    "area_mm2": float(end_face.Area),
    "Ixx_mm4": float(mp.A11),
    "Iyy_mm4": float(mp.A22),
    "J_mm4": float(mp.A33),
}}
open({str(meta_file)!r}, "w").write(json.dumps(meta, indent=2))
"""
    subprocess.run(
        [str(FREECAD_CMD), "-c", code],
        check=True,
        capture_output=True,
        text=True,
    )
    meta = json.loads(meta_file.read_text(encoding="utf-8"))
    meta["centered_step"] = str(centered)
    return meta


def fc_env() -> dict[str, str]:
    env = dict(os.environ)
    env["PATH"] = f"{FC_BIN};{env.get('PATH', '')}"
    env["OMP_NUM_THREADS"] = "4"
    env["OPENBLAS_NUM_THREADS"] = "1"
    return env


def mesh_c3d10(step_file: Path, work: Path, h_mm: float, tag: str) -> tuple[np.ndarray, np.ndarray, float]:
    """Generate straight-sided C3D10 tetrahedral mesh matching run_comparison_study.py."""
    import gmsh

    gmsh.initialize()
    try:
        gmsh.option.setNumber("General.Terminal", 0)
        gmsh.model.add(tag)
        gmsh.model.occ.importShapes(str(step_file))
        gmsh.model.occ.synchronize()
        for k, v in {
            "General.NumThreads": 1,
            "Mesh.MeshSizeMin": 0.30 * h_mm,
            "Mesh.MeshSizeMax": h_mm,
            "Mesh.MeshSizeFromCurvature": 12,
            "Mesh.MeshSizeExtendFromBoundary": 0,
            "Mesh.SecondOrderLinear": 1,
            "Mesh.ElementOrder": 2,
        }.items():
            gmsh.option.setNumber(k, v)
        m = gmsh.model.mesh
        m.generate(3)
        ids, coords, _ = m.getNodes()
        assert np.array_equal(np.sort(ids), np.arange(1, len(ids) + 1))
        xyz = np.asarray(coords, dtype=np.float64).reshape(-1, 3)[np.argsort(ids)]
        tets = np.asarray(m.getElementsByType(11)[1], dtype=np.int64).reshape(-1, 10) - 1
        tets[:, [8, 9]] = tets[:, [9, 8]]
    finally:
        gmsh.finalize()

    vol = np.linalg.det(xyz[tets[:, 1:4]] - xyz[tets[:, :1]]) / 6.0
    assert vol.min() > 0, f"Negative tet Jacobian: {vol.min()}"
    return xyz, tets, float(vol.sum())


def parse_dat_block(lines: list[str], header_sub: str, expected_rows: int) -> np.ndarray:
    for idx, ln in enumerate(lines):
        if header_sub in ln:
            # Skip blank line after header
            start = idx + 2
            rows = []
            for r in lines[start:]:
                st = r.strip()
                if not st:
                    break
                rows.append([float(tok) for tok in st.split()])
                if len(rows) == expected_rows:
                    break
            return np.array(rows, dtype=np.float64)
    raise ValueError(f"Block not found in .dat: {header_sub}")


def run_case(
    work: Path,
    case_name: str,
    xyz: np.ndarray,
    tets: np.ndarray,
    span_mm: float,
    force_n: float,
) -> dict:
    """Run one CalculiX C3D10 static cantilever case: root z=0 fixed, downward -Y load at z=span_mm."""
    case_dir = work / case_name
    case_dir.mkdir(parents=True, exist_ok=True)

    fixed_mask = xyz[:, 2] <= 0.05
    # Apply vertical -Y load on top face strip centered at z = span_mm (width <= 6 mm, clamped inside [0, 300])
    z_lo = max(10.0, span_mm - 3.0)
    z_hi = min(300.0, span_mm + 3.0)
    if span_mm >= 298.0:
        z_lo, z_hi = 294.0, 300.0
    load_mask = (xyz[:, 1] >= 9.90) & (xyz[:, 2] >= z_lo) & (xyz[:, 2] <= z_hi)
    load_ids = np.flatnonzero(load_mask)
    assert len(load_ids) >= 4, f"Too few load nodes at L={span_mm}: {len(load_ids)}"
    f_per_node = -force_n / len(load_ids)
    # Effective z centroid of applied load
    z_load_eff = float(xyz[load_ids, 2].mean())

    deck_path = case_dir / "job.inp"
    with deck_path.open("w", encoding="utf-8") as deck:
        deck.write(f"*HEADING\n2020 V-Slot Cantilever {case_name}\n*NODE,NSET=NALL\n")
        for idx, (x, y, z) in enumerate(xyz, 1):
            deck.write(f"{idx},{x:.8f},{y:.8f},{z:.8f}\n")
        deck.write("*ELEMENT,TYPE=C3D10,ELSET=BODY\n")
        for idx, tet in enumerate(tets, 1):
            deck.write(f"{idx}," + ",".join(str(int(n) + 1) for n in tet) + "\n")
        deck.write("*NSET,NSET=BASE\n")
        for idx in np.flatnonzero(fixed_mask) + 1:
            deck.write(f"{int(idx)}\n")
        deck.write(
            f"*MATERIAL,NAME=AL6063\n*ELASTIC\n{E_MPA:.1f},{NU:.3f}\n"
            "*SOLID SECTION,ELSET=BODY,MATERIAL=AL6063\n"
            "*BOUNDARY\nBASE,1,3\n"
            "*STEP\n*STATIC\n*CLOAD\n"
        )
        for idx in load_ids + 1:
            deck.write(f"{int(idx)},2,{f_per_node:.10e}\n")
        deck.write(
            "*NODE PRINT,NSET=NALL\nU\n"
            "*NODE PRINT,NSET=BASE\nRF\n"
            "*EL PRINT,ELSET=BODY\nS\n"
            "*END STEP\n"
        )

    res = subprocess.run(
        [str(CCX_EXE), "job"],
        cwd=case_dir,
        capture_output=True,
        text=True,
        env=fc_env(),
    )
    ccx_out = res.stdout + "\n" + res.stderr
    assert res.returncode == 0 and "Job finished" in ccx_out and "*ERROR" not in ccx_out, ccx_out[-1500:]
    solver_ver = next((ln.strip() for ln in ccx_out.splitlines() if "CalculiX Version" in ln), "CalculiX")

    dat_lines = (case_dir / "job.dat").read_text(encoding="utf-8").splitlines()
    u = parse_dat_block(dat_lines, "displacements", len(xyz))
    rf = parse_dat_block(dat_lines, "forces", int(fixed_mask.sum()))
    ip = parse_dat_block(dat_lines, "stresses", len(tets) * 4)

    # Equilibrium checks
    rf_sum = rf[:, 1:4].sum(axis=0)
    f_ext = np.array([0.0, -force_n, 0.0])
    force_err = float(np.linalg.norm(rf_sum + f_ext))
    rf_nodes = rf[:, 0].astype(int) - 1
    m_rf = np.cross(xyz[rf_nodes], rf[:, 1:4]).sum(axis=0)
    loads_xyz = np.zeros_like(xyz)
    loads_xyz[load_ids, 1] = f_per_node
    m_ext = np.cross(xyz, loads_xyz).sum(axis=0)
    moment_err = float(np.linalg.norm(m_rf + m_ext))
    assert force_err < 1e-2 and moment_err < 0.5, (force_err, moment_err)

    # Deflection under load point (mean -uy of load strip) & max tip deflection
    uy_load_mm = float(-u[load_ids, 2].mean())
    uy_tip_mm = float(-u[xyz[:, 2] >= 299.9, 2].mean())
    u_max_mm = float(np.linalg.norm(u[:, 1:4], axis=1).max())

    # Von Mises stress at Gauss integration points
    xx, yy, zz, xy, xz, yz = ip[:, 2:8].T
    vm = np.sqrt(0.5 * ((xx - yy) ** 2 + (yy - zz) ** 2 + (zz - xx) ** 2) + 3.0 * (xy**2 + xz**2 + yz**2))
    vm_peak = float(vm.max())
    vm_p99 = float(np.percentile(vm, 99))

    return {
        "case": case_name,
        "solver": solver_ver,
        "span_nom_mm": span_mm,
        "z_load_eff_mm": round(z_load_eff, 3),
        "force_N": round(force_n, 4),
        "load_nodes": int(len(load_ids)),
        "fixed_nodes": int(fixed_mask.sum()),
        "force_balance_err_N": force_err,
        "moment_balance_err_Nmm": moment_err,
        "delta_at_load_mm": uy_load_mm,
        "delta_tip_mm": uy_tip_mm,
        "delta_max_mag_mm": u_max_mm,
        "vm_peak_MPa": vm_peak,
        "vm_p99_MPa": vm_p99,
        "SF_yield_145MPa": YIELD_MPA / vm_peak,
    }


def main() -> None:
    with tempfile.TemporaryDirectory(prefix="boom2020-fea-") as td:
        work = Path(td)
        meta = prepare_centered_step(work)
        step_centered = Path(meta["centered_step"])
        print(
            f"2020 V-Slot STEP: vol={meta['volume_mm3']:.2f} mm^3, area={meta['area_mm2']:.2f} mm^2, "
            f"Ixx={meta['Ixx_mm4']:.2f} mm^4, Iyy={meta['Iyy_mm4']:.2f} mm^4",
            flush=True,
        )

        # Coarse and fine C3D10 meshes
        xyz_c, tets_c, vol_c = mesh_c3d10(step_centered, work, h_mm=5.0, tag="coarse")
        xyz_f, tets_f, vol_f = mesh_c3d10(step_centered, work, h_mm=3.2, tag="fine")
        vol_err_c = 100.0 * abs(vol_c - meta["volume_mm3"]) / meta["volume_mm3"]
        vol_err_f = 100.0 * abs(vol_f - meta["volume_mm3"]) / meta["volume_mm3"]
        print(
            f"Meshes: coarse={len(tets_c)} C3D10 ({len(xyz_c)} nodes, dV={vol_err_c:.3f}%), "
            f"fine={len(tets_f)} C3D10 ({len(xyz_f)} nodes, dV={vol_err_f:.3f}%)",
            flush=True,
        )

        # Bending about X axis (load in -Y): I_bend = Ixx (from STEP cross-section)
        I_bend = meta["Ixx_mm4"]

        def eb_deflection_mm(force_n: float, L_mm: float) -> float:
            return force_n * (L_mm**3) / (3.0 * E_MPA * I_bend)

        cases = []
        # 1. Mesh convergence check at L=250 mm, F=20 N (coarse vs fine)
        r_coarse = run_case(work, "L250_F20_coarse", xyz_c, tets_c, 250.0, 20.0)
        r_coarse["mesh"] = "coarse"
        r_coarse["eb_at_load_mm"] = eb_deflection_mm(20.0, r_coarse["z_load_eff_mm"])
        cases.append(r_coarse)

        # 2. Span sweep on fine mesh at F=20 N (L = 150, 200, 250, 300 mm)
        for L_mm in (150.0, 200.0, 250.0, 300.0):
            r = run_case(work, f"L{int(L_mm)}_F20_fine", xyz_f, tets_f, L_mm, 20.0)
            r["mesh"] = "fine"
            r["eb_at_load_mm"] = eb_deflection_mm(20.0, r["z_load_eff_mm"])
            r["fea_over_eb"] = r["delta_at_load_mm"] / r["eb_at_load_mm"]
            cases.append(r)
            print(
                f"  L={L_mm:5.1f} mm (z_eff={r['z_load_eff_mm']:.2f}), F=20 N -> "
                f"FEA={r['delta_at_load_mm']:.4f} mm vs EB={r['eb_at_load_mm']:.4f} mm "
                f"(ratio={r['fea_over_eb']:.3f}), vm_peak={r['vm_peak_MPa']:.2f} MPa",
                flush=True,
            )

        # 3. Actual Tabel 3.18 operating load (F_op = 6.872 N) at soft-limit max (213.9 mm) and full tip (300 mm)
        for tag, L_mm in (("op_softlimit_213p9", L_SOFT_MAX_MM), ("op_tip_300", 300.0)):
            r = run_case(work, f"{tag}_fine", xyz_f, tets_f, L_mm, F_OP_N)
            r["mesh"] = "fine"
            r["eb_at_load_mm"] = eb_deflection_mm(F_OP_N, r["z_load_eff_mm"])
            r["fea_over_eb"] = r["delta_at_load_mm"] / r["eb_at_load_mm"]
            cases.append(r)
            print(
                f"  {tag}: L={L_mm:5.1f} mm, F={F_OP_N:.3f} N -> "
                f"FEA={r['delta_at_load_mm']:.4f} mm (tip={r['delta_tip_mm']:.4f} mm), "
                f"EB={r['eb_at_load_mm']:.4f} mm, vm_peak={r['vm_peak_MPa']:.2f} MPa, SF={r['SF_yield_145MPa']:.1f}",
                flush=True,
            )

        r_fine_250 = next(c for c in cases if c["case"] == "L250_F20_fine")
        eps_disp_pct = 100.0 * abs(r_fine_250["delta_at_load_mm"] - r_coarse["delta_at_load_mm"]) / r_fine_250["delta_at_load_mm"]
        eps_vm_pct = 100.0 * abs(r_fine_250["vm_peak_MPa"] - r_coarse["vm_peak_MPa"]) / r_fine_250["vm_peak_MPa"]

        payload = {
            "source_step": STEP_PATH.relative_to(ROOT).as_posix(),
            "source_step_sha256": sha256(STEP_PATH),
            "material": {
                "name": "Aluminium 6063-T5 (extruded V-slot 2020)",
                "E_MPa": E_MPA,
                "nu": NU,
                "rho_g_cm3": RHO_G_CM3,
                "yield_MPa": YIELD_MPA,
            },
            "geometry": {k: v for k, v in meta.items() if k != "centered_step"},
            "meshes": {
                "coarse": {"h_mm": 5.0, "elements": len(tets_c), "nodes": len(xyz_c), "vol_mm3": vol_c, "vol_err_pct": vol_err_c},
                "fine": {"h_mm": 3.2, "elements": len(tets_f), "nodes": len(xyz_f), "vol_mm3": vol_f, "vol_err_pct": vol_err_f},
            },
            "mesh_refinement_L250_F20": {
                "eps_disp_pct": round(eps_disp_pct, 3),
                "eps_vm_peak_pct": round(eps_vm_pct, 3),
            },
            "operating_load": {
                "m_carriage_kg": M_CARRIAGE_KG,
                "a_eff_m_s2": A_EFF_M_S2,
                "F_op_N": round(F_OP_N, 4),
                "L_soft_max_mm": L_SOFT_MAX_MM,
            },
            "cases": cases,
        }
        OUT_JSON.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
        print(f"Saved {OUT_JSON} (eps_disp={eps_disp_pct:.3f}%, eps_vm={eps_vm_pct:.3f}%)")


if __name__ == "__main__":
    main()
