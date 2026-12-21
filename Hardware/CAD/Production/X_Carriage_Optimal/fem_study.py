"""Run with the build123d interpreter: python -B fem_study.py.

Coordinate conversion uses the installed assembly, not the print-bed axes.
Gmsh runs in an isolated uv environment. FreeCADCmd checks each STEP and runs
its bundled CalculiX on each deck. Units: N, mm, MPa, tonne, s.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PARTS = ("Bridge", "Yoke", "Rack")
E, NU, DENSITY, YIELD = 3000.0, 0.35, 1240.0, 35.0
SIZES = {"Bridge": (3.2, 2.25), "Yoke": (2.1, 1.45), "Rack": (1.35, 0.95)}
NORMAL_N = 40.0  # Sensitivity case, not a measured belt spring rate.


def prepare():
    sys.path.insert(0, str(ROOT.parents[3]))
    from build123d import import_step

    from Hardware.CAD.Production.X_Carriage_Optimal import model as m

    assembly = import_step(m.ASM)
    shapes = {s.label: s for s in assembly.children}
    data: dict[str, object] = {
        name: {
            "origin": list(shapes[name].bounding_box().min),
            "size": list(shapes[name].bounding_box().size),
            "volume": shapes[name].volume,
            "inverted": name in m.INVERT,
        }
        for name in PARTS
    }
    block = shapes["MGN12H"].bounding_box()
    data.update(
        face=m.WORLD[0],
        block_z=[block.min.Z, block.max.Z],
        block_y=[block.min.Y, block.max.Y],
        yoke_face=m.WORLD[0] + m.WEB_T,
        yoke_top=m.WORLD[2] + m.MAST_TOP,
        pad_half=m.PAD_HALF,
        pad_corner=m.PAD_CORNER,
        spindle=[m.WORLD[0] + m.Y, m.WORLD[1]],
        radius=m.SEAT / 2,
        race=m.WORLD[2] + m.RACE,
        motor_z=m.WORLD[2] + m.MOUNT,
        motor=[m.WORLD[0] + m.MOTOR_Y, m.WORLD[1] - m.MX],
        motor_angle=m.MESH_ANGLE,
        tongue=m.WORLD[2] + m.BACK_Z,
        belt=m.WORLD[0] + m.BELT_Y,
        half_width=m.BELT_HALF,
        land=m.WORLD[2] + m.BACK_Z - m.BACK + m.SQUEEZE,
        tooth_depth=m.TOOTH + m.ROOT_CLEAR,
        clamp_posts=[[m.WORLD[0] + y, m.WORLD[1] - x] for x, y in m.RACK_HOLES],
        insert_base=m.WORLD[2] + m.RACK_TOP - m.INSERT,
        pilot=m.PILOT,
        pitch=m.PITCH,
        half_length=m.LOCK_HALF,
        squeeze=m.SQUEEZE,
    )
    with tempfile.TemporaryDirectory(prefix="carriage-") as tmp:
        Path(tmp, "geometry.json").write_text(json.dumps(data))
        subprocess.run(
            [
                "uv",
                "run",
                "--no-project",
                "--python",
                "3.12",
                "--with",
                "gmsh",
                "--with",
                "matplotlib",
                "--with",
                "numpy",
                "python",
                __file__,
                "--solve",
            ],
            cwd=tmp,
            check=True,
        )


if __name__ == "__main__" and "--solve" not in sys.argv:
    prepare()
    sys.exit()

import gmsh
import numpy as np


def mesh_step(name, size, geo):
    gmsh.initialize()
    try:
        gmsh.option.setNumber("General.Terminal", 0)
        gmsh.model.add(name)
        ((dim, tag),) = gmsh.model.occ.importShapes(
            str(ROOT / "parts" / f"{name}.step")
        )
        gmsh.model.occ.synchronize()
        assert dim == 3 and abs(gmsh.model.occ.getMass(dim, tag) - geo["volume"]) < 0.01
        for key, value in {
            "MeshSizeMax": size,
            "MeshSizeMin": 0.4 * size,
            "MeshSizeFromCurvature": 14,
            "MeshSizeExtendFromBoundary": 0,
            "SecondOrderLinear": 1,
            "ElementOrder": 2,
        }.items():
            gmsh.option.setNumber("Mesh." + key, value)
        mesh = gmsh.model.mesh
        mesh.generate(3)
        ids, coords, _ = mesh.getNodes()
        assert np.array_equal(np.sort(ids), np.arange(1, len(ids) + 1))
        xyz = np.asarray(coords).reshape(-1, 3)[np.argsort(ids)][:, [1, 0, 2]]
        xyz *= [-1, -1, -1] if geo["inverted"] else [1, -1, 1]
        # The bed file starts at zero. Use exact CAD bounds for reversed axes:
        # a faceted mesh need not contain a node at a curved extremum.
        xyz += np.array(geo["origin"]) + np.array(geo["size"]) * (
            [1, 1, 1] if geo["inverted"] else [0, 1, 0]
        )
        assert np.allclose(np.ptp(xyz, axis=0), geo["size"], atol=0.08)
        cells = np.asarray(mesh.getElementsByType(11)[1], dtype=int).reshape(-1, 10) - 1
        cells[:, [8, 9]] = cells[:, [9, 8]]
        triangles = (
            np.asarray(mesh.getElementsByType(9)[1], dtype=int).reshape(-1, 6) - 1
        )
        volume = np.linalg.det(xyz[cells[:, 1:4]] - xyz[cells[:, :1]]) / 6
        assert volume.min() > 0 and abs(volume.sum() / geo["volume"] - 1) < 0.015
        return xyz, cells, triangles, float(volume.sum())
    finally:
        gmsh.finalize()


def quadratic(weights):
    a, b, c = weights.T
    return np.column_stack(
        (
            a * (2 * a - 1),
            b * (2 * b - 1),
            c * (2 * c - 1),
            4 * a * b,
            4 * b * c,
            4 * c * a,
        )
    )


def belt_weights(vertices, g, side):
    # Clip the quadratic faces to the actual 6 mm belt and away from the
    # centre split. Integrate the shape functions exactly on each subtriangle.
    weights = np.zeros(6)
    polygon = list(np.eye(3))
    if not side:
        side = np.sign(vertices[:, 1].mean() - g["spindle"][1])
    for distance in (
        g["half_width"] - vertices[:, 0] + g["belt"],
        g["half_width"] + vertices[:, 0] - g["belt"],
        (vertices[:, 1] - g["spindle"][1]) * side - g["pitch"],
    ):
        previous, polygon = polygon, []
        for i, b in enumerate(previous):
            a = previous[i - 1]
            u, v = a @ distance, b @ distance
            if (u < 0) != (v < 0):
                polygon.append(a + (b - a) * u / (u - v))
            if v >= 0:
                polygon.append(b)
    for i in range(2, len(polygon)):
        p = np.array([polygon[0], polygon[i - 1], polygon[i]])
        a, b, c = p @ vertices
        area = np.linalg.norm(np.cross(b - a, c - a)) / 2
        weights += area * quadratic((p + p[[1, 2, 0]]) / 2).mean(axis=0)
    return weights


def belt_traction(xyz, faces, g, side, loads, pair):
    w = np.array([belt_weights(v, g, side) for v in xyz[faces[:, :3]]])
    area = w.sum()
    assert area > 0
    w /= area
    centroid = (xyz[faces] * w[:, :, None]).sum(axis=(0, 1))
    assert abs(centroid[0] - g["belt"]) < 1e-5
    for load, force in zip(loads, pair, strict=True):
        np.add.at(load, faces, w[:, :, None] * force)
    return {
        "area_mm2": float(area),
        "centroid_mm": centroid.tolist(),
        "force_N_by_step": pair,
    }


def rack_conditions(xyz, tri, verts, g):
    fixed = np.zeros(len(xyz), dtype=bool)
    for post in g["clamp_posts"]:
        radius = np.linalg.norm(xyz[:, :2] - post, axis=1)
        # Midside nodes of the linearised bore lie on chords, not the circle.
        on_bore = np.isclose(radius[tri[:, :3]], g["pilot"] / 2).all(axis=1)
        fixed[tri[on_bore]] = True
    fixed &= xyz[:, 2] >= g["insert_base"]
    loads = np.zeros((3, len(xyz), 3))
    patches = {}
    a, b, c = verts.transpose(1, 0, 2)
    normal = np.cross(b - a, c - a)
    z = verts[:, :, 2]
    # Both ends are preloaded. Apply each shear sense on the seven active
    # flanks, with its separating component, then both simultaneously.
    land = np.isclose(z, g["land"]).all(axis=1)
    flank = (
        (z.max(axis=1) <= g["land"] + 1e-5)
        & (z.min(axis=1) >= g["land"] - g["tooth_depth"] - 1e-5)
        & (abs(normal[:, 0]) < 1e-7)
        & (abs(normal[:, 1]) > 1e-6)
        & (abs(normal[:, 2]) > 1e-6)
    )
    for side, label in ((0, "backing"), (1, "+Y flanks"), (-1, "-Y flanks")):
        if side:
            selected = (
                flank
                & ((verts[:, :, 1].mean(axis=1) - g["spindle"][1]) * side > g["pitch"])
                & (normal[:, 1] * normal[:, 2] * side < 0)
            )
            separating = 40 * abs(normal[selected, 2] / normal[selected, 1]).mean()
            force = [0, 40 * side, -separating]
            pair = [force if sense in (side, 0) else [0, 0, 0] for sense in (1, -1, 0)]
        else:
            selected = land
            pair = [[0, 0, -NORMAL_N]] * 3
        patches[label] = belt_traction(xyz, tri[selected], g, side, loads, pair)
    return fixed, loads, tri[land], patches


def closure(xyz, lands, disp, g):
    # Interpolate the same physical points on both edges and the centre of
    # every land (including split end lands) on the same mesh.
    corners = xyz[lands[:, :3], :2]
    basis = np.concatenate((corners, np.ones((*corners.shape[:2], 1))), axis=2)
    inverse = np.linalg.inv(basis)
    rows = []
    for offset in range(-g["half_length"], g["half_length"] + 1, int(g["pitch"])):
        if not offset:
            continue
        row = []
        for dx in (-g["half_width"], 0, g["half_width"]):
            point = [g["belt"] + dx, g["spindle"][1] + offset, 1]
            w = point @ inverse
            match = np.flatnonzero(w.min(axis=1) >= -1e-6)[0]
            row.append(
                float((quadratic(w[match : match + 1]) @ disp[lands[match], 2])[0])
            )
        rows.append(row)
    compression = g["squeeze"] + np.array(rows)
    assert compression.min() > 0
    return {
        "land_samples": len(rows),
        "min_remaining_squeeze_um": float(1000 * compression.min()),
        "max_edge_difference_um": float(
            1000 * abs(compression[:, 0] - compression[:, -1]).max()
        ),
        "max_cross_width_range_um": float(1000 * np.ptp(compression, axis=1).max()),
    }


def conditions(name, xyz, tri, g):
    # A constant traction on a straight-sided quadratic triangle has exactly
    # zero corner force and one third of the resultant at each midside node.
    verts = xyz[tri[:, :3]]
    a, b, c = verts.transpose(1, 0, 2)
    areas = np.linalg.norm(np.cross(b - a, c - a), axis=1) / 2
    z = verts[:, :, 2]
    x, _, height = xyz.T
    patches = {}

    def apply(label, selected, pair):
        mids = tri[selected, 3:]
        area = areas[selected]
        assert area.size and area.min() > 0
        weight = area / (3 * area.sum())
        patches[label] = {
            "area_mm2": float(area.sum()),
            "centroid_mm": np.average(
                verts[selected].mean(axis=1), axis=0, weights=area
            ).tolist(),
            "force_N_by_step": pair,
        }
        for step, force in enumerate(pair):
            np.add.at(loads[step], mids, weight[:, None, None] * force)

    if name == "Rack":
        fixed, loads, seat, patches = rack_conditions(xyz, tri, verts, g)
    elif name == "Bridge":
        loads = np.zeros((2, len(xyz), 3))
        fixed = (
            np.isclose(x, g["face"])
            & (height >= g["block_z"][0])
            & (height <= g["block_z"][1])
            & (xyz[:, 1] >= g["block_y"][0])
            & (xyz[:, 1] <= g["block_y"][1])
        )
        apply("6804 shoulder", np.isclose(z, g["race"]).all(axis=1), [[0, 0, -15]] * 2)
        distance = np.linalg.norm(verts[:, :, :2] - g["spindle"], axis=2)
        bore = np.isclose(distance, g["radius"]).all(axis=1) & (
            np.ptp(z, axis=1) > 1e-5
        )
        apply("6804 cylindrical seat", bore, [[0, 10, 0], [0, -10, 0]])
        angle = np.deg2rad(g["motor_angle"])
        co, si = np.cos(angle), np.sin(angle)
        local = (verts.mean(axis=1)[:, :2] - g["motor"]) @ [[co, -si], [si, co]]
        flange = np.isclose(z, g["motor_z"]).all(axis=1) & (np.abs(local) <= 14).all(
            axis=1
        )
        apply("NEMA 11 flange", flange, [[0, 0, -3]] * 2)
        seat = np.unique(tri[bore])
    else:
        # Only the actual contact patch reacts load: the rounded upper
        # corners of the Bridge leave the tips of the wider leg unsupported.
        r = g["pad_corner"]
        u = np.maximum(0, np.abs(xyz[:, 1] - g["spindle"][1]) - g["pad_half"] + r)
        v = np.maximum(0, height - g["yoke_top"] + r)
        fixed = np.isclose(x, g["yoke_face"]) & (u * u + v * v <= r * r)
        loads = np.zeros((3, len(xyz), 3))
        tongue = np.isclose(z, g["tongue"]).all(axis=1)
        for side, label in ((1, "+Y tongue"), (-1, "-Y tongue")):
            pair = [
                [0, 40 * side, 0] if direction in (side, 0) else [0, 0, 0]
                for direction in (1, -1, 0)
            ]
            patch = belt_traction(xyz, tri[tongue], g, side, loads, pair)
            assert (
                abs(
                    patch["area_mm2"]
                    - 2 * g["half_width"] * (g["half_length"] - g["pitch"])
                )
                < 1e-5
            )
            patches[label] = patch
        seat = None
    assert fixed.sum() > 12 and not loads[:, fixed].any()
    return fixed, loads, seat, patches


def solve(name, xyz, cells, fixed, loads, volume):
    with open("job.inp", "w") as deck:
        deck.write("*HEADING\n" + name + " PLA\n*NODE,NSET=NALL\n")
        deck.writelines(
            f"{i},{x:.10f},{y:.10f},{z:.10f}\n" for i, (x, y, z) in enumerate(xyz, 1)
        )
        deck.write("*ELEMENT,TYPE=C3D10,ELSET=BODY\n")
        deck.writelines(
            f"{i}," + ",".join(map(str, nodes)) + "\n"
            for i, nodes in enumerate(cells + 1, 1)
        )
        deck.write("*NSET,NSET=BASE\n")
        deck.writelines(f"{node}\n" for node in np.flatnonzero(fixed) + 1)
        deck.write(
            f"*MATERIAL,NAME=PLA\n*ELASTIC\n{E},{NU}\n*DENSITY\n{DENSITY * 1e-12}\n"
            "*SOLID SECTION,ELSET=BODY,MATERIAL=PLA\n*BOUNDARY\nBASE,1,3\n"
        )
        for load in loads:
            deck.write("*STEP\n*STATIC\n*CLOAD,OP=NEW\n")
            deck.writelines(
                f"{node + 1},{dof + 1},{load[node, dof]:.11e}\n"
                for node, dof in zip(*load.nonzero(), strict=True)
            )
            deck.write(
                "*NODE FILE\nU,RF\n*EL FILE\nS\n*EL PRINT,ELSET=BODY\nS\n*END STEP\n"
            )
    cmd = shutil.which("freecadcmd.exe") or str(
        Path.home() / "Tools/FreeCAD/bin/freecadcmd.exe"
    )
    step = ROOT / "parts" / f"{name}.step"
    code = (
        "import FreeCAD as App,Part,subprocess,os; doc=App.newDocument(); "
        f"shape=Part.read({str(step)!r}); doc.recompute(); shape.check(True); "
        f"assert shape.isValid() and len(shape.Solids)==1 and abs(shape.Volume-{volume})<.01; "
        "ccx=os.path.join(App.getHomePath(),'bin','ccx.exe'); "
        f"subprocess.run([ccx,'job'],cwd={os.getcwd()!r},check=True,stdout=open('ccx.log','w'),stderr=subprocess.STDOUT)"
    )
    for path in ("job.frd", "job.dat", "ccx.log"):
        Path(path).unlink(missing_ok=True)
    subprocess.run(
        [cmd, "-c", code], check=True, env={**os.environ, "OMP_NUM_THREADS": "4"}
    )
    log = Path("ccx.log").read_text()
    if "Job finished" not in log or "*ERROR" in log:
        raise RuntimeError(log[-1600:])
    return next(line.strip() for line in log.splitlines() if "CalculiX Version" in line)


def von_mises(stress):
    xx, yy, zz, xy, xz, yz = stress.T
    return np.sqrt(
        ((xx - yy) ** 2 + (yy - zz) ** 2 + (zz - xx) ** 2) / 2
        + 3 * (xy**2 + xz**2 + yz**2)
    )


def results(xyz, cells, fixed, loads, seat, name, g):
    # FRD extrapolated nodal fields for plotting; retain raw integration point
    # stress as well so node averaging cannot hide a critical element.
    fields = {"DISP": [], "STRESS": [], "FORC": []}
    with open("job.frd") as frd:
        for line in frd:
            if not line.startswith(" -4") or (key := line.split()[1]) not in fields:
                continue
            n = 6 if key == "STRESS" else 3
            field = np.full((len(xyz), n), np.nan)
            for row in frd:
                if row.startswith(" -3"):
                    break
                if row.startswith(" -1"):
                    field[int(row[3:13]) - 1] = [
                        float(row[i : i + 12]) for i in range(13, 13 + n * 12, 12)
                    ]
            assert np.isfinite(field).all()
            fields[key].append(field)
    summary, plots = [], []
    with open("job.dat") as dat:
        for i, (disp, stress, rf, load) in enumerate(
            zip(*fields.values(), loads, strict=True)
        ):
            for line in dat:
                if "stresses" in line:
                    break
            dat.readline()
            points = np.loadtxt(dat, max_rows=4 * len(cells))
            vm_ip = von_mises(points[:, 2:8])
            ip = int(vm_ip.argmax())
            vm = von_mises(stress)
            mag = np.linalg.norm(disp, axis=1)
            reaction = rf[fixed].sum(axis=0)
            assert np.allclose(reaction, -load.sum(axis=0), atol=0.002), reaction
            peak = max(float(vm.max()), float(vm_ip[ip]))
            report = {
                "direction": ["+Y", "-Y", "both ends"][i],
                "reaction_N": reaction.tolist(),
                "peak_integration_MPa": float(vm_ip[ip]),
                "peak_nodal_MPa": float(vm.max()),
                "peak_element_centroid_mm": xyz[cells[int(points[ip, 0]) - 1, :4]]
                .mean(axis=0)
                .tolist(),
                "peak_node_mm": xyz[vm.argmax()].tolist(),
                "peak_von_mises_MPa": peak,
                "max_displacement_mm": float(mag.max()),
                "max_displacement_um": float(mag.max() * 1000),
                "max_displacement_at_mm": xyz[mag.argmax()].tolist(),
                "safety_factor": YIELD / peak,
            }
            if name == "Rack":
                report.update(closure(xyz, seat, disp, g))
                forces = rf[fixed, 2]
                outer = xyz[fixed, 0] < g["belt"]
                report["outboard_inboard_N"] = [
                    float(forces[mask].sum()) for mask in (outer, ~outer)
                ]
                report["applied_roll_Nmm"] = float((xyz[:, 0] - g["belt"]) @ load[:, 2])
                assert abs(report["applied_roll_Nmm"]) < 1e-5
                assert min(report["outboard_inboard_N"]) > 0
            elif seat is not None:
                # Least-squares rigid small rotation u = t + omega cross r.
                r = xyz[seat] - xyz[seat].mean(axis=0)
                inertia = np.eye(3) * (r * r).sum() - r.T @ r
                rotation = np.linalg.solve(inertia, np.cross(r, disp[seat]).sum(axis=0))
                report["spindle_tilt_mrad"] = float(np.linalg.norm(rotation[:2]) * 1000)
            summary.append(report)
            plots.append((vm, mag * 1000))
    return summary, plots


def run():
    g = json.loads(Path("geometry.json").read_text())
    output = {
        "material": {
            "E_MPa": E,
            "nu": NU,
            "density_kg_m3": DENSITY,
            "yield_MPa": YIELD,
        },
        "frame": "Installed X outward, Y travel, Z up; cases +Y then -Y, plus simultaneous opposed ends on Yoke and Rack.",
        "method": "Linear static, solid isotropic PLA, straight-sided C3D10. Larger of nodal extrapolated and integration-point maxima controls SF. Sharp edges and ideal fixed supports may give nonconvergent local peaks.",
        "constraints": "Fixed Bridge rear face within MGN12H height, Yoke leg within rounded Bridge contact, Rack pilots over insert engagement. No joint slip, fastener preload, layer anisotropy, creep or added gravity.",
        "rack_load": f"{NORMAL_N} N total normal reaction on 6 mm lands plus 40 N travel per active end and its flank-normal separating component. Rigid inserts and tongue reference. Prescribed tractions do not predict actual belt pressure.",
        "tilt": "Best-fit small rigid rotation of cylindrical seat nodes, excluding spin.",
        "PETG": "At equal Poisson ratio and applied forces: displacement and tilt scale by 3000/E_PETG_MPa; stress unchanged, SF scales by yield_PETG_MPa/35. Use printed coupon properties.",
    }
    path = ROOT / "fem_study.json"
    baseline = json.loads(path.read_text())
    output["reinforced"] = baseline.get("reinforced", baseline["stiffened"])
    current = {}
    for name in PARTS:
        key = "baseline_" + name.lower()
        if key in baseline:
            output[key] = baseline[key]

        def evaluate(size, name=name):
            xyz, cells, tri, volume = mesh_step(name, size, g[name])
            fixed, loads, seat, patches = conditions(name, xyz, tri, g)
            print(name, size, len(xyz), len(cells), patches, flush=True)
            output["solver"] = solve(name, xyz, cells, fixed, loads, g[name]["volume"])
            cases, plots = results(xyz, cells, fixed, loads, seat, name, g)
            print(cases, flush=True)
            return (
                {
                    "mesh_size_mm": size,
                    "nodes": len(xyz),
                    "elements": len(cells),
                    "fixed_nodes": int(fixed.sum()),
                    "mesh_volume_mm3": volume,
                    "step_volume_mm3": g[name]["volume"],
                    "patches": patches,
                    "cases": cases,
                },
                xyz,
                tri,
                plots,
            )

        coarse_size, fine_size = SIZES[name]
        coarse = evaluate(coarse_size)[0]
        fine, xyz, tri, plots = evaluate(fine_size)
        current[name] = summarize(coarse, fine)
        plot(name, xyz, tri, plots, current[name])
    output["stiffened"] = current
    path.write_text(json.dumps(output, indent=2, allow_nan=False) + "\n")
    for name, result in current.items():
        assert not result["flags"], (name, result["flags"])


def summarize(coarse, fine):
    fine["coarse"] = coarse
    for key in ("peak_von_mises_MPa", "max_displacement_mm"):
        value = max(c[key] for c in fine["cases"])
        fine[key] = value
        fine[key + "_change_pct"] = 100 * (
            value / max(c[key] for c in coarse["cases"]) - 1
        )
    fine["safety_factor"] = YIELD / fine["peak_von_mises_MPa"]
    fine["max_displacement_um"] = fine["max_displacement_mm"] * 1000
    fine["flags"] = []
    if (
        min(fine["safety_factor"], *(case["safety_factor"] for case in coarse["cases"]))
        < 4
    ):
        fine["flags"].append("Safety factor below 4.0")
    if (
        max(
            fine["max_displacement_mm"],
            *(case["max_displacement_mm"] for case in coarse["cases"]),
        )
        >= 0.08
    ):
        fine["flags"].append("Displacement ≥ 0.08 mm")
    return fine


def plot(name, xyz, tri, plots, fine):
    import matplotlib as mpl

    mpl.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.cm import ScalarMappable
    from matplotlib.collections import PolyCollection
    from matplotlib.colors import PowerNorm

    # Split each quadratic surface triangle at its midsides for display.
    faces = tri[:, [[0, 3, 5], [3, 1, 4], [5, 4, 2], [3, 4, 5]]].reshape(-1, 3)
    view = np.array([1.0, 0.55, 0.76] if name != "Yoke" else [1.0, -0.75, -0.8])
    view /= np.linalg.norm(view)
    right = np.cross([0, 0, 1], view)
    right /= np.linalg.norm(right)
    proj = xyz @ np.stack([right, np.cross(view, right), view]).T
    faces = faces[proj[faces, 2].mean(axis=1).argsort()]
    vertices = proj[faces, :2]
    fig = plt.figure(figsize=(13, 6.7), facecolor="white")
    ink = "#152f40"

    def text(x, y, s, size, bold=False, color=ink):
        fig.text(
            x, y, s, fontsize=size, weight="bold" if bold else "normal", color=color
        )

    text(0.04, 0.92, f"{name}   /   static response", 21, True)
    text(
        0.04,
        0.867,
        "PLA    ·    3.0 GPa    /    35 MPa yield    ·    "
        + f"{len(xyz):,} nodes    /    {fine['elements']:,} C3D10 elements",
        11,
    )
    text(
        0.65,
        0.925,
        f"Safety factor    {fine['safety_factor']:.2f}     /     target ≥ 4.0",
        14,
        True,
    )
    text(
        0.65,
        0.868,
        "   /   ".join(fine["flags"]) or "Within both screening limits",
        11,
        True,
        "#ae3a17" if fine["flags"] else "#096e6a",
    )
    for j, (label, unit, cmap) in enumerate(
        [
            ("von Mises stress", "MPa", "inferno"),
            ("Displacement magnitude", "µm", "viridis"),
        ]
    ):
        i = int(np.argmax([p[j].max() for p in plots]))
        field = plots[i][j]
        case = fine["cases"][i]
        left = 0.04 + 0.485 * j
        text(left, 0.775, label + "   /   " + case["direction"], 14, True)
        text(
            left,
            0.729,
            f"Nodal max   {field.max():.3f} {unit}"
            + (
                f"     ·     Gauss max   {case['peak_integration_MPa']:.3f} MPa"
                if not j
                else "     ·     Limit   < 80 µm"
            ),
            11,
        )
        ax = fig.add_axes((left, 0.21, 0.43, 0.49))
        ax.set_aspect("equal")
        ax.set_axis_off()
        norm = PowerNorm(0.55 if not j else 1, vmin=0, vmax=field.max())
        colors = mpl.colormaps[cmap](norm(field[faces].mean(axis=1)))
        ax.add_collection(
            PolyCollection(
                vertices, facecolors=colors, edgecolors="face", linewidths=0.28
            )
        )
        ax.autoscale_view()
        ax.margins(0.025)
        cb = fig.add_axes((left + 0.01, 0.153, 0.405, 0.022))
        fig.colorbar(
            ScalarMappable(norm, cmap),
            cax=cb,
            orientation="horizontal",
            ticks=np.linspace(0, field.max(), 6),
            format="%.2f",
        )
    text(
        0.04,
        0.035,
        "Undeformed geometry   /   independent governing nodal cases   /   "
        + ("square-root-like stress scale   ·   linear displacement scale"),
        10,
    )
    stem = "clamp" if name == "Rack" else name.lower()
    fig.savefig(ROOT / "renders" / f"fem_{stem}.png", dpi=135)
    plt.close(fig)


if __name__ == "__main__":
    run()
