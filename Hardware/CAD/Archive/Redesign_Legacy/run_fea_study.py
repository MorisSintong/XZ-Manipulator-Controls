"""Direct Gmsh 4.15 + CalculiX 2.23 static FEA trade study.

Meshes each STEP with 2nd-order C3D10 tetrahedra using Gmsh OpenCASCADE kernel,
applies identical fixed and force boundary conditions by geometric face predicate,
solves via FreeCAD's portable CalculiX (ccx.exe), and parses .frd displacements
and von Mises stresses.

Run via: uv run --with gmsh python Hardware/CAD/Archive/Redesign_Legacy/run_fea_study.py
"""

from __future__ import annotations

import json
import math
import os
import subprocess
import tempfile
from pathlib import Path

import gmsh

PROTO_DIR = Path(__file__).resolve().parent / "prototypes"
CCX_EXE = Path("C:/Users/limbongmoris/Tools/FreeCAD/bin/ccx.exe")


def parse_frd_results(frd_path: Path) -> tuple[float, float, float]:
    """Parse CalculiX .frd ASCII output for max displacement (mm), max vM (MPa), and 99th-pct vM."""
    disps: list[float] = []
    vms: list[float] = []
    mode = None
    with frd_path.open("r", encoding="utf-8", errors="ignore") as f:
        for line in f:
            if line.startswith(" -4  DISP"):
                mode = "DISP"
                continue
            elif line.startswith(" -4  STRESS"):
                mode = "STRESS"
                continue
            elif line.startswith(" -3"):
                mode = None
                continue
            if mode == "DISP" and line.startswith(" -1"):
                try:
                    ux = float(line[13:25])
                    uy = float(line[25:37])
                    uz = float(line[37:49])
                    disps.append(math.sqrt(ux * ux + uy * uy + uz * uz))
                except ValueError:
                    pass
            elif mode == "STRESS" and line.startswith(" -1"):
                try:
                    sxx = float(line[13:25])
                    syy = float(line[25:37])
                    szz = float(line[37:49])
                    sxy = float(line[49:61])
                    syz = float(line[61:73])
                    szx = float(line[73:85])
                    vm = math.sqrt(
                        0.5 * ((sxx - syy) ** 2 + (syy - szz) ** 2 + (szz - sxx) ** 2)
                        + 3.0 * (sxy * sxy + syz * syz + szx * szx)
                    )
                    vms.append(vm)
                except ValueError:
                    pass
    if not disps or not vms:
        raise RuntimeError(f"Failed to parse DISP/STRESS from {frd_path}")
    vms_sorted = sorted(vms)
    p99 = vms_sorted[int(0.99 * (len(vms_sorted) - 1))]
    return max(disps), max(vms), p99


