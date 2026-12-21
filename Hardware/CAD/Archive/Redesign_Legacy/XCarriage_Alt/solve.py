"""Run as Hardware.CAD.Archive.Redesign_Legacy.XCarriage_Alt.solve [reference|alt] [max_edge_mm]."""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

import gmsh
import meshio
import numpy as np
import pyvista as pv

from Hardware.CAD.Production.Frame import assembly_params as p

OUT = Path(__file__).resolve().parent
CCX = Path("C:/Users/limbongmoris/Tools/FreeCAD/bin/ccx.exe")
FORCE = -10.0


def mesh(step: Path, size: float):
    gmsh.initialize()
    try:
        gmsh.option.setNumber("General.Terminal", 0)
        m = gmsh.model
        m.occ.importShapes(str(step))
        m.occ.synchronize()
        (volume,) = m.getEntities(3)
        for option, value in {
            "MeshSizeMax": size,
            "MeshSizeMin": 0.8,
            "ElementOrder": 2,
            "SecondOrderLinear": 1,
        }.items():
            gmsh.option.setNumber("Mesh." + option, value)
        m.mesh.generate(3)
        tags, coords, _ = m.mesh.getNodes()
        types, _, cells = m.mesh.getElements(3)
        assert list(types) == [11]
        xyz = np.asarray(coords).reshape((-1, 3))[np.argsort(tags)]
        assert np.array_equal(np.sort(tags), np.arange(1, len(tags) + 1))
        # VTK / meshio and CalculiX use the same midside order, unlike Gmsh.
        tet = (
            np.asarray(cells[0])
            .reshape((-1, 10))[:, [0, 1, 2, 3, 4, 5, 6, 7, 9, 8]]
            .astype(int)
            - 1
        )
        base = xyz[tet[:, :4]]
        det = np.linalg.det(base[:, 1:] - base[:, :1])
        assert det.min() > 0 and abs(det.sum() / 6 / m.occ.getMass(*volume) - 1) < 0.02
        for i, (a, b) in enumerate(((0, 1), (1, 2), (2, 0), (0, 3), (1, 3), (2, 3)), 4):
            assert np.allclose(xyz[tet[:, i]], (base[:, a] + base[:, b]) / 2)
        return xyz, tet
    finally:
        gmsh.finalize()


def deck(path: Path, xyz, tet):
    x, y, z = xyz.T
    # Clamp only the block footprint; do not fix the free tail of the motor deck.
    fixed = np.flatnonzero(
        (abs(x - p.X_BLOCK_FACE) < 1e-5)
        & (abs(y - p.SPINDLE[1]) <= 22.7)
        & (z >= p.X_BLOCK_TOP - 27)
        & (z <= p.X_BLOCK_TOP)
    )
    # Apply the same resultant to the three spindle fasteners on both decks.
    # Load the first 3 mm of each bore (the common grip below the legacy recess).
    groups = [
        np.flatnonzero((np.hypot(x - a, y - b) <= 1.76) & (z <= p.PAYLOAD_Z + 3.0001))
        for a, b in p.CUP_HOLES
    ]
    assert fixed.size and all(len(g) >= 6 for g in groups)
    with path.open("w", encoding="ascii") as f:
        f.write("*NODE,NSET=ALLN\n")
        for i, row in enumerate(xyz, 1):
            f.write(f"{i},{row[0]:.8f},{row[1]:.8f},{row[2]:.8f}\n")
        f.write("*ELEMENT,TYPE=C3D10,ELSET=ALLE\n")
        for i, row in enumerate(tet + 1, 1):
            f.write(f"{i}," + ",".join(map(str, row)) + "\n")
        f.write("*NSET,NSET=BLOCK\n")
        for i in range(0, len(fixed), 12):
            f.write(",".join(map(str, fixed[i : i + 12] + 1)) + "\n")
        f.write(
            f"*MATERIAL,NAME=PLA\n*ELASTIC\n{p.PLA_E_MPA},{p.PLA_NU}\n*DENSITY\n{p.PLA_G_CM3}E-9\n"
        )
        f.write(
            "*SOLID SECTION,ELSET=ALLE,MATERIAL=PLA\n*BOUNDARY\nBLOCK,1,3\n*STEP\n*STATIC\n*CLOAD\n"
        )
        for group in groups:
            for node in group:
                f.write(f"{node + 1},3,{FORCE / len(groups) / len(group):.11f}\n")
        f.write(
            "*NODE FILE\nU\n*EL FILE\nS\n*END STEP\n*STEP\n*FREQUENCY\n3\n*END STEP\n"
        )
    return {"fixed_nodes": len(fixed), "load_nodes_per_bore": list(map(len, groups))}


