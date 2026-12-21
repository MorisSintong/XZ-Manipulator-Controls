"""Rebuild the locked 36:36 comparison from repository inputs; run with build123d Python."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import os
import re
import shutil
import subprocess
import tempfile
from itertools import combinations, product
from pathlib import Path
from typing import Any

import build123d as b
import gmsh
import numpy as np
from OCP.OCP.gp import gp_Trsf

OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[3]
CAD = ROOT / "Hardware/CAD"
BASE = CAD / "Archive/Baseline"
FRAME = CAD / "Production/Frame"
HEAD = CAD / "Production/X_Carriage_Optimal/variants/ratio_1_to_1"
FW = ROOT / "MotorControls/MotionFirmware/Apps/xz_firmware/Inc"
AUDIT = json.loads((FRAME / "baseline_audit.json").read_text())
FC = Path.home() / "Tools/FreeCAD/bin/freecadcmd.exe"
PRIOR = (
    "ZGantry",
    "Z-StepperMount",
    "ZaxisTopMount",
    "X-StepperMount",
    "Encoder-Housing-x",
    "Encoder-Housing-z",
    "X-Carriage",
    "tabs",
)
AFTER = (*PRIOR[:6], "Bridge", "Rack")
EXTRA = (
    "X-Idler-Housing",
    "X-Idler-Slider",
    "Z-Limit",
    "Wheel",
    "Pinion",
    "Keeper",
    "Collet",
)
HEAD_NAMES = ("Bridge", "Rack", "Yoke", *EXTRA[3:])
SADDLE = "Bridge+Yoke"
# Outward face against bed. Prior is a comparison pose, not an assertion about print history.
BED = dict(
    zip(
        (*PRIOR, *EXTRA, *HEAD_NAMES[:3]),
        "-X +Z +Z +Z -X -Z -Y +Z +Y +Y +Y -Z +Z -Z +Z -Z -Z +Z".split(),
        strict=True,
    )
)
MATERIAL = {"E_MPa": 3200, "nu": 0.36, "density_g_cm3": 1.24, "XY_MPa": 50, "Z_MPa": 25}
# Target max element size in mm. Thin sections and small clamps need smaller elements.
SIZES = [
    (3.6, 2.4),
    (4, 2.6),
    (3.8, 2.5),
    (3.4, 2.2),
    (2.9, 1.9),
    (2.9, 1.9),
    (3.5, 2.35),
    (1.35, 0.9),
]


def key(side, name):
    return f"{side}_{name}"


def save(path, data):
    path.write_text(json.dumps(data, indent=2, allow_nan=False) + "\n", encoding="utf8")


def placed(row):
    path = next(
        d / row["file"]
        for d in (BASE, CAD / "COTS", CAD / "COTS/Reference")
        if (d / row["file"]).is_file()
    )
    tr = gp_Trsf()
    tr.SetValues(*np.array(row["matrix"])[:3].ravel())
    shape = b.import_step(path).moved(b.Location(tr))
    box = shape.bounding_box()
    assert np.allclose(
        [list(box.min), list(box.max)], [row["bbox_min"], row["bbox_max"]], atol=0.002
    ), row["file"]
    return shape


def parts():
    prior = {}
    for name in PRIOR:
        items = [placed(r) for r in AUDIT["parts"] if r["file"] == name + ".stp"]
        prior[name] = b.Compound(children=items) if len(items) > 1 else items[0]
    assembly = b.import_step(HEAD / "optimal_xcarriage_asm.step")
    after = {
        n: b.import_step(FRAME / "parts" / f"{n}.step")
        for n in (*PRIOR[:6], *EXTRA[:3])
    }
    for name in HEAD_NAMES:
        (after[name],) = [c for c in assembly.children if c.label == name]
    return prior, after


def physics():
    def parameter(file, name):
        text = (FW / file).read_text()
        return int(re.findall(r"^#define\s+" + name + r"\s+(\d+)", text, re.M)[0])

    board = "xz_board.h"
    accelerations = [
        parameter(board, "XZ_BOARD_" + axis + "_ACCEL_" + units + "2")
        for axis, units in [("X", "MM_S"), ("Z", "MM_S"), ("R", "DEG_S")]
    ]
    leads = [parameter("xz_config.h", f"XZ_{ax}_LEAD_01MM_PER_REV") / 10 for ax in "XZ"]
    assert parameter("xz_config.h", "XZ_R_01DEG_PER_REV") == 3600
    shock = 3
    ax, az, alpha = accelerations
    weight = 9.80665 + shock * az / 1000

    # Steel-equivalent CAD envelopes (not scale weights), rounded upward to 10 g.
    def motor(idx):
        return math.ceil(AUDIT["parts"][idx]["volume_mm3"] * 7.85e-6 * 100) / 100

    mx, mz = motor(14), motor(20)
    mr = (
        math.ceil(
            (28 * 28 * 34 + math.pi * 2.5**2 * 15 + math.pi * 11**2 * 2) * 7.85e-6 * 100
        )
        / 100
    )
    # Common sizing allowances, independent of design side: head fittings, hose and payload;
    # moving saddle hardware; boom profile, guide and end fittings; Z truck/print stack.
    head = mr + 0.25
    carriage = head + 0.20
    boom = 0.60
    moving = carriage + boom + mx + 0.30
    thrust = moving * weight
    return {
        "acceleration_mm_s2_deg_s2": accelerations,
        "leads_mm_rev": leads,
        "shock": shock,
        "motor_kg": {"6627T91": mx, "6627T92": mz, "NEMA11": mr},
        "head_kg": head,
        "carriage_kg": carriage,
        "boom_kg": boom,
        "moving_kg": moving,
        "T8_N": thrust,
        "T8_torque_Nmm": thrust * leads[1] / (2 * math.pi * 0.30),
        "R_torque_Nmm": 0.10 * 0.019**2 * shock * math.radians(alpha) * 1000,
        "X_inertia_N": carriage * shock * ax / 1000,
        "vertical_N_kg": weight,
        "span_N": 30,
        "PCB_kg": 0.010,
        "tug_N": 10,
    }


def geometry(work):
    prior, after = parts()
    for side, group in [("Prior", prior), ("After", after)]:
        for name, obj in group.items():
            assert obj.is_valid and len(obj.solids()) == (2 if name == "tabs" else 1), (
                name
            )
            b.export_step(obj, work / f"{key(side, name)}.step")
    # Perfectly bonded limit, not an extra print or a model of the bolted joint.
    bonded = after["Bridge"].fuse(after["Yoke"])
    assert (
        len(bonded.solids()) == 1
        and abs(bonded.volume - after["Bridge"].volume - after["Yoke"].volume) < 0.02
    )
    b.export_step(bonded, work / f"After_{SADDLE}.step")
    measurement(work, prior, after)


def mesh(path, size):
    gmsh.initialize()
    try:
        gmsh.option.setNumber("General.Terminal", 0)
        gmsh.model.add("test")
        solids = gmsh.model.occ.importShapes(str(path))
        gmsh.model.occ.synchronize()
        volume = sum(gmsh.model.occ.getMass(dim, t) for dim, t in solids if dim == 3)
        for k, v in {
            "General.NumThreads": 1,
            "Mesh.MeshSizeMin": 0.30 * size,
            "Mesh.MeshSizeMax": size,
            "Mesh.MeshSizeFromCurvature": 14,
            "Mesh.MeshSizeExtendFromBoundary": 0,
            "Mesh.SecondOrderLinear": 1,
            "Mesh.ElementOrder": 2,
        }.items():
            gmsh.option.setNumber(k, v)
        m = gmsh.model.mesh
        m.generate(3)
        ids, coords, _ = m.getNodes()
        assert np.array_equal(np.sort(ids), np.arange(1, len(ids) + 1))
        xyz = np.asarray(coords).reshape(-1, 3)[np.argsort(ids)]
        tets = np.asarray(m.getElementsByType(11)[1], dtype=int).reshape(-1, 10) - 1
        tets[:, [8, 9]] = tets[:, [9, 8]]
        faces = np.asarray(m.getElementsByType(9)[1], dtype=int).reshape(-1, 6) - 1
        vol = np.linalg.det(xyz[tets[:, 1:4]] - xyz[tets[:, :1]]) / 6
        assert vol.min() > 0 and abs(vol.sum() / volume - 1) < 0.025, (
            path,
            volume,
            vol.sum(),
            vol.min(),
        )
        return xyz, tets, faces, volume, float(vol.sum())
    finally:
        gmsh.finalize()


def conditions(name, xyz, tri, p):
    """Use the same world fixture/load rules on each pair, following moved interfaces."""
    corners = xyz[tri[:, :3]]
    a, b0, c = corners.transpose(1, 0, 2)
    areas = np.linalg.norm(np.cross(b0 - a, c - a), axis=1) / 2
    x, y, z = corners.mean(axis=1).T
    X, Y, Z = xyz.T
    fixed = np.zeros(len(xyz), dtype=bool)
    loads = np.zeros_like(xyz)
    patches = {}

    def plane(axis, value):
        return (np.abs(corners[:, :, axis] - value) < 0.002).all(axis=1)

    def bore(axis, centers, radius):
        uv = np.delete(corners, axis, axis=2)
        mask = np.zeros(len(tri), dtype=bool)
        for center in centers:
            segment = (
                np.abs(np.linalg.norm(uv - center, axis=2) - radius) < 0.015
            ).all(axis=1)
            assert segment.any(), (name, center, radius)
            mask |= segment
        return mask

    def clamp(mask):
        fixed[tri[mask]] = True

    def patch(label, mask, force, point=None, torque=(0, 0, 0)):
        # Uniform traction on flat quadratic triangles: each midside receives A/3.
        # A weighted force couple transfers the specified moment/remote lever exactly.
        area = areas[mask]
        assert area.size and area.min() > 0, (name, label)
        nodes = tri[mask, 3:].ravel()
        w = np.repeat(area / (3 * area.sum()), 3)
        center = w @ xyz[nodes]
        offsets = xyz[nodes] - center
        moment = np.array(torque, dtype=float)
        if point is not None:
            moment += np.cross(point - center, force)
        inertia = offsets.T @ (w[:, None] * offsets)
        spin = np.linalg.solve(np.eye(3) * np.trace(inertia) - inertia, moment)
        forces = w[:, None] * (force + np.cross(spin, offsets))
        assert np.allclose(forces.sum(axis=0), force) and np.allclose(
            np.cross(offsets, forces).sum(axis=0), moment
        )
        np.add.at(loads, nodes, forces)
        patches[label] = {
            "area_mm2": float(area.sum()),
            "centroid_mm": center.tolist(),
            "force_N": list(force),
            "couple_Nmm": moment.tolist(),
        }

    g = p["vertical_N_kg"]
    ix, thrust, span = p["X_inertia_N"], p["T8_N"], p["span_N"]
    if name == "ZGantry":
        clamp(bore(0, list(product((-13, 13), (27.46, 53.46))), 2))
        # 120 mm boom CG, carriage at audited centre plus 125 mm. Motor on fork.
        elbows = bore(2, [(64, -21.5), (64, 21.5)], 2.4)
        patch("boom", elbows, [0, 0, -p["boom_kg"] * g], [85, 120, 26.46])
        patch("carriage", elbows, [0, -ix, -p["carriage_kg"] * g], [125, 221.73, 26.46])
        patch(
            "X drive",
            bore(0, [(-24.5, h) for h in (29.91, 39.91)], 1.5),
            [0, 0, -p["motor_kg"]["6627T91"] * g],
            [45, -53.2, 26.62],
        )
        nut_radius = 5.15 if plane(2, 13.960157).any() else 5.2
        patch("nut", bore(2, [(61, 0)], nut_radius), [0, 0, thrust])
        reference = thrust
    elif name == "Z-StepperMount":
        clamp(bore(1, [(0, -113.06)], 2))
        reference = thrust + p["motor_kg"]["6627T92"] * 9.80665
        patch(
            "Z flange",
            bore(2, list(product((45.5, 76.5), (-15.5, 15.5))), 2.155),
            [0, 0, -reference],
            [61, 0, -90.56],
            [0, 0, p["T8_torque_Nmm"]],
        )
    elif name == "ZaxisTopMount":
        clamp(bore(2, list(product((-15, 15), repeat=2)), 2.95))
        reference = math.hypot(ix, thrust)
        patch(
            "KFL08",
            bore(2, [(60.95, -18), (60.95, 18)], 2.5),
            [0, ix, -thrust],
            [60.95, 0, 162],
        )
    elif name == "X-StepperMount":
        clamp(bore(0, [(-24.5, h) for h in (29.91, 39.91)], 1.5))
        holes = bore(0, list(product((-68.7, -37.7), (11.12, 42.12))), 2.155)
        weight = p["motor_kg"]["6627T91"] * g
        patch("motor", holes, [0, 0, -weight], [45, -53.2, 26.62])
        patch("pulley", holes, [0, 2 * span, 0], [85, -53.2, 26.62])
        reference = math.hypot(2 * span, weight)
    elif name.startswith("Encoder"):
        axial_x = name.endswith("x")
        axial, u, v, end, seat, axis = (
            (X, Y + 53.2, Z - 26.62, 20.981, 18.481, 0)
            if axial_x
            else (Z, X - 61, Y, -150, -152.2, 2)
        )
        rim = np.maximum(abs(u), abs(v))
        fixed[np.unique(tri)] = True
        fixed &= (abs(axial - end) <= 1.1) & (rim >= 18) & (rim <= 22.5)
        weight = p["PCB_kg"] * g
        force = [-p["tug_N"], 0, -weight] if axial_x else [0, 0, -weight - p["tug_N"]]
        point = [seat, -53.2, 15.62] if axial_x else [50, 0, seat]
        patch(
            "PCB pads",
            plane(axis, seat) & (rim[tri[:, :3]].mean(axis=1) < 12.3),
            force,
            point,
        )
        reference = math.hypot(force[0], force[2])
    elif name in ("X-Carriage", "Bridge", SADDLE, "Yoke"):
        if name == "Yoke":
            clamp(plane(0, 111.6) & (z <= 40.36) & (abs(y - 96.73) < 19.5))
        else:
            fixed = (
                (abs(X - 108) < 0.001)
                & (abs(Y - 96.73) <= 22.7)
                & (abs(Z - 26.46) <= 13.50)
            )
            old = name == "X-Carriage"
            flange = (
                plane(2, 7.964577 if old else 14)
                & (abs(x - (131.72 if old else 130.8)) < 14)
                & (abs(y - (119.41 if old else 61.27)) < 14)
            )
            radius = np.hypot(x - (151.4 if old else 137), y - 96.73)
            race = plane(2, 5.964577 if old else 12) & (
                radius < (10.3 if old else 16.1)
            )
            motor = p["motor_kg"]["NEMA11"]
            patch(
                "NEMA11",
                flange,
                [0, -ix * motor / p["head_kg"], -motor * g],
                torque=[0, 0, p["R_torque_Nmm"]],
            )
            patch(
                "spindle",
                race,
                [0, -ix * (1 - motor / p["head_kg"]), -(p["head_kg"] - motor) * g],
            )
        for sign in (-1, 1):
            if name == "Bridge":
                face = plane(0, 111.6) & (z > 31.46) & (z < 40.36)
            elif name == "X-Carriage":
                face = (
                    plane(2, 42.964577) & (abs(x - 85) < 3.2) & (abs(y - 96.73) < 17.5)
                )
            else:
                face = plane(2, 42.50) & (abs(x - 85) < 3.2)
            patch(f"span {sign}", face & ((y - 96.73) * sign > 2), [0, sign * span, 0])
        reference = 2 * span
    else:
        assert name in ("tabs", "Rack")
        old = name == "tabs"
        centers = (
            list(product((80, 90), (81.726, 111.726)))
            if old
            else list(product((77.5, 92.5), (87.73, 105.73)))
        )
        clamp(bore(2, centers, 1.5 if old else 1.9))
        if not old:
            fixed &= Z >= 40.30
        for sign in (-1, 1):
            face = (
                plane(2, 42.964577)
                if old
                else (
                    (z > 41.09) & (z < 41.93) & (np.ptp(corners[:, :, 2], axis=1) > 0.1)
                )
            )
            patch(
                f"pull {sign}",
                face & (abs(x - 85) < 3) & ((y - 96.73) * sign > 2),
                [0, sign * span, 0],
            )
        reference = 2 * span
    assert fixed.sum() > 6 and not loads[fixed].any(), (
        name,
        fixed.sum(),
        loads[fixed].sum(axis=0),
    )
    return fixed, loads, patches, reference


def run_ccx(folder, path, volume, xyz, tets, fixed, loads, *, nodal_stress=False):
    with (folder / "job.inp").open("w") as deck:
        deck.write("*HEADING\nPLA+ screen\n*NODE,NSET=NALL\n")
        np.savetxt(
            deck,
            np.column_stack((np.arange(1, len(xyz) + 1), xyz)),
            fmt="%i,%.10f,%.10f,%.10f",
        )
        deck.write("*ELEMENT,TYPE=C3D10,ELSET=BODY\n")
        np.savetxt(
            deck,
            np.column_stack((np.arange(1, len(tets) + 1), tets + 1)),
            fmt="%i",
            delimiter=",",
        )
        deck.write("*NSET,NSET=BASE\n")
        np.savetxt(deck, np.flatnonzero(fixed) + 1, fmt="%i")
        deck.write(
            f"*MATERIAL,NAME=PLA\n*ELASTIC\n{MATERIAL['E_MPa']},{MATERIAL['nu']}\n"
            "*SOLID SECTION,ELSET=BODY,MATERIAL=PLA\n*BOUNDARY\nBASE,1,3\n*STEP\n*STATIC\n*CLOAD\n"
        )
        deck.writelines(
            f"{i + 1},{j + 1},{loads[i, j]:.11e}\n"
            for i, j in zip(*loads.nonzero(), strict=True)
        )
        if nodal_stress:
            deck.write("*EL FILE\nS\n")
        deck.write(
            "*NODE PRINT,NSET=NALL\nU\n*NODE PRINT,NSET=BASE\nRF\n*EL PRINT,ELSET=BODY\nS\n*END STEP\n"
        )
    code = (
        "import FreeCAD as App,Part,os,subprocess; doc=App.newDocument(); "
        f"shape=Part.read({str(path)!r}); doc.recompute(); "
        f"assert not shape.isNull() and shape.isValid() and len(shape.Solids)=={2 if path.stem == 'Prior_tabs' else 1} "
        f"and abs(shape.Volume-{volume})<0.1\n"
        "try:\n shape.check(True)\nexcept ValueError as e:\n"
        " if 'BOP check' not in str(e): raise\n print(e)\n"
        "ccx=os.path.join(App.getHomePath(),'bin','ccx.exe'); "
        f"os.chdir({str(folder)!r}); subprocess.run([ccx,'job'],check=True,stdout=open('ccx.log','w'),stderr=subprocess.STDOUT)"
    )
    with (folder / "freecad.log").open("w") as log:
        subprocess.run(
            [str(FC), "-c", code],
            check=True,
            cwd=folder,
            stdout=log,
            stderr=subprocess.STDOUT,
            env={**os.environ, "OMP_NUM_THREADS": "2", "OPENBLAS_NUM_THREADS": "1"},
        )
    log = (folder / "ccx.log").read_text()
    assert "Job finished" in log and "*ERROR" not in log, log[-1200:]
    return next(line.strip() for line in log.splitlines() if "CalculiX Version" in line)


def field(data, heading, n):
    for line in data:
        if heading in line:
            data.readline()
            return np.loadtxt(data, max_rows=n)
    raise ValueError(heading)


def study(path, folder, size):
    folder.mkdir(parents=True, exist_ok=False)
    name = path.stem.split("_", 1)[1]
    xyz, tets, tri, volume, vol_mesh = mesh(path, size)
    fixed, loads, patches, ref = conditions(name, xyz, tri, physics())
    version = run_ccx(folder, path, volume, xyz, tets, fixed, loads)
    with (folder / "job.dat").open() as data:
        u = field(data, "displacements", len(xyz))
        rf = field(data, "forces", int(fixed.sum()))
        ip = field(data, "stresses", len(tets) * 4)
    assert len(ip) == 4 * len(tets) and np.array_equal(
        np.sort(rf[:, 0]), np.flatnonzero(fixed) + 1
    )
    reaction = rf[:, 1:4].sum(axis=0)
    error = reaction + loads.sum(axis=0)
    moment = np.cross(xyz[rf[:, 0].astype(int) - 1], rf[:, 1:4]).sum(axis=0) + np.cross(
        xyz, loads
    ).sum(axis=0)
    assert np.linalg.norm(error) < 0.003 and np.linalg.norm(moment) < 0.3, (
        error,
        moment,
    )
    xx, yy, zz, xy, xz, yz = ip[:, 2:8].T
    vm = np.sqrt(
        ((xx - yy) ** 2 + (yy - zz) ** 2 + (zz - xx) ** 2) / 2
        + 3 * (xy**2 + xz**2 + yz**2)
    )
    umag = np.linalg.norm(u[:, 1:4], axis=1)
    peak = float(vm.max())
    disp = float(umag.max())
    mass = volume * MATERIAL["density_g_cm3"] / 1000
    result = {
        "solver": version,
        "h_mm": size,
        "elements": len(tets),
        "nodes": len(xyz),
        "fixed_nodes": int(fixed.sum()),
        "mesh_volume_mm3": vol_mesh,
        "step_volume_mm3": volume,
        "patches": patches,
        "reference_N": ref,
        "reaction_N": reaction.tolist(),
        "balance_N": error.tolist(),
        "balance_Nmm": moment.tolist(),
        "peak_MPa": peak,
        "P99_MPa": float(np.percentile(vm, 99)),
        "max_mm": disp,
        "max_um": disp * 1000,
        "peak_tet_center_mm": xyz[tets[int(ip[vm.argmax(), 0]) - 1, :4]]
        .mean(axis=0)
        .tolist(),
        "displacement_at_mm": xyz[int(u[umag.argmax(), 0]) - 1].tolist(),
        "stiffness_N_mm": ref / disp,
        "specific_N_mm_g": ref / disp / mass,
        "SF_XY": MATERIAL["XY_MPa"] / peak,
        "SF_Z": MATERIAL["Z_MPa"] / peak,
    }
    save(folder / "result.json", result)
    print(folder.name, len(tets), round(peak, 4), round(disp * 1000, 3), flush=True)
    return result


def jobs(work):
    for i, (old, new) in enumerate(zip(PRIOR, AFTER, strict=True)):
        for tag in [
            key("Prior", old),
            key("After", new),
            *(["After_Yoke", "After_" + SADDLE] if i == 6 else []),
        ]:
            for level, size in zip(("coarse", "fine"), SIZES[i], strict=True):
                yield work / f"{tag}.step", work / f"{tag}_{level}", size


def metrics(obj):
    # Archived NX files include construction curves outside the printable stock.
    solids = obj.solids()
    bb = b.Compound(children=list(solids)).bounding_box()
    return {
        "valid": bool(obj.is_valid),
        "solids": len(solids),
        "volume_mm3": obj.volume,
        "mass_g": obj.volume * MATERIAL["density_g_cm3"] / 1000,
        "bbox_min_mm": list(bb.min),
        "bbox_max_mm": list(bb.max),
        "size_mm": list(bb.size),
        "cg_mm": list(obj.center(b.CenterOf.MASS)),
        "exchange_size_mm": list(obj.bounding_box().size),
    }


def mesh_qa(work, name, obj, prior, height):
    import manifold3d as md
    import trimesh

    bed = BED[name]
    idx = "XYZ".index(bed[1])
    up = np.eye(3)[idx] * (-1 if bed[0] == "+" else 1)
    if prior:
        path = work / f"{name}.stl"
        b.export_stl(obj, path, tolerance=0.05, angular_tolerance=0.1)
    else:
        path = (HEAD if name in HEAD_NAMES else FRAME) / "parts" / f"{name}.stl"
    mesh = trimesh.load_mesh(str(path))
    axis = up if prior else np.array([0.0, 0.0, 1.0])
    h = mesh.vertices @ axis
    assert abs(np.ptp(h) - height) < 0.10, name
    bed_mask = ((h[mesh.faces] - h.min()) < 1e-4).all(axis=1)
    overhang = (mesh.face_normals @ axis < -math.sqrt(0.5) - 1e-5) & ~bed_mask
    raw = md.Mesh(
        vert_properties=np.asarray(mesh.vertices, dtype=np.float32),
        tri_verts=np.asarray(mesh.faces, dtype=np.uint32),
    )
    manifold = md.Manifold(raw)
    assert abs(mesh.volume / obj.volume - 1) < 0.01, name
    return {
        "bed_face": bed,
        "build_axis_world": up.tolist(),
        "print_pose": "assumed" if prior else "released STL",
        "watertight": bool(mesh.is_watertight),
        "consistent_winding": bool(mesh.is_winding_consistent),
        "mesh_volume_mm3": float(mesh.volume),
        "manifold": manifold.status() == md.Error.NoError,
        "manifold_status": str(manifold.status()),
        "triangles": len(mesh.faces),
        "bed_mm2": float(mesh.area_faces[bed_mask].sum()),
        "overhang_mm2": float(mesh.area_faces[overhang].sum()),
        "overhang_pct": float(100 * mesh.area_faces[overhang].sum() / mesh.area),
    }


def overlap(a, b0):
    solids = a.intersect(b0).solids()
    return sum(s.volume for s in solids)


def conflicts(group):
    # Per-occurrence pairs, including the two separate Prior tabs.
    items = [
        (f"{n}:{i}", solid, solid.bounding_box())
        for n, obj in group.items()
        for i, solid in enumerate(obj.solids(), 1)
    ]
    hits: list[dict[str, Any]] = []
    checked = 0
    for (na, a, ba), (nb, b0, bb) in combinations(items, 2):
        checked += 1
        if any(
            a1 <= b2 or b1 <= a2
            for a1, a2, b1, b2 in zip(ba.max, ba.min, bb.max, bb.min, strict=True)
        ):
            continue
        v = overlap(a, b0)
        if v > 0.001:
            hits.append({"a": na, "b": nb, "mm3": v})
    return {
        "pairs": checked,
        "clashes": hits,
        "count": len(hits),
        "total_mm3": sum(r["mm3"] for r in hits),
    }


def measurement(work, prior, after):
    values = {}
    for side, group in [("Prior", prior), ("After", after)]:
        for name, obj in group.items():
            info: dict[str, Any] = metrics(obj)
            round_trip = b.import_step(work / f"{key(side, name)}.step")
            assert (
                round_trip.is_valid
                and len(round_trip.solids()) == info["solids"]
                and math.isclose(round_trip.volume, obj.volume, rel_tol=2e-6)
            )
            idx = "XYZ".index(BED[name][1])
            info.update(mesh_qa(work, name, obj, side == "Prior", info["size_mm"][idx]))
            values[key(side, name)] = info
            print(
                side,
                name,
                round(info["mass_g"], 3),
                info["manifold_status"],
                round(info["overhang_pct"], 3),
                flush=True,
            )
    values["After_" + SADDLE] = metrics(
        b.Compound(children=[after["Bridge"], after["Yoke"]])
    )
    clashes = {"Prior": conflicts(prior), "After": conflicts(after)}
    assert clashes["After"]["pairs"] == 120 and not clashes["After"]["count"]
    save(work / "geometry.json", {"parts": values, "custom_interference": clashes})


FULL = {
    "Prior": BASE / "baseline_full_asm.step",
    "After": CAD / "Wiring_Parts/xz_manipulator_full_optimal.step",
}


def interfaces(work):
    ids = (0, 2, 3, 8, 14, 20, 24, 26)
    before = {i: placed(AUDIT["parts"][i]) for i in ids}
    asm = b.import_step(FULL["After"])
    installed = {
        i: b.Compound(
            children=[c for c in asm.children if c.label.startswith(f"{i:02}-")]
        )
        for i in ids
    }
    assert all(obj.solids() for obj in installed.values())
    # The installed exchange file re-approximates curved surfaces; check both
    # the envelope in situ and the integrated volume to 0.1 mm³.
    assert abs(installed[24].volume - before[24].volume) < 0.1
    for corner in ("min", "max"):
        assert np.allclose(
            list(getattr(installed[24].bounding_box(), corner)),
            list(getattr(before[24].bounding_box(), corner)),
            rtol=0,
            atol=1e-4,
        )
    report = {}
    for side, stock in [("Prior", before), ("After", installed)]:
        checks = {}
        for name, indices in [
            ("Encoder-Housing-z", (2, 20)),
            ("Encoder-Housing-x", (8, 14)),
            ("ZaxisTopMount", (26, 24)),
        ]:
            obj = b.import_step(work / f"{key(side, name)}.step")
            for i in indices:
                checks[name + " / " + AUDIT["parts"][i]["file"]] = overlap(
                    obj, stock[i]
                )
        alignment = {}
        for axis, mag, pcb in [(0, 3, 8), (2, 0, 2)]:
            # The package body is the foremost solid along the sensing axis.
            sensor = max(
                stock[pcb].solids(), key=lambda s: list(s.bounding_box().max)[axis]
            )
            bb = sensor.bounding_box()
            delta = np.array(list(bb.center())) - list(
                stock[mag].bounding_box().center()
            )
            alignment["XZ"[axis // 2]] = {
                "axial_gap_mm": list(stock[mag].bounding_box().min)[axis]
                - list(bb.max)[axis],
                "radial_offset_mm": float(np.linalg.norm(np.delete(delta, axis))),
                "min_distance_mm": stock[mag].distance_to(sensor),
            }
        report[side] = {
            "overlap_mm3": checks,
            "count": sum(v > 0.001 for v in checks.values()),
            "total_mm3": sum(v for v in checks.values() if v > 0.001),
            "encoder": alignment,
            "KFL08_mm3": stock[24].volume,
        }
    save(work / "interfaces.json", report)


def raw_render(path, target, side, full=False):
    direction = "-1,-0.67,-0.48" if full else "-1,1,-0.85"
    args = [
        shutil.which("f3d") or "f3d",
        "--rendering-backend=osmesa",
        "--no-config",
        "--resolution=1200,1100",
        "--up=+Z",
        "--camera-direction=" + direction,
        "--camera-orthographic",
        "--no-background",
    ]
    if full:
        args.append("--light-intensity=2.8")
    else:
        args.extend(
            [
                "--ambient-occlusion",
                "--light-intensity=3.7",
                "--roughness=0.6",
                "--color="
                + ("0.68,0.71,0.77" if side == "Prior" else "0.35,0.72,0.76"),
            ]
        )
    subprocess.run(
        [*args, "--output=" + target.as_posix(), path.as_posix()],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def raw_parts(work):
    for side, names in [("Prior", PRIOR), ("After", (*AFTER, SADDLE))]:
        for name in names:
            tag = key(side, name)
            path = work / f"{tag}.step"
            if side == "Prior" and name in (
                "X-Carriage",
                "Encoder-Housing-x",
                "Encoder-Housing-z",
            ):
                # Hide non-solid NX construction curves only in these part views.
                (solid,) = b.import_step(path).solids()
                path = work / f"{tag}_solid.step"
                b.export_step(solid, path)
            raw_render(path, work / f"{tag}.png", side)


LABELS = [
    "Z gantry",
    "Z motor mount",
    "Z top mount",
    "X motor mount",
    "X encoder",
    "Z encoder",
    "X carriage",
    "Belt clamp",
]
COLORS = ["#465569", "#006c72"]


def plates(work):
    from matplotlib import get_data_path
    from PIL import Image, ImageDraw, ImageFont

    fonts = Path(get_data_path()) / "fonts/ttf"
    heading = ImageFont.truetype(str(fonts / "DejaVuSans-Bold.ttf"), 30)
    detail = ImageFont.truetype(str(fonts / "DejaVuSans.ttf"), 22)
    out = OUT / "renders"
    out.mkdir(exist_ok=True)
    cases = [*zip(PRIOR, AFTER, strict=True), ("X-Carriage", SADDLE), ("full", "full")]
    for old, new in cases:
        full = old == "full"
        page = Image.new("RGB", (1600, 960), "white")
        draw = ImageDraw.Draw(page)
        for j, (side, name) in enumerate([("Prior", old), ("After", new)]):
            x = j * 800 + 40
            tag = key(side, name)
            with Image.open(work / f"{tag}.png") as img:
                box = img.getbbox()
                assert (
                    box
                    and min(box[0], box[1], img.width - box[2], img.height - box[3]) > 3
                ), tag
                crop = img.crop(box)
                assert min(crop.size) > 150 and img.mode == "RGBA"
                crop.thumbnail((728, 738), Image.Resampling.LANCZOS)
                page.paste(
                    crop, (x + 360 - crop.width // 2, 477 - crop.height // 2), crop
                )
            label = (
                ("Baseline assembly" if not j else "Production 36T : 36T")
                if full
                else ("tabs × 2" if name == "tabs" else name)
            )
            draw.text((x, 35), f"{side}   /   {label}", font=heading, fill=COLORS[j])
            draw.line((x, 88, x + 720, 88), fill=COLORS[j], width=3)
        draw.text(
            (40, 894),
            "Installed orientation   /   Orthographic views fitted independently, not to scale",
            font=detail,
            fill=COLORS[0],
        )
        stem = (
            "full_assembly"
            if full
            else ("saddle" if new == SADDLE else old.lower().replace("-", "_"))
        )
        page.save(out / f"compare_{stem}.png")


def charts():
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    results = json.loads((OUT / "results.json").read_text())
    out = OUT / "charts"
    out.mkdir(exist_ok=True)
    pairs = results["pairs"]
    groups = [
        (
            "mass_and_stiffness",
            "Mass and stiffness",
            [
                ("mass_g", "Solid mass  /  g"),
                ("stiffness_N_mm", "Stiffness  /  N/mm"),
                ("specific_N_mm_g", "Specific  /  N/mm/g"),
            ],
        ),
        (
            "stress_and_safety_factor",
            "Stress and safety factors",
            [
                ("peak_MPa", "Peak stress  /  MPa"),
                ("P99_MPa", "P99 stress  /  MPa"),
                ("SF_Z", "Safety factor  /  Z"),
            ],
        ),
    ]
    for file, title, cols in groups:
        fig, axes = plt.subplots(1, 3, figsize=(15.6, 7.5))
        fig.subplots_adjust(left=0.142, right=0.98, top=0.76, bottom=0.16, wspace=0.17)
        fig.text(0.021, 0.92, title, fontsize=20, weight="bold", color="#192b39")
        fig.text(
            0.021,
            0.86,
            "Fine mesh   /   Prior: open circle      After: solid diamond      Values listed Prior → After",
            fontsize=12,
            color=COLORS[0],
        )
        for j, (ax, (metric, caption)) in enumerate(zip(axes, cols, strict=True)):
            data = []
            for pair in pairs:
                values = []
                for t in [pair["Prior"], pair["After"]]:
                    row = results["parts"][t]
                    values.append(
                        row[metric] if metric == "mass_g" else row["fine"][metric]
                    )
                data.append(values)
            vals = np.array(data)
            ax.set_title(
                caption, loc="left", size=13, pad=12, weight="bold", color="#192b39"
            )
            ax.set_ylim(7.5, -0.5)
            ax.set_yticks(range(8), LABELS if not j else [""] * 8)
            if metric == "mass_g":
                ax.set_xlim(0, vals.max() * 2.0)
                ax.set_xticks([0, 20, 40])
            else:
                ax.set_xscale("log")
                low, high = vals.min() * 0.78, vals.max() * 1.2
                ax.set_xlim(low, high * (high / low) ** 1.0)
                ticks = np.arange(
                    math.ceil(math.log10(low)), math.floor(math.log10(high)) + 1
                )
                ax.set_xticks(
                    10.0**ticks,
                    [
                        f"{10.0**v:g}" if v < 3 else f"{10.0 ** (v - 3):g}k"
                        for v in ticks
                    ],
                )
                ax.minorticks_off()
            ax.tick_params(axis="both", length=0, labelsize=11, pad=8, colors=COLORS[0])
            ax.spines[:].set_visible(False)
            for y, (a, b0) in enumerate(vals):
                ax.axhline(y + 0.5, color="#e0e6ea", lw=0.9)
                ax.plot([a, b0], [y, y], color="#96a7b7", lw=1.6)
                ax.plot(a, y, "o", ms=8, mfc="white", mec=COLORS[0], mew=1.6)
                ax.plot(b0, y, "D", ms=6, color=COLORS[1])

                def display(value):
                    return f"{value:,.0f}" if value >= 100 else f"{value:.2f}"

                ax.text(
                    0.995,
                    y,
                    f"{display(a)} → {display(b0)}",
                    transform=ax.get_yaxis_transform(),
                    ha="right",
                    va="center",
                    fontsize=10.7,
                    color="#192b39",
                )
        scale = (
            "Mass linear; stiffness axes logarithmic."
            if file.startswith("mass")
            else "Logarithmic axes. Z factor = 25 MPa / peak; XY factor is twice Z."
        )
        fig.text(
            0.021,
            0.047,
            scale
            + "   X carriage includes the bonded Bridge + Yoke. Compare within rows only.",
            size=11,
            color=COLORS[0],
        )
        fig.savefig(out / f"{file}.png", dpi=120)
        plt.close(fig)


def provenance():
    from importlib.metadata import version

    paths = [
        *FULL.values(),
        FRAME / "baseline_audit.json",
        HEAD / "optimal_xcarriage_asm.step",
        FW / "xz_config.h",
        FW / "xz_board.h",
        *(BASE / f"{n}.stp" for n in PRIOR),
        *(FRAME / "parts").glob("*.step"),
        *(FRAME / "parts").glob("*.stl"),
        *(HEAD / "parts").glob("*.stl"),
    ]
    for idx in (0, 2, 3, 8, 14, 20, 24, 26):
        name = AUDIT["parts"][idx]["file"]
        paths.append(
            next(
                d / name
                for d in (CAD / "COTS", CAD / "COTS/Reference")
                if (d / name).exists()
            )
        )
    hashes = {}
    for path in sorted(set(paths)):
        with path.open("rb") as f:
            hashes[path.relative_to(ROOT).as_posix()] = hashlib.file_digest(
                f, "sha256"
            ).hexdigest()
    return {
        "packages": {
            k: version(k)
            for k in (
                "build123d",
                "gmsh",
                "numpy",
                "trimesh",
                "manifold3d",
                "matplotlib",
                "pillow",
            )
        },
        "inputs_sha256": hashes,
    }


def compile_results(work):
    results = json.loads((work / "geometry.json").read_text())
    results.update(
        physics=physics(),
        material=MATERIAL,
        interfaces=json.loads((work / "interfaces.json").read_text()),
        provenance=provenance(),
    )
    parts = results["parts"]
    rows = []
    for path, folder, _ in jobs(work):
        level = folder.name.rsplit("_", 1)[1]
        part = parts[path.stem]
        result = json.loads((folder / "result.json").read_text())
        assert math.isclose(result["step_volume_mm3"], part["volume_mm3"], rel_tol=1e-5)
        bop = sorted(
            set(
                re.findall(
                    r"BOPAlgo[ _]\w+",
                    (folder / "freecad.log").read_text(errors="replace"),
                )
            )
        )
        result["freecad_bop_findings"] = bop
        part[level] = result
        if "build_axis_world" in part:
            up = np.array(part["build_axis_world"])
            part["peak_patch_normal_fraction"] = max(
                abs(up @ v["force_N"]) / np.linalg.norm(v["force_N"])
                for v in result["patches"].values()
            )
        if level == "fine":
            assert result["elements"] > part["coarse"]["elements"]
            part["refinement_pct"] = {
                k: 100 * abs(result[k] - part["coarse"][k]) / result[k]
                for k in ("max_mm", "peak_MPa", "P99_MPa")
            }
        rows.append(
            {
                "model": path.stem,
                "level": level,
                "mass_g": part["mass_g"],
                **{k: v for k, v in result.items() if isinstance(v, (int, float))},
                **{
                    "delta_" + k + "_pct": part.get("refinement_pct", {}).get(k)
                    for k in ("max_mm", "peak_MPa", "P99_MPa")
                },
                "bop_findings": "; ".join(bop),
            }
        )
    pairs = []
    for i, (old, new) in enumerate(zip(PRIOR, AFTER, strict=True)):
        a = key("Prior", old)
        b0 = key("After", SADDLE if new == "Bridge" else new)
        first, second = parts[a], parts[b0]
        for level in ("coarse", "fine"):
            pa, pb = first[level]["patches"], second[level]["patches"]
            assert pa.keys() == pb.keys() and all(
                pa[k]["force_N"] == pb[k]["force_N"] for k in pa
            )
            assert first[level]["reference_N"] == second[level]["reference_N"]
            if new == "Bridge":
                bridge = parts["After_Bridge"][level]
                assert bridge["reference_N"] == first[level]["reference_N"]
                assert all(
                    pa[k]["force_N"] == bridge["patches"][k]["force_N"] for k in pa
                )
        delta = np.subtract(second["cg_mm"], first["cg_mm"])
        pair = {
            "pair": i + 1,
            "Prior": a,
            "After": b0,
            "cg_shift_mm": delta.tolist(),
            "cg_distance_mm": float(np.linalg.norm(delta)),
            "mass_change_pct": 100 * (second["mass_g"] / first["mass_g"] - 1),
        }
        if new == "Bridge":
            pair["bridge_only_shift_mm"] = np.subtract(
                parts["After_Bridge"]["cg_mm"], first["cg_mm"]
            ).tolist()
        pairs.append(pair)
    results["pairs"] = pairs
    results["mass_g"] = {
        side: sum(parts[p[side]]["mass_g"] for p in pairs)
        for side in ("Prior", "After")
    }
    results["mass_g"]["net_new"] = sum(parts[key("After", n)]["mass_g"] for n in EXTRA)
    results["mass_g"]["Production"] = (
        results["mass_g"]["After"] + results["mass_g"]["net_new"]
    )
    assert len(rows) == 36
    save(OUT / "results.json", results)
    with (OUT / "comparison_summary.csv").open("w", newline="", encoding="utf8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    charts()


def verify_images():
    from PIL import Image

    for directory, n in [("charts", 2), ("renders", 10)]:
        images = list((OUT / directory).glob("*.png"))
        assert len(images) == n
        for path in images:
            with Image.open(path) as image:
                image.verify()
            with Image.open(path) as image:
                assert (
                    image.width >= 1500
                    and image.height >= 850
                    and np.asarray(image.convert("L")).std() > 10
                ), path


def run(work):
    geometry(work)
    interfaces(work)
    for job in jobs(work):
        study(*job)
    raw_parts(work)
    for side, path in FULL.items():
        raw_render(path, work / f"{side}_full.png", side, full=True)
    plates(work)
    compile_results(work)
    verify_images()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--keep-work",
        type=Path,
        help="New directory for CAD intermediates, decks, solver logs and .dat fields",
    )
    parser.add_argument(
        "--charts-only", action="store_true", help="Regenerate charts from results.json"
    )
    args = parser.parse_args()
    if args.charts_only:
        charts()
    elif args.keep_work:
        args.keep_work.mkdir(parents=True, exist_ok=False)
        run(args.keep_work.resolve())
    else:
        with tempfile.TemporaryDirectory(prefix="cad-study-") as folder:
            run(Path(folder))


if __name__ == "__main__":
    main()
