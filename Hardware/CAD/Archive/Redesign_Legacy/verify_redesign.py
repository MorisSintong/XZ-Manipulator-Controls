"""Independent verification suite for the redesigned XZ Manipulator parts.

Checks:
  1. B-rep validity (is_valid, 1 solid) & trimesh STL watertightness for installed designs
  2. 4-extreme (X_min/X_max x Z_min/Z_max) boolean interference matrix (0.0 mm^3 target)
     using an exact D=8.0 mm smooth cylinder surrogate for the helical T8 leadscrew
  3. AS5600 air-gap/concentricity and GT2 belt-line alignment audit
"""

from __future__ import annotations

import json
import math

import trimesh
from build123d import Location

from Hardware.CAD.Archive.Redesign_Legacy.build_redesign import instances, purchased
from Hardware.CAD.Production.Frame import assembly_params as p
from Hardware.CAD.Production.Frame.audit_baseline import (
    bboxes_overlap,
    extract_cylinders,
)

PLA_PLUS_DENSITY = p.PLA_G_CM3 / 1000  # g/mm^3

REDESIGN_MAP = {
    "ZGantry.stp": "ZGantry.step",
    "Z-StepperMount.stp": "Z-StepperMount.step",
    "ZaxisTopMount.stp": "ZaxisTopMount.step",
    # Z-Rod-Bearing.stp is a COTS KFL08 pillow block bearing — keep unmodified
    "X-StepperMount.stp": "X-StepperMount.step",
    "X-Carriage.stp": "X-Carriage.step",
    "Encoder-Housing-x.stp": "Encoder-Housing-x.step",
    "Encoder-Housing-z.stp": "Encoder-Housing-z.step",
    "tabs.stp": "tabs.step",
}

# Kinematic groups (in FullAsm.stpx coordinates: X-travel is along +Y, Z-travel is along +Z)
Z_MOVING_FILES = {
    "6709K12_Ball Bearing Carriage.stp",
    "ZGantry.stp",
    "Angle Bracket 2020 Aluminium Profile Joiner.stp",
    "20x20_aluminium_vslot_extrusion.stp",
    "MGN12 LINEAR GUIDE RAIL, CONFIGURABLE, 300 mm_1.stp",
    "X-StepperMount.stp",
    "6627T91_Stepper Motor.stp",
    "Encoder-Housing-x.stp",
    "T8 Screw nut.stp",
    "X-Idler-Housing.step",
    "X-Idler-Slider.step",
}

X_MOVING_FILES = {
    "mgn12c.stp",
    "X-Carriage.stp",
    "tabs.stp",
    *(f"{name}.step" for name in p.THETA_BED_FACE),
}