def results(work: Path, n: int):
    # Only the first two fields are static; subsequent DISP fields are eigenvectors.
    disp, stress = np.full((n, 3), np.nan), np.full((n, 6), np.nan)
    target = None
    with (work / "job.frd").open(encoding="ascii") as stream:
        for line in stream:
            if line.startswith(" -4  DISP"):
                target = disp
            elif line.startswith(" -4  STRESS"):
                target = stress
            elif line.startswith(" -3"):
                if target is stress:
                    break
                target = None
            elif target is not None and line.startswith(" -1"):
                target[int(line[3:13]) - 1] = [
                    float(line[i : i + 12])
                    for i in range(13, 13 + 12 * target.shape[1], 12)
                ]
    assert np.isfinite(disp).all() and np.isfinite(stress).all()
    x, y, z, xy, yz, zx = stress.T
    vm = np.sqrt(
        ((x - y) ** 2 + (y - z) ** 2 + (z - x) ** 2) / 2 + 3 * (xy**2 + yz**2 + zx**2)
    )
    data = (work / "job.dat").read_text(encoding="ascii")
    rows = [
        line.split()
        for line in data.splitlines()
        if re.match(r"^\s+[123]\s+[-+.\d]+E[+-]", line)
    ]
    modes = [float(row[3]) for row in rows[:3]]
    assert [row[0] for row in rows[:3]] == ["1", "2", "3"] and min(modes) > 0, data[
        :900
    ]
    return disp, vm, modes


def heatmap(xyz, tet, disp, vm):
    pv.OFF_SCREEN = True
    factor = 3.0 / np.linalg.norm(disp, axis=1).max()
    peak = vm.argmax()
    grid = pv.from_meshio(
        meshio.Mesh(xyz + disp * factor, [("tetra10", tet)], point_data={"vM": vm})
    )
    plot = pv.Plotter(window_size=[1280, 960], lighting="light kit")
    plot.renderer.set_background("#f5f7fa")
    plot.add_mesh(
        grid,
        scalars="vM",
        cmap="turbo",
        show_edges=False,
        lighting=True,
        scalar_bar_args={
            "title": "Nodal von Mises  /  MPa",
            "color": "#142942",
            "fmt": "%.2f",
            "width": 0.55,
            "height": 0.085,
            "position_x": 0.22,
            "position_y": 0.04,
            "title_font_size": 23,
            "label_font_size": 19,
            "n_labels": 6,
        },
    )
    plot.add_text(
        "X carriage    /    Static load: -10 N along Z",
        position=(36, 899),
        font_size=19,
        color="#142942",
    )
    plot.add_text(
        f"PLA+    |    C3D10    |    displacement x{factor:.1f}    |    max {np.linalg.norm(disp, axis=1).max():.4f} mm",
        position=(36, 858),
        font_size=13,
        color="#425875",
    )
    plot.add_point_labels(
        grid.points[[peak]],
        [f"Peak {vm[peak]:.3f} MPa"],
        text_color="white",
        point_color="#ff2040",
        point_size=16,
        shape_color="#132644",
        shape_opacity=0.95,
        font_size=22,
        always_visible=True,
        margin=8,
    )
    plot.add_text(
        "Peak XYZ / mm: " + "   ".join(f"{v:.2f}" for v in xyz[peak]),
        position=(36, 819),
        font_size=12,
        color="#425875",
    )
    plot.renderer.view_vector((1, 0.7, 0.85), viewup=(0, 0, 1))
    plot.renderer.enable_parallel_projection()
    plot.camera.zoom(0.86)
    plot.show(screenshot=str(OUT / "fea_heatmap.png"))


def solve(which: str, size: float):
    step = (
        p.LEGACY / "parts/X-Carriage.step"
        if which == "reference"
        else OUT / "XCarriage_Alt.step"
    )
    xyz, tet = mesh(step, size)
    with TemporaryDirectory(dir=OUT) as d:
        work = Path(d)
        info = deck(work / "job.inp", xyz, tet)
        proc = subprocess.run(
            [CCX, "job"],
            cwd=work,
            env={**os.environ, "OMP_NUM_THREADS": "4"},
            capture_output=True,
            text=True,
            timeout=240,
        )
        if proc.returncode or "Job finished" not in proc.stdout:
            raise RuntimeError(proc.stdout[-2000:] + proc.stderr[-800:])
        disp, vm, modes = results(work, len(xyz))
    report = {
        **info,
        "max_edge_setting_mm": size,
        "nodes": len(xyz),
        "C3D10": len(tet),
        "max_u_mm": float(np.linalg.norm(disp, axis=1).max()),
        "peak_vm_MPa": float(vm.max()),
        "p99_vm_MPa": float(np.percentile(vm, 99)),
        "peak_xyz_mm": xyz[vm.argmax()].tolist(),
        "modes_Hz": modes,
    }
    print(which, report, flush=True)
    suffix = "coarse" if size == 3.6 else "fea"
    (OUT / f"{which}_{suffix}.json").write_text(
        json.dumps(report, indent=2), encoding="utf-8"
    )
    if which == "alt" and suffix == "fea":
        heatmap(xyz, tet, disp, vm)


if __name__ == "__main__":
    for choice in sys.argv[1:2] or ["reference", "alt"]:
        for edge in [float(sys.argv[2])] if len(sys.argv) > 2 else [3.6, 2.9]:
            solve(choice, edge)