def run_static_fea(
    step_path: Path,
    fixed_pred,
    load_specs: list[tuple],  # (name, pred, force_vec_N)
    mesh_max_mm: float = 4.0,
    e_mpa: float = 2100.0,
    nu: float = 0.35,
) -> dict:
    gmsh.initialize()
    gmsh.option.setNumber("General.Terminal", 0)
    try:
        gmsh.model.add("part")
        gmsh.model.occ.importShapes(str(step_path))
        gmsh.model.occ.synchronize()

        vols = gmsh.model.getEntities(3)
        if len(vols) != 1:
            raise RuntimeError(f"Expected 1 3D volume in {step_path.name}, got {len(vols)}")
        vol_mm3 = gmsh.model.occ.getMass(3, vols[0][1])

        surfs = gmsh.model.getEntities(2)
        fixed_tags = []
        load_tag_map: dict[str, list[int]] = {name: [] for name, _, _ in load_specs}

        for _, stag in surfs:
            xmin, ymin, zmin, xmax, ymax, zmax = gmsh.model.occ.getBoundingBox(2, stag)
            cx, cy, cz = gmsh.model.occ.getCenterOfMass(2, stag)
            area = gmsh.model.occ.getMass(2, stag)
            info = (xmin, ymin, zmin, xmax, ymax, zmax, cx, cy, cz, area)
            if fixed_pred(*info):
                fixed_tags.append(stag)
            for name, lpred, _ in load_specs:
                if lpred(*info):
                    load_tag_map[name].append(stag)

        if not fixed_tags:
            raise RuntimeError(f"No fixed surfaces matched on {step_path.name}")
        for name, _, _ in load_specs:
            if not load_tag_map[name]:
                raise RuntimeError(f"No load surfaces matched for {name} on {step_path.name}")

        gmsh.option.setNumber("Mesh.CharacteristicLengthMax", mesh_max_mm)
        gmsh.option.setNumber("Mesh.CharacteristicLengthMin", 1.0)
        gmsh.option.setNumber("Mesh.Algorithm3D", 1)            # Standard Delaunay
        gmsh.option.setNumber("Mesh.Optimize", 1)
        gmsh.option.setNumber("Mesh.ElementOrder", 2)           # 2nd-order 10-node C3D10
        gmsh.option.setNumber("Mesh.SecondOrderIncomplete", 1)
        gmsh.option.setNumber("Mesh.SecondOrderLinear", 1)
        gmsh.model.mesh.generate(3)

        # Extract nodes & C3D10 elements (zero dropped tets)
        node_tags, node_coords, _ = gmsh.model.mesh.getNodes()
        elem_types, elem_tags_list, elem_node_tags_list = gmsh.model.mesh.getElements(3)

        # Collect unique boundary nodes for fixed & each load set
        def get_surf_nodes(tags: list[int]) -> list[int]:
            nset = set()
            for st in tags:
                nt, _, _ = gmsh.model.mesh.getNodes(2, st, includeBoundary=True)
                nset.update(int(x) for x in nt)
            return sorted(nset)

        fixed_nodes = get_surf_nodes(fixed_tags)
        load_nodes = {name: get_surf_nodes(tags) for name, tags in load_tag_map.items()}
        # Remove any node that is also fixed to avoid singular/wasted load
        fixed_set = set(fixed_nodes)
        for name in load_nodes:
            load_nodes[name] = [n for n in load_nodes[name] if n not in fixed_set]
            if not load_nodes[name]:
                raise RuntimeError(f"All load nodes for {name} were fixed on {step_path.name}")

        work_dir = Path(tempfile.mkdtemp(prefix="ccx_"))
        inp_path = work_dir / "job.inp"

        with inp_path.open("w", encoding="utf-8") as f:
            f.write("*NODE, NSET=NALL\n")
            for i, nt in enumerate(node_tags):
                x, y, z = node_coords[3 * i], node_coords[3 * i + 1], node_coords[3 * i + 2]
                f.write(f"{int(nt)}, {x:.6f}, {y:.6f}, {z:.6f}\n")

            ncoord = {
                int(nt): (node_coords[3 * i], node_coords[3 * i + 1], node_coords[3 * i + 2])
                for i, nt in enumerate(node_tags)
            }
            f.write("*ELEMENT, TYPE=C3D10, ELSET=EALL\n")
            tet_count = 0
            for etype, etags, enodes in zip(elem_types, elem_tags_list, elem_node_tags_list):
                if etype != 11:  # Gmsh 10-node tetrahedron
                    continue
                for idx, et in enumerate(etags):
                    ns = [int(x) for x in enodes[10 * idx : 10 * (idx + 1)]]
                    p0, p1, p2, p3 = ncoord[ns[0]], ncoord[ns[1]], ncoord[ns[2]], ncoord[ns[3]]
                    ax, ay, az = p1[0] - p0[0], p1[1] - p0[1], p1[2] - p0[2]
                    bx, by, bz = p2[0] - p0[0], p2[1] - p0[1], p2[2] - p0[2]
                    cx, cy, cz = p3[0] - p0[0], p3[1] - p0[1], p3[2] - p0[2]
                    det = ax * (by * cz - bz * cy) - ay * (bx * cz - bz * cx) + az * (bx * cy - by * cx)
                    if det <= 0.0:
                        raise RuntimeError(f"Non-positive tet det={det:.3e} on {step_path.name} elem {int(et)}")
                    # Gmsh 10-node -> CalculiX C3D10 (swap nodes 8 & 9)
                    reordered = [ns[0], ns[1], ns[2], ns[3], ns[4], ns[5], ns[6], ns[7], ns[9], ns[8]]
                    f.write(f"{int(et)}, " + ", ".join(str(n) for n in reordered) + "\n")
                    tet_count += 1

            def write_nset(set_name: str, nodes: list[int]):
                f.write(f"*NSET, NSET={set_name}\n")
                for i in range(0, len(nodes), 12):
                    f.write(", ".join(str(n) for n in nodes[i : i + 12]) + "\n")

            write_nset("NFIX", fixed_nodes)
            for name, nodes in load_nodes.items():
                write_nset(f"N_{name}", nodes)

            f.write("*MATERIAL, NAME=PETG\n")
            f.write("*ELASTIC\n")
            f.write(f"{e_mpa:.1f}, {nu:.3f}\n")
            f.write("*SOLID SECTION, ELSET=EALL, MATERIAL=PETG\n")
            f.write("*STEP\n")
            f.write("*STATIC\n")
            f.write("*BOUNDARY\n")
            f.write("NFIX, 1, 3, 0.0\n")
            f.write("*CLOAD\n")
            for name, _, (fx, fy, fz) in load_specs:
                nodes = load_nodes[name]
                n = len(nodes)
                for nd in nodes:
                    if abs(fx) > 1e-9:
                        f.write(f"{nd}, 1, {fx / n:.6f}\n")
                    if abs(fy) > 1e-9:
                        f.write(f"{nd}, 2, {fy / n:.6f}\n")
                    if abs(fz) > 1e-9:
                        f.write(f"{nd}, 3, {fz / n:.6f}\n")
            f.write("*NODE FILE\nU\n")
            f.write("*EL FILE\nS\n")
            f.write("*END STEP\n")

        env = {**os.environ, "PATH": str(CCX_EXE.parent) + os.pathsep + os.environ.get("PATH", ""), "OMP_NUM_THREADS": "4"}
        proc = subprocess.run(
            [str(CCX_EXE), "job"],
            cwd=str(work_dir),
            env=env,
            capture_output=True,
            text=True,
            timeout=120,
        )
        frd_path = work_dir / "job.frd"
        if proc.returncode != 0 or not frd_path.exists():
            raise RuntimeError(f"ccx failed on {step_path.name}: {proc.stdout[-400:]} {proc.stderr[-400:]}")

        max_disp, max_vm, p99_vm = parse_frd_results(frd_path)
        return {
            "file": step_path.name,
            "mass_g": round(vol_mm3 * 1.27e-3, 2),
            "vol_mm3": round(vol_mm3, 1),
            "nodes": len(node_tags),
            "tets": int(tet_count),
            "max_disp_mm": round(max_disp, 4),
            "max_vm_mpa": round(max_vm, 2),
            "p99_vm_mpa": round(p99_vm, 2),
        }
    finally:
        gmsh.finalize()


