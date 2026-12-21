"""Generate one named variant, preserving the baseline model and its files."""

from __future__ import annotations

import hashlib
import json
import shutil
import sys
from itertools import product
from math import hypot, sqrt
from pathlib import Path
from typing import cast

from build123d import Axis, Compound, Plane, Solid, import_step
from build123d.topology.shape_core import Shape

sys.path.insert(0, str(Path(__file__).resolve().parents[5]))
from Hardware.CAD.Production.X_Carriage_Optimal import model as m
from Hardware.CAD.Production.X_Carriage_Optimal import verify as v
from Hardware.CAD.Production.X_Carriage_Optimal.variants.model import (
    ADDENDUM,
    DRIVES,
    FACE,
    HEAD_GAP,
    LOW,
    RELIEF_D,
    SHARED,
    TOP,
    Drive,
)

STOPS = (-m.RANGE, 0.0, m.RANGE)
SCREWS = tuple(f"Drive screw {i}" for i in range(len(m.MOTOR_HOLES)))
MOVING = (*SCREWS, "Shaft", "NEMA 0", "NEMA 1", "NEMA 2")


def shared_parts(
    folder: Path, records: dict[str, dict[str, object]], *, export: bool
) -> dict[str, object]:
    hashes = {}
    mesh_hashes = {}
    for name in SHARED:
        source = m.ROOT / "parts" / (name + ".step")
        target = folder / "parts" / source.name
        # STEP headers contain the export timestamp. Package the actual master
        # file after comparing its B-rep with this run's bed-oriented solid.
        master, generated = import_step(source), import_step(target)
        assert master.is_valid and len(master.solids()) == 1
        assert v.dimensions(master) == v.dimensions(generated)
        assert abs(v.volume(master) - v.volume(generated)) < v.LIMIT
        assert abs(v.volume(master) - v.overlap(master, generated)) < v.LIMIT
        if export:
            staged = target.with_suffix(".tmp")
            shutil.copyfile(source, staged)
            staged.replace(target)
        hashes[name] = hashlib.sha256(target.read_bytes()).hexdigest()
        assert hashes[name] == hashlib.sha256(source.read_bytes()).hexdigest()
        mesh_hashes[name] = hashlib.sha256(
            target.with_suffix(".stl").read_bytes()
        ).hexdigest()
        assert (
            mesh_hashes[name]
            == hashlib.sha256(source.with_suffix(".stl").read_bytes()).hexdigest()
        )
    study = json.loads((m.ROOT / "fem_study.json").read_text(encoding="utf8"))
    shared: dict[str, object] = {
        "master_step_sha256": hashes,
        "master_stl_sha256": mesh_hashes,
    }
    for name in ("Bridge", "Rack", "Yoke"):
        result = study["stiffened"][name]
        assert round(result["step_volume_mm3"], 4) == records[name]["step_volume_mm3"]
        assert not result["flags"] and result["safety_factor"] >= 4
        assert result["max_displacement_um"] < 80
        shared[f"{name.lower()}_fem"] = {
            "source": f"../../fem_study.json#stiffened/{name}",
            "solver": study["solver"],
            "rerun": False,
            **{
                k: result[k]
                for k in ("safety_factor", "max_displacement_um", "step_volume_mm3")
            },
        }
    return shared


def access(parts: dict[str, Shape]) -> dict[str, object]:
    # The drive screws must be set *before* sliding the Pinion onto the shaft.
    # Retain evidence of the obstruction in the fully assembled service state.
    checks = v.access(parts)
    blocked = cast(dict[str, float], checks["blocked_mm3"])
    assert set(blocked) == {f"{s} / Pinion" for s in SCREWS}, blocked
    checks["post_install_obstructions_mm3"] = blocked
    fit_after = ("Pinion", "Pin bolt", "Pin nut")
    checks["fit_after_Drive"] = fit_after
    staged = {k: p for k, p in parts.items() if k not in fit_after}
    paths = {}
    for dx in STOPS:
        shifted = {
            k: p.translate((dx, 0, 0)) if k in MOVING else p for k, p in staged.items()
        }
        for screw, (x, y) in zip(SCREWS, m.MOTOR_HOLES, strict=True):
            key = m.tube(2.4, -45, shifted[screw].bounding_box().min.Z, x + dx, y)
            paths[f"{screw} at {dx:+.1f}"] = max(
                v.overlap(key, p) for k, p in shifted.items() if k != screw
            )
    # Include the extra millimetre of reach to the relocated release collar.
    sleeve = m.ring(11.8, 6.3, m.RELEASE + LOW, 80)
    paths["Release"] = max(
        v.overlap(sleeve, p) for k, p in parts.items() if k != "Release"
    )
    checks["staged_path_max_mm3"] = paths
    checks["blocked_mm3"] = {k: a for k, a in paths.items() if a >= v.LIMIT}
    assert not checks["blocked_mm3"], checks
    return checks


