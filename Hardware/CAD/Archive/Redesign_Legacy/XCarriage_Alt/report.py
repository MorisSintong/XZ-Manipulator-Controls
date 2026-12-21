"""Consolidate results after build_xcarriage_alt, solve, assembly and slice_audit."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from build123d import import_step

from Hardware.CAD.Archive.Redesign_Legacy import xcarriage_v2 as old
from Hardware.CAD.Archive.Redesign_Legacy.XCarriage_Alt.slice_audit import (
    MACHINE,
    MATERIAL,
    PROCESS,
)
from Hardware.CAD.Production.Frame import assembly_params as p

OUT = Path(__file__).resolve().parent


def read(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def summary():
    geo = read(OUT / "geometry.json")
    fit = read(OUT / "fit.json")
    ref = import_step(p.LEGACY / "parts/X-Carriage.step")
    assert ref.is_valid and len(ref.solids()) == 1
    slices = {}
    for name in ("reference", *geo):
        stl = p.LEGACY / "parts/X-Carriage.stl" if name == "reference" else OUT / f"{name}.stl"
        slicer = read(OUT / f"{name}_slice.json")
        assert hashlib.sha256(stl.read_bytes()).hexdigest() == slicer["stl_sha256"]
        assert slicer["augura"]["error"] == slicer["augura"]["warning"] == 0
        slices[name] = slicer
    body = slices["XCarriage_Alt"]
    assert body["extruding_xy_moves"]["Overhang wall"] == 0
    assert all(
        b["max_move_mm"] < 5 for b in body["features_by_layer_z_mm"]["Bridge"].values()
    )
    count = {k: 2 if k == "Keeper" else 1 for k in geo}
    machine, process, material = map(read, (MACHINE, PROCESS, MATERIAL))
    assert process["enable_support"] == "0" and process["wall_loops"] == "4"
    assert (
        float(process["layer_height"]) == p.LAYER
        and float(machine["nozzle_diameter"][0]) == p.NOZZLE
    )
    comparison = {}
    for kind, name in [("reference", "reference"), ("alt", "XCarriage_Alt")]:
        sliced = slices[name]
        comparison[kind] = {
            "mass_g": ref.volume * p.PLA_G_CM3 / 1000
            if kind == "reference"
            else geo[name]["mass_g"],
            "filament_g": sliced["filament_g"],
            "time_s": sliced["time_s"],
            "Orca_XY_extrusions": {
                label: sliced["extruding_xy_moves"][label]
                for label in ("Overhang wall", "Bridge")
            },
            "fea": read(OUT / f"{kind}_fea.json"),
            "coarse_mesh_check": read(OUT / f"{kind}_coarse.json"),
            "belt_X_offset_mm": 0,
            "belt_pitch_Z_estimate_mm": old.PITCH_Z,
            "belt_pitch_minus_pulley_axis_Z_mm": old.PITCH_Z - p.X_AXIS_Z,
            "max_overlap_mm3": max(
                v for pose in fit["travel_mm3"][kind].values() for v in pose.values()
            ),
        }
    for resolution in ("fea", "coarse_mesh_check"):
        fea = comparison["alt"][resolution]
        assert fea["max_u_mm"] <= 0.086 and fea["modes_Hz"][0] >= 530, fea
        assert fea["peak_vm_MPa"] <= 2.35 and fea["p99_vm_MPa"] <= 0.75, fea
    report = {
        "comparison_bare_carriage": comparison,
        "analysis": {
            "units": "N, mm, s, tonne",
            "density_t_mm3": p.PLA_G_CM3 * 1e-9,
            "E_MPa": p.PLA_E_MPA,
            "poisson": p.PLA_NU,
            "boundary": "Clamp X=108 block contact patch only, 45.4 x 27 mm. Distribute 10 N total in -Z equally across the three spindle bolts, lower 3 mm of each bore.",
            "scope": "Isotropic nominal solid PLA+, bare carriage only, no motor, bearings, belt preload, infill or layer anisotropy. Nodal stress at fixed edges is mesh-sensitive.",
            "travel": "Keys are dY,dZ in mm. Test both the locked short C proxy and a conservative 45.4 mm long H envelope with 20 x 20 pitch. Common Z translation.",
            "belt": "X=85 mm, GT2 6 mm, two six-tooth racks, estimated cord at half backing thickness. Z offset is from the pulley axis, not its upper tangent.",
            "profiles": {
                "directory": str(MACHINE.parent),
                "machine": machine["name"],
                "material": material["name"],
                "process": process["name"],
                "sparse_infill": process["sparse_infill_density"],
            },
            "counts": "G0/G1/G2/G3 depositing XY moves under the exact full ;TYPE: value. Internal Bridge counted separately. Bounds in nominal plate XY; Z in mm.",
            "print": "No generated supports. Individual bridge closeouts over teardrop bores and cartridge pilots. Pinion and HexClamp each have one short overhang layer at the transverse screw tunnel.",
            "limitations": "Generic printing DFM flags the 0.60 mm involute tooth tips on both gears. Check actual extrusion width/tooth fit, heat-set engagement and shaft clamp on a sample before service.",
        },
        "print_counts": count,
        "kit_solid_mass_g": sum(q * geo[k]["mass_g"] for k, q in count.items()),
        "kit_sliced_g_separate_jobs": sum(
            q * slices[k]["filament_g"] for k, q in count.items()
        ),
        "kit_sliced_s_separate_jobs": sum(
            q * slices[k]["time_s"] for k, q in count.items()
        ),
        "fasteners": {
            "M3x8": {"block": 4, "cartridge": 3, "retainer": 3},
            "M3x10": {"keepers": 4, "case": 3, "pinch": 2},
            "M2.5x6": 4,
            "M3 nuts": 2,
            "M3x3.0x4.5 inserts": 13,
        },
        "parts": geo,
        "assembly": fit,
        "slicing": slices,
    }
    (OUT / "alt_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(comparison, indent=2))


if __name__ == "__main__":
    summary()