def main():
    results = {}

    # 1. ZGantry Cantilever Moment (M = 1.8 N*m -> +-42 N couple on elbow brackets + 12 N shear)
    def zg_fixed(xmin, ymin, zmin, xmax, ymax, zmax, cx, cy, cz, area):
        return abs(xmin - 48.0) < 0.2 and abs(xmax - 48.0) < 0.2 and area > 20.0

    def zg_pos_y(xmin, ymin, zmin, xmax, ymax, zmax, cx, cy, cz, area):
        return cy > 12.0 and cx > 53.0 and abs(zmax - zmin) < 0.3 and 14.0 <= cz <= 17.5 and area > 15.0

    def zg_neg_y(xmin, ymin, zmin, xmax, ymax, zmax, cx, cy, cz, area):
        return cy < -12.0 and cx > 53.0 and abs(zmax - zmin) < 0.3 and 14.0 <= cz <= 17.5 and area > 15.0

    zg_loads = [
        ("POSY", zg_pos_y, (0.0, 0.0, -48.0)),
        ("NEGY", zg_neg_y, (0.0, 0.0, 36.0)),
    ]

    print("=== ZGANTRY CANTILEVER FEA (M=1.8 N*m, V=12 N, PETG E=2100 MPa) ===")
    results["zgantry"] = []
    for fname in ["baseline_zgantry.step", "proto_zgantry_A_ribbed.step", "proto_zgantry_B_boxed.step"]:
        r = run_static_fea(PROTO_DIR / fname, zg_fixed, zg_loads, mesh_max_mm=4.5)
        results["zgantry"].append(r)
        print(
            f"  {r['file']:<30s} mass={r['mass_g']:5.1f}g  "
            f"max_disp={r['max_disp_mm']:.4f} mm  p99_vM={r['p99_vm_mpa']:5.2f} MPa  "
            f"peak_vM={r['max_vm_mpa']:5.2f} MPa  (tets={r['tets']})"
        )

    # 2. Z-StepperMount Floating 450mm Column (F = 30 N -Z on NEMA17 flange)
    # Fixed strictly at the M4 clamping bolt counterbore/hole faces (realistic bolt clamping!)
    def zs_fixed_bolts(xmin, ymin, zmin, xmax, ymax, zmax, cx, cy, cz, area):
        # Clamp strictly at the bolt hole/counterbore region around X=0, |Y| >= 19.8
        return abs(cx) < 5.0 and abs(cy) >= 19.8 and area > 5.0

    def zs_load(xmin, ymin, zmin, xmax, ymax, zmax, cx, cy, cz, area):
        return cx > 38.0 and abs(zmax - zmin) < 0.3 and -91.5 <= cz <= -87.0 and area > 100.0

    zs_loads = [("MOTOR", zs_load, (0.0, 0.0, -30.0))]

    print("\n=== Z-STEPPERMOUNT FLOATING 450MM COLUMN FEA (F=30 N -Z, PETG E=2100 MPa) ===")
    results["zstepper"] = []
    for fname in ["baseline_zstepper.step", "proto_zstepper_A_2bolt.step", "proto_zstepper_B_4bolt.step"]:
        r = run_static_fea(PROTO_DIR / fname, zs_fixed_bolts, zs_loads, mesh_max_mm=4.5)
        results["zstepper"].append(r)
        print(
            f"  {r['file']:<30s} mass={r['mass_g']:5.1f}g  "
            f"max_disp={r['max_disp_mm']:.4f} mm  p99_vM={r['p99_vm_mpa']:5.2f} MPa  "
            f"peak_vM={r['max_vm_mpa']:5.2f} MPa  (tets={r['tets']})"
        )

    out_json = PROTO_DIR / "fea_trade_study.json"
    out_json.write_text(json.dumps(results, indent=2), encoding="utf-8")
    print(f"\nSaved {out_json}")


if __name__ == "__main__":
    main()