def motion(d: Drive, parts: dict[str, Shape]) -> dict[str, object]:
    wheel, pin = parts["Wheel"], parts["Pinion"]
    wheel_axis = Axis((0, m.Y, 0), (0, 0, 1))
    hits = [
        v.overlap(
            wheel.rotate(wheel_axis, a / d.wheel),
            pin.rotate(m.DRIVE_AXIS, -a / d.pinion),
        )
        for a in range(0, 361, 45)
    ]
    assert max(hits) == 0, hits
    assert d.contact_ratio > 1.3
    # Net radial ligaments: measured from the theoretical dedendum, not the tip.
    walls = {
        "journal_at_lead": (m.JOURNAL / 2 - m.SOCKET / sqrt(3) - 0.16),
        "wheel_root_to_hex": m.MOD * (d.wheel / 2 - 1.25) - m.SOCKET / sqrt(3),
        "wheel_root_to_journal": m.MOD * (d.wheel / 2 - 1.25) - m.JOURNAL / 2,
        "wheel_root_to_land": m.MOD * (d.wheel / 2 - 1.25) - m.LAND / 2,
        "pinion_root_to_relief": m.MOD * (d.pinion / 2 - 1.25) - RELIEF_D / 2,
    }
    assert min(walls.values()) >= 1.6, walls
    swept = m.tube(2 * m.SWING, m.CLAMP_LOW, m.END)
    gaps = {
        k: p.distance_to(swept)
        for k, p in parts.items()
        if k.startswith(
            ("Bridge", "Yoke", "Keeper", "MGN", "Rack", "NEMA", "GT2", "2020")
        )
    }
    minimum = min(m.CD - 14 - m.RANGE - m.SWING, *gaps.values())
    assert minimum >= 1
    motor_hits = {
        f"{a} / {b} at {dx:+.1f}": v.overlap(parts[a].translate((dx, 0, 0)), parts[b])
        for dx, a, b in product(STOPS, MOVING, ("Bridge", "Keeper", "MGN12H"))
    }
    assert max(motor_hits.values()) < v.LIMIT, motor_hits
    heads = {}
    wheel_bounds = []
    for key, (x, y) in zip(SCREWS, m.MOTOR_HOLES, strict=True):
        screw = parts[key]
        bb = screw.bounding_box()
        gap = bb.min.Z - pin.bounding_box().max.Z
        assert gap >= HEAD_GAP - 1e-5 and abs(pin.distance_to(screw) - gap) < 1e-5
        heads[key] = {"axial_mm": round(gap, 6), "overlap_mm3": v.overlap(screw, pin)}
        wheel_bounds.extend(
            hypot(x + dx, y - m.Y) - bb.size.X / 2 - m.MOD * (d.wheel / 2 + ADDENDUM)
            for dx in STOPS
        )
    # Full tip cylinders bound every angular position of both discs, including
    # undisplayed teeth. The pair mesh is checked separately at nominal centres.
    limits = {}
    for name, teeth, x, y in (
        ("Pinion", d.pinion, m.MX, m.MOTOR_Y),
        ("Wheel", d.wheel, 0, m.Y),
    ):
        for dx in STOPS if name == "Pinion" else (0.0,):
            disc = m.tube(m.MOD * (teeth + 2 * ADDENDUM), LOW, TOP, x + dx, y)
            for n in ("Bridge", "Keeper", "MGN12H"):
                limits[f"{name} / {n} at {dx:+.1f}"] = round(
                    disc.distance_to(parts[n]), 6
                )
    assert min(*limits.values(), *wheel_bounds) > 0
    return {
        "addendum_coefficient": ADDENDUM,
        "contact_ratio": d.contact_ratio,
        "wheel_teeth": d.wheel,
        "pinion_teeth": d.pinion,
        "module_mm": m.MOD,
        "ratio": d.wheel / d.pinion,
        "pinion_clamp": v.pinion_clamp(parts, m.MOD * (d.wheel / 2 + ADDENDUM)),
        "speed_multiplier": d.pinion / d.wheel,
        "centre_mm": m.CD,
        "slot_half_travel_mm": m.RANGE,
        "face_width_mm": FACE,
        "gear_world_z_mm": [m.WORLD[2] + LOW, m.WORLD[2] + TOP],
        "minimum_sweep_gap_mm": minimum,
        "sweep_gaps_nominal_mm": gaps,
        "motor_slot_interferences_mm3": motor_hits,
        "root_walls_mm": walls,
        "pinion_head_gap_mm": min(h["axial_mm"] for h in heads.values()),
        "pinion_heads": heads,
        "wheel_head_gap_at_slot_limit_mm": round(min(wheel_bounds), 6),
        "tip_sweep_gaps_mm": limits,
        "mesh_pitch_fractions": [i / 8 for i in range(9)],
        "sampled_pitch_overlap_mm3": hits,
    }


def main(d: Drive) -> None:
    m.PARTS = d.folder / "parts"
    m.PARTS.mkdir(exist_ok=True, parents=True)
    parts = d.assembly()
    pinion_only = "--pinion-only" in sys.argv
    records = {
        n: v.write_part(n, parts[n], export=not pinion_only or n == "Pinion")
        for n in m.PRINT
    }
    shared = shared_parts(d.folder, records, export=not pinion_only)
    installed = {k: m.world(p) for k, p in parts.items()}
    travel = v.travel(installed)
    # The unrelieved H envelope must also clear both larger rotating parts.
    block = installed["MGN12H"].bounding_box()
    envelope = Solid.make_box(10, 45.4, 27, Plane(origin=block.min))
    full = {n: v.overlap(envelope, installed[n]) for n in m.PRINT}
    assert max(full.values()) == 0, full
    travel["all_prints_vs_solid_MGN12H_mm3"] = full
    asm = v.check_step(
        Compound(children=list(installed.values())), d.folder / m.ASM.name
    )
    assert asm["solids"] == len(parts)
    pairs = v.interference(parts)
    assert not pairs["unintended"]
    report = {
        "variant": d.name,
        "parts": records,
        "shared": shared,
        "assembly": asm,
        "clamp": v.clamp_geometry(parts),
        "world_travel": travel,
        "interference": pairs,
        "access": access(parts),
        "motion": motion(d, parts),
        "printed_comparison": v.compare(parts),
    }
    (d.folder / "verification_report.json").write_text(
        json.dumps(report, indent=2) + "\n", encoding="utf8"
    )


if __name__ == "__main__":
    main(DRIVES[sys.argv[1]])