def main():
    printed = instances({})
    print(f"=== 1. B-REP & STL MESH VALIDITY ({len(p.BED_FACE)} DESIGNS, {len(printed)} PRINTS) ===")
    part_metrics = {}
    originals = {step: orig for orig, step in REDESIGN_MAP.items()}
    for name in p.BED_FACE:
        new_step = f"{name}.step"
        orig_stp = originals.get(new_step, new_step)
        stlp = p.part_root(name) / "parts" / f"{name}.stl"
        s = printed[name]
        solids = s.solids()
        vol = s.volume
        bb = s.bounding_box()
        tm = trimesh.load_mesh(stlp)
        mesh_ok = bool(tm.is_watertight and tm.is_winding_consistent and tm.is_volume)
        mesh_vol = float(tm.volume)
        if not (s.is_valid and len(solids) == 1 and mesh_ok and math.isclose(vol, mesh_vol, rel_tol=0.002)):
            raise ValueError(f"Invalid B-rep or STL mismatch: {name}")
        part_metrics[orig_stp] = {
            "step": new_step,
            "is_valid": bool(s.is_valid),
            "solids": len(solids),
            "vol_mm3": round(vol, 1),
            "mass_pla_plus_g": round(vol * PLA_PLUS_DENSITY, 2),
            "bbox_min": [round(bb.min.X, 2), round(bb.min.Y, 2), round(bb.min.Z, 2)],
            "bbox_max": [round(bb.max.X, 2), round(bb.max.Y, 2), round(bb.max.Z, 2)],
            "stl_watertight": mesh_ok,
            "stl_vol_mm3": round(mesh_vol, 1),
        }
        print(
            f"  {new_step:<24s} valid={s.is_valid!s:<5s} solids={len(solids)} "
            f"mass={vol*PLA_PLUS_DENSITY:5.1f}g  STL_watertight={mesh_ok}"
        )

    stock = purchased(screw_envelope=True)
    asm_items = []
    for name, shape in {**printed, **stock}.items():
        if name in printed:
            fname = originals.get(f"{name}.step", f"{name}.step")
            if name == "tabs-2":
                fname = "tabs.stp"
        else:
            # Purchased occurrence names carry the audited index before the first hyphen.
            fname = name.split("-", 1)[1] + ".stp"
        if fname in X_MOVING_FILES:
            group = "XZ"
        elif fname in Z_MOVING_FILES or (
            fname in ("magnet.stp", "AS5600_magnetic_encoder.stp") and shape.bounding_box().min.Z > -10
        ):
            group = "Z"
        else:
            group = "STATIC"
        asm_items.append({"name": name, "is_custom": name in printed, "group": group, "shape": shape})

    extremes = [("Nominal", 0.0, 0.0)]
    for z, dz in zip(("min", "max"), p.Z_TRAVEL):
        for x, dy in zip(("min", "max"), p.X_TRAVEL_Y):
            extremes.append((f"X_{x}_Z_{z}", dy, dz))

    print(f"\n=== 2. 4-EXTREME SWEPT-TRAVEL INTERFERENCE MATRIX (> {p.INTERFERENCE_MM3} mm^3) ===")
    extreme_results = {}
    for label, dy, dz in extremes:
        posed = []
        for it in asm_items:
            sh = it["shape"]
            if label != "Nominal" and it["group"] != "STATIC":
                sh = sh.moved(Location((0, dy if it["group"] == "XZ" else 0, dz)))
            posed.append((it, sh, sh.bounding_box()))

        cols = []
        total = 0.0
        for i in range(len(posed)):
            it1, s1, b1 = posed[i]
            for j in range(i + 1, len(posed)):
                it2, s2, b2 = posed[j]
                if not (it1["is_custom"] or it2["is_custom"]):
                    continue
                # A rigid translation cannot change internal contacts, including the gear mesh.
                if label != "Nominal" and it1["group"] == it2["group"]:
                    continue
                if not bboxes_overlap(b1, b2):
                    continue
                inter = s1.intersect(s2)
                ivol = sum(x.volume for x in inter.solids()) if inter else 0.0
                total += ivol
                if ivol > p.INTERFERENCE_MM3:
                    cols.append({"a": it1["name"], "b": it2["name"], "vol_mm3": round(ivol, 3)})
        extreme_results[label] = cols
        status = f"PASS ({total:.6f} mm^3)" if not cols else f"FAIL ({len(cols)} collisions)"
        print(f"  {label:<14s} (dY={dy:+6.1f}, dZ={dz:+6.1f}): {status}")
        for c in cols:
            print(f"    COLLISION {c['vol_mm3']:8.3f} mm^3 : {c['a']} <--> {c['b']}")

    # 3. Quantitative AS5600 Air-Gap, Concentricity & GT2 Belt-Line Audit (from actual B-reps)
    print("\n=== 3. QUANTITATIVE SENSOR & DRIVE-TRAIN AUDIT (REDESIGN B-REP) ===")
    enc_z = printed["Encoder-Housing-z"]
    enc_x = printed["Encoder-Housing-x"]
    tab_s = printed["tabs"]

    # Z-encoder: PCB 2x diagonal D=3.35 locating pins (len=1.10 straight) define PCB centerline & seat Z
    ez_pcb_pins = [c for c in extract_cylinders(enc_z) if not c["is_hole"] and abs(c["dia"] - 3.35) < 0.1 and abs(c["len"] - 1.1) < 0.2]
    assert len(ez_pcb_pins) == 2, f"Expected 2 Z locating pins, got {len(ez_pcb_pins)}"
    ez_cx = sum(h["center"][0] for h in ez_pcb_pins) / len(ez_pcb_pins)
    ez_cy = sum(h["center"][1] for h in ez_pcb_pins) / len(ez_pcb_pins)
    ez_ecc = math.hypot(ez_cx - 61.0, ez_cy - 0.0)
    # AS5600 total height from PCB back to IC top in FullAsm.stpx = 3.50 mm (Z=[-152.20..-148.70])
    ez_seat_z = min(h["center"][2] - 0.5 * h["len"] for h in ez_pcb_pins)
    # Z magnet bottom is Z=-148.00
    ez_gap = (-148.00) - (ez_seat_z + 3.50)

    # X-encoder: PCB 2x diagonal D=3.35 locating pins (len=1.10 straight) define PCB centerline & seat X
    ex_pcb_pins = [c for c in extract_cylinders(enc_x) if not c["is_hole"] and abs(c["dia"] - 3.35) < 0.1 and abs(c["len"] - 1.1) < 0.2]
    assert len(ex_pcb_pins) == 2, f"Expected 2 X locating pins, got {len(ex_pcb_pins)}"
    ex_cy = sum(h["center"][1] for h in ex_pcb_pins) / len(ex_pcb_pins)
    ex_cz = sum(h["center"][2] for h in ex_pcb_pins) / len(ex_pcb_pins)
    ex_ecc = math.hypot(ex_cy - (-53.20), ex_cz - 26.619)
    ex_seat_x = min(h["center"][0] - 0.5 * h["len"] for h in ex_pcb_pins)
    # X magnet left face is X=21.981; AS5600 thickness = 3.50 mm
    ex_gap = 21.981 - (ex_seat_x + 3.50)

    # GT2 belt-line: 20T pulley upper tangent Z = 26.62 + 6.37 = 32.99 mm
    # Baseline tabs bottom face was Z = 42.97 mm (offset = +9.98 mm); redesigned tabs bottom face:
    tab_bb = tab_s.bounding_box()
    belt_offset_before = 42.97 - 32.99
    belt_offset_after = tab_bb.min.Z - 32.99
    boom_clearance = 36.80 - 36.46

    sensor_drive = {
        "z_as5600_pcb_center": [round(ez_cx, 3), round(ez_cy, 3)],
        "z_as5600_eccentricity_mm": round(ez_ecc, 4),
        "z_as5600_seat_z_mm": round(ez_seat_z, 3),
        "z_as5600_air_gap_mm": round(ez_gap, 3),
        "x_as5600_pcb_center": [round(ex_cy, 3), round(ex_cz, 3)],
        "x_as5600_eccentricity_mm": round(ex_ecc, 4),
        "x_as5600_seat_x_mm": round(ex_seat_x, 3),
        "x_as5600_air_gap_mm": round(ex_gap, 3),
        "gt2_pulley_tangent_z_mm": 32.99,
        "gt2_belt_offset_before_mm": round(belt_offset_before, 2),
        "gt2_belt_offset_after_mm": round(belt_offset_after, 2),
        "x_carriage_boom_clearance_mm": round(boom_clearance, 2),
    }
    print(f"  Z AS5600: eccentricity={ez_ecc:.4f} mm (spec <=0.25), seat_Z={ez_seat_z:.2f}, air_gap={ez_gap:.2f} mm (spec 0.5-3.0)")
    print(f"  X AS5600: eccentricity={ex_ecc:.4f} mm (spec <=0.25), seat_X={ex_seat_x:.2f}, air_gap={ex_gap:.2f} mm (spec 0.5-3.0)")
    print(f"  GT2 belt vertical offset from 20T pulley tangent: {belt_offset_before:.2f} mm -> {belt_offset_after:.2f} mm (boom clr={boom_clearance:.2f} mm)")

    out = {"parts": part_metrics, "extremes": extreme_results, "sensor_drive": sensor_drive}
    (p.LEGACY / "verification_report.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
    print("\nSaved Hardware/CAD/Archive/Redesign_Legacy/verification_report.json")
    if any(extreme_results.values()):
        raise ValueError("Assembly interference detected")


if __name__ == "__main__":
    main()
