"""Build, export, measure and gate the mated carriage; run with build123d Python."""

from __future__ import annotations

import json
import subprocess
import sys
from itertools import combinations, pairwise
from math import atan2, degrees, isclose, pi, radians, sin, sqrt
from pathlib import Path

import trimesh
from build123d import Axis, Compound, Plane, Solid, export_step, export_stl, import_step
from build123d.topology.shape_core import Shape

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))
from Hardware.CAD.Production.X_Carriage_Optimal import model as m

LIMIT = 0.001
PLA = 1.24e-3


def dimensions(s: Shape) -> list[float]:
    return [round(v, 4) for v in s.bounding_box().size]


def volume(s: Shape) -> float:
    return sum(v.volume for v in s.solids())


def check_step(shape: Shape, path: Path, *, export: bool = True) -> dict[str, object]:
    v = volume(shape)
    assert shape.is_valid and v > 0, path
    if export:
        assert export_step(shape, path), path
    loaded = import_step(path)
    assert loaded.is_valid and len(loaded.solids()) == len(shape.solids()), path
    assert isclose(v, volume(loaded), rel_tol=2e-5), (path, v, volume(loaded))
    assert all(
        abs(a - b) < 0.01 for a, b in zip(dimensions(shape), dimensions(loaded))
    ), path
    return {
        "valid": True,
        "solids": len(shape.solids()),
        "bbox_mm": dimensions(shape),
        "volume_mm3": round(v, 4),
        "step_volume_mm3": round(volume(loaded), 4),
    }


def write_part(name: str, shape: Shape, *, export: bool = True) -> dict[str, object]:
    solid = m.bed(name, shape)
    assert len(solid.solids()) == 1 and abs(solid.bounding_box().min.Z) < 1e-5
    stem = m.part_stem(name)
    record = check_step(solid, stem.with_suffix(".step"), export=export)
    stl = stem.with_suffix(".stl")
    if export:
        assert export_stl(solid, stl, tolerance=0.03, angular_tolerance=0.1)
    g = trimesh.load_mesh(stl)
    assert (
        g.is_watertight
        and g.is_winding_consistent
        and g.volume > 0
        and g.body_count == 1
    ), name
    assert isclose(g.volume, volume(solid), rel_tol=0.003), name
    down = (g.face_normals[:, 2] < -sin(radians(45.001))) & (
        g.triangles_center[:, 2] > 0.001
    )
    excess = float(g.area_faces[down].sum())
    print(name, record, "unsupported mm²", excess, flush=True)
    assert excess < 0.001, name
    # Even a hollow or split ring is stable if its contact vertices surround
    # the gravity projection. No open half-plane may contain every contact.
    cx, cy, _ = g.center_mass
    angles = sorted(atan2(y - cy, x - cx) for x, y, z in g.vertices if z < 0.001)
    gaps = (b - a for a, b in pairwise(angles))
    largest = max(max(gaps), angles[0] + 2 * pi - angles[-1])
    assert largest < pi, name
    return dict(
        **record,
        watertight=True,
        consistent_winding=True,
        mesh_volume_mm3=round(float(g.volume), 4),
        over_45_deg_mm2=round(excess, 5),
        bed_contact_max_gap_deg=round(degrees(largest), 3),
        bed="+Z" if name in m.INVERT else "-Z",
    )


def dfm(name: str) -> dict[str, object]:
    result = subprocess.run(
        [
            "uv",
            "tool",
            "run",
            "--python",
            "3.12",
            "augura",
            "analyze",
            str(m.part_stem(name).with_suffix(".step")),
            "--format",
            "json",
            "--exit-code",
        ],
        capture_output=True,
        text=True,
    )
    if not result.stdout:
        raise RuntimeError(result.stderr)
    return {
        "exit_code": result.returncode,
        "findings": json.loads(result.stdout)["findings"],
    }


def overlap(a: Shape, b: Shape) -> float:
    common = a.intersect(b)
    return sum(s.volume for s in common.solids()) if common else 0.0


def interference(parts: dict[str, Shape]) -> dict[str, object]:
    bounds = {k: v.bounding_box() for k, v in parts.items()}
    intentional = {("Bridge", f"Keeper insert {i}") for i in range(3)} | {
        ("Rack", f"Rack insert {i}") for i in range(len(m.RACK_HOLES))
    }
    results, fits, failures = {}, {}, {}
    pairs = 0
    for a, b in combinations(parts, 2):
        pairs += 1
        p, q = bounds[a], bounds[b]
        if any(
            max(lo1, lo2) >= min(hi1, hi2)
            for lo1, hi1, lo2, hi2 in zip(p.min, p.max, q.min, q.max)
        ):
            continue
        collision = overlap(parts[a], parts[b])
        key = f"{a} / {b}"
        if (a, b) in intentional:
            fits[key] = round(collision, 6)
            assert 0 < collision < 19, (key, collision)
        else:
            results[key] = round(collision, 8)
            if collision >= LIMIT:
                failures[key] = collision
    assert len(fits) == len(intentional)
    print("Pairs:", pairs, "fits:", fits, "unintended:", failures, flush=True)
    return {
        "total_pairs": pairs,
        "disjoint_bounds": pairs - len(results) - len(fits),
        "boolean_mm3": results,
        "heat_set_displacement_mm3": fits,
        "unintended": failures,
        "limit_mm3": LIMIT,
        "peak_unintended_mm3": max(results.values()),
    }


def access(parts: dict[str, Shape]) -> dict[str, object]:
    # The four MGN screws are driven through the empty barrel before fitting
    # either race or the wheel. Keeper screws precede the rotating clamp.
    bearing_stack = {f"{k} {i}" for k in ("Inner", "Outer", "Seal") for i in (0, 1)}
    clamp = {"Collet", "Clamp bolt", "Clamp nut"}
    after_mount = bearing_stack | clamp | {"Wheel"}
    paths = {}
    loading = {}
    for i, (x, z) in enumerate(m.MGN_HOLES):
        if z < m.MGN_Z:
            # Lower M3×8 enters horizontally through the open Ø32.16 seat,
            # then slides rearwards with its head inside the faceted port.
            head = parts[f"MGN screw {i}"].bounding_box().size
            entry = m.box(
                x - 3, x + 3, m.Y - head.Y / 2, m.Y + head.Y / 2, z - 3, m.TOP + 1
            )
            slide = Solid.make_cylinder(
                3,
                m.Y + head.Y / 2 - m.WEB_T,
                Plane(origin=(x, m.WEB_T, z), z_dir=(0, 1, 0)),
            )
            assert max(head.X, head.Z) <= 6
            loading[f"MGN screw {i}"] = overlap(entry, parts["Bridge"]) + overlap(
                slide, parts["Bridge"]
            )
        paths[f"MGN screw {i}"] = Solid.make_cylinder(
            1.5,
            70,
            Plane(
                origin=(x, m.UPPER_GRIP + 1.65 if z > m.MGN_Z else m.WEB_T + 3, z),
                z_dir=(0, 1, 0),
            ),
        )
    for label, points, d, z in [
        ("Drive", m.MOTOR_HOLES, 2.4, m.FLOOR - 2.5),
    ]:
        for i, (x, y) in enumerate(points):
            paths[f"{label} screw {i}"] = m.tube(d, -45, z, x, y)
    for i, (x, y) in enumerate(m.RACK_HOLES):
        paths[f"Rack screw {i}"] = m.tube(3, m.YOKE_TOP + 3, 110, x, y)
    for i, (x, y) in enumerate(m.TABS):
        paths[f"Keeper screw {i}"] = m.tube(3, m.CAP + 3, 75, x, y)
    paths["Release"] = m.ring(11.8, 6.3, m.RELEASE, 80)
    for tag, direction in (("Clamp bolt", 1), ("Pin bolt", -1)):
        bolt = parts[tag].bounding_box()
        y = bolt.max.Y if direction > 0 else bolt.min.Y
        paths[tag] = Solid.make_cylinder(
            1.5,
            65,
            Plane(
                origin=(bolt.center().X, y, bolt.center().Z), z_dir=(0, direction, 0)
            ),
        )
    blocked = {}
    for key, path in paths.items():
        for label, part in parts.items():
            if (
                label == key
                or (key.startswith("Keeper") and label in clamp)
                or (key.startswith("MGN screw") and label in after_mount)
            ):
                continue
            v = overlap(path, part)
            if v >= LIMIT:
                blocked[f"{key} / {label}"] = v
    print("Blocked:", blocked, flush=True)
    assert max(loading.values()) < LIMIT, loading
    return {
        "tested": list(paths),
        "blocked_mm3": blocked,
        "lower_screw_insertion_mm3": loading,
        "fit_after_MGN": sorted(after_mount),
        "fit_after_Keeper": sorted(clamp),
    }


def compare(parts: dict[str, Shape]) -> dict[str, object]:
    # Same inventory basis: printed solids only. The legacy export contains
    # one file for the two identical belt caps, and is in world coordinates.
    old = m.ROOT.parents[1] / "Archive/Redesign_Legacy/parts"
    names = [
        "X-Carriage",
        "tabs",
        *[
            "Theta-" + s
            for s in (
                "Barrel",
                "Cartridge",
                "FillerPlate",
                "HexClamp",
                "Pinion",
                "Retainer",
                "SpindleGear",
            )
        ],
    ]
    previous = [import_step(old / (n + ".step")) for n in names]
    previous.append(previous[1].translate((0, 30, 0)))

    def metrics(
        items: list[Solid], origin: float, spindle: float, motor: float
    ) -> dict[str, float]:
        weights = [s.volume for s in items]
        total = sum(weights)
        cg = (
            sum(
                w * (s.center().X if origin else s.center().Y)
                for w, s in zip(weights, items)
            )
            / total
            - origin
        )
        return {
            "count": len(items),
            "solid_pla_g": round(PLA * total, 3),
            "volume_mm3": round(total, 3),
            "cg_from_face_mm": round(cg, 3),
            "spindle_from_face_mm": spindle,
            "motor_from_face_mm": motor,
        }

    current = [m.one(parts[n]) for n in m.PRINT]
    before = metrics([m.one(p) for p in previous], 108.0, 43.4, 23.72)
    now = metrics(current, 0.0, m.Y, m.MOTOR_Y)
    # The tighter seven insert pilots retain about 0.1 g more solid PLA.
    assert now["solid_pla_g"] <= 60.1
    changes = {key: round(100 * (1 - now[key] / before[key]), 2) for key in before}
    x, y, z = dimensions(Compound(previous))
    before = {**before, "bbox_travel_normal_vertical_mm": [y, x, z]}
    now = {**now, "bbox_travel_normal_vertical_mm": dimensions(Compound(current))}
    return {"legacy": before, "optimal": now, "reduction_percent": changes}


def pinion_clamp(parts: dict[str, Shape], wheel_radius: float) -> dict[str, object]:
    bolt, nut = (parts[k].bounding_box() for k in ("Pin bolt", "Pin nut"))
    wall = m.PIN_EAR - m.PIN_BORE / 2 - m.TUNNEL_R
    protrusion = bolt.max.Y - nut.max.Y
    margins = {
        name: min(-bb.max.Z, bb.min.Z - m.PIN_BASE)
        for name, bb in (("head", bolt), ("nut", nut))
    }
    assert wall >= 1.5 and min(margins.values()) >= 0.6
    assert 0.5 <= protrusion <= 1 and m.FENCE_DEPTH >= nut.size.Y
    # The furthest lug point is on the outside corner of the rounded fence.
    # Intersect its cylinder with the taper that keeps the web clear of the Wheel.
    radius = (
        sqrt(
            (m.PIN_EAR + m.NUT_FLAT + m.FENCE_W - m.LUG_R) ** 2
            + (m.GRIP + m.FENCE_DEPTH - m.LUG_R) ** 2
        )
        + m.LUG_R
    )
    (sweep,) = m.pin_envelope().intersect(m.tube(2 * radius, m.PIN_BASE, 0)).solids()
    sweep = sweep.translate((m.MX, m.MOTOR_Y - m.Y, 0))
    for key in ("Pin bolt", "Pin nut"):
        assert abs(overlap(sweep, parts[key]) - volume(parts[key])) < LIMIT, key

    # Full tip/hex/bellows cylinders cover every spindle phase. Minimum centre
    # distance is at the inward slot stop; Bridge stays above the whole sweep.
    def gaps(dx: float) -> dict[str, float]:
        moved = sweep.translate((dx, 0, 0))
        result = {
            "Bridge": parts["Bridge"].bounding_box().min.Z - moved.bounding_box().max.Z
        }
        for key, r in (
            ("Wheel", wheel_radius),
            ("Festo", 13 / sqrt(3)),
            ("Bellows", 7.5),
        ):
            bounds = parts[key].bounding_box()
            result[key] = moved.distance_to(m.tube(2 * r, bounds.min.Z, bounds.max.Z))
        assert min(result.values()) > 0, result
        return {k: round(gap, 6) for k, gap in result.items()}

    return {
        "shaft_to_tunnel_ligament_mm": round(wall, 6),
        "axial_margins_mm": {k: round(h, 6) for k, h in margins.items()},
        "nut_thickness_mm": round(nut.size.Y, 6),
        "bolt_beyond_nut_mm": round(protrusion, 6),
        "sweep_radius_mm": round(radius, 6),
        "nominal_clearance_mm": gaps(0),
        "inward_stop_clearance_mm": gaps(-m.RANGE),
    }


def motion(parts: dict[str, Shape]) -> dict[str, object]:
    # One tooth pitch is the repeat period for the mesh. Check the full
    # non-axisymmetric clamp envelope independently of the tooth phase.
    axis = Axis((0, m.Y, 0), (0, 0, 1))
    pin_axis = Axis((m.MX, m.MOTOR_Y, 0), (0, 0, 1))
    gear = parts["Wheel"]
    pin = parts["Pinion"]
    hits = []
    for i in range(1, 8):
        step = 360 * i / 8
        hits.append(
            overlap(
                gear.rotate(axis, step / m.WHEEL),
                pin.rotate(pin_axis, -step / m.PINION),
            )
        )
    # Radius bound contains nut, head and both rounded lug corners.
    swing = m.SWING
    motor_gap = m.CD - 14 - m.RANGE - swing
    rear_gap = m.Y - m.WEB_T - swing
    swept = m.tube(2 * swing, m.CLAMP_LOW, m.END)
    fixed = {
        k: part
        for k, part in parts.items()
        if k.startswith(
            ("Bridge", "Yoke", "Keeper", "MGN", "Rack", "NEMA", "GT2", "2020")
        )
    }
    gaps = {name: part.distance_to(swept) for name, part in fixed.items()}
    assert min(motor_gap, *gaps.values()) >= 1, gaps
    motor_hits = {
        f"{motor} / {part} at {dx:+.1f}": overlap(
            parts[motor].translate((dx, 0, 0)), parts[part]
        )
        for dx in (-m.RANGE, m.RANGE)
        for motor in ("NEMA 0", "NEMA 1")
        for part in ("Bridge", "Keeper")
    }
    assert max(motor_hits.values()) < LIMIT, motor_hits
    head_gap = sqrt(2) * m.HALF_PITCH - 2.34 - m.MOD * (m.PINION / 2 + m.PIN_ADD)
    wheel_head_gap = (
        min(sqrt(x**2 + (y - m.Y) ** 2) for x, y in m.MOTOR_HOLES)
        - m.RANGE
        - 2.34
        - m.MOD * (m.WHEEL / 2 + 1)
    )
    assert min(motor_gap, rear_gap, head_gap, wheel_head_gap) > 0
    assert max(hits) < LIMIT, hits
    assert m.JOURNAL / 2 - m.SOCKET / sqrt(3) - 0.16 >= 1.6
    assert m.PCD / 2 - m.SEAT / 2 - 2.35 > 1.6
    return {
        "ratio": m.WHEEL / m.PINION,
        "pinion_clamp": pinion_clamp(parts, m.MOD * (m.WHEEL / 2 + 1)),
        "centre_mm": m.CD,
        "slot_half_travel_mm": m.RANGE,
        "clamp_sweep_radius_bound_mm": round(swing, 3),
        "minimum_motor_gap_mm": round(motor_gap, 3),
        "motor_slot_interferences_mm3": motor_hits,
        "flat_mast_gap_mm": round(rear_gap, 3),
        "minimum_mast_gap_mm": round(gaps["Bridge"], 3),
        "minimum_sweep_gap_mm": round(min(motor_gap, *gaps.values()), 3),
        "sweep_gaps_nominal_mm": {name: round(gap, 3) for name, gap in gaps.items()},
        "pinion_head_gap_mm": round(head_gap, 3),
        "wheel_head_gap_at_slot_limit_mm": round(wheel_head_gap, 3),
        "sampled_pitch_overlap_mm3": hits,
        "shaft_wall_at_lead_mm": round(m.JOURNAL / 2 - m.SOCKET / sqrt(3) - 0.16, 3),
        "nominal_bearing_radial_clearance_mm": [
            (m.ID - m.JOURNAL) / 2,
            (m.SEAT - m.OD) / 2,
        ],
    }


def clamp_geometry(parts: dict[str, Shape]) -> dict[str, object]:
    rack, yoke = parts["Rack"], parts["Yoke"]
    # Check the entire floor, not just a representative tooth section.
    floor = m.box(
        -m.LOCK_HALF,
        m.LOCK_HALF,
        m.BELT_Y - m.CHANNEL,
        m.BELT_Y + m.CHANNEL,
        m.RACK_LOW,
        m.RACK_LOW + m.BACKING,
    )
    assert m.BACKING >= 2.5 and abs(overlap(rack, floor) - floor.volume) < LIMIT
    tongue = m.box(
        -m.LOCK_HALF,
        m.LOCK_HALF,
        m.BELT_Y - m.BELT_HALF,
        m.BELT_Y + m.BELT_HALF,
        m.BACK_Z,
        m.RACK_TOP,
    )
    assert abs(overlap(yoke, tongue) - tongue.volume) < LIMIT
    # A pair of equal normal forces must have zero lever arm about each
    # belt end. Test actual screw positions as well as full-width contact.
    posts = [parts[f"Rack screw {i}"].bounding_box().center() for i in range(4)]
    offsets = []
    for x in (-m.POST, m.POST):
        pair = sorted(p.Y - m.BELT_Y for p in posts if abs(p.X - x) < 1e-4)
        assert len(pair) == 2 and pair[0] < -m.CHANNEL and pair[1] > m.CHANNEL
        offsets.append(sum(pair) / 2)
    assert max(map(abs, offsets)) < 1e-5
    for end in ("left", "right"):
        belt = parts["GT2 " + end]
        assert belt.distance_to(yoke) < 1e-5 and belt.distance_to(rack) < 1e-5
    assert rack.distance_to(yoke) < 1e-5
    screw_tips = [parts[f"Rack screw {i}"].bounding_box().min.Z for i in range(4)]
    assert min(screw_tips) > rack.bounding_box().min.Z
    assert m.RACK_TOP - max(screw_tips) >= m.INSERT
    keeper_reach = [
        m.TOP - parts[f"Keeper screw {i}"].bounding_box().min.Z
        for i in range(len(m.TABS))
    ]
    assert min(keeper_reach) >= m.INSERT
    tip_gap = m.KEEPER_DEPTH - max(keeper_reach)
    assert tip_gap >= 0.8 - 1e-5
    return {
        "keeper_screw_reach_mm": round(min(keeper_reach), 6),
        "keeper_tip_clearance_mm": round(tip_gap, 6),
        "insert_engagement_mm": m.INSERT,
        "yoke_deck_mm": m.YOKE_DECK,
        "screw_reach_mm": m.RACK_TOP - max(screw_tips),
        "screw_tip_above_rack_bottom_mm": min(screw_tips) - rack.bounding_box().min.Z,
        "backing_mm": m.BACKING,
        "width_mm": 2 * m.BELT_HALF,
        "installed_squeeze_mm": m.SQUEEZE,
        "side_clearance_mm": m.CHANNEL - m.BELT_HALF,
        "equal_force_eccentricity_mm": [round(value, 6) for value in offsets],
        "post_spacing_across_mm": 2 * m.SPAN,
        "post_spacing_along_mm": 2 * m.POST,
        "minimum_insert_ligament_mm": min(m.EAR_R, m.SPAN - m.CHANNEL)
        - m.INSERT_OD / 2,
    }


def keepout(stock: Shape, shift: float) -> dict[str, object]:
    center = m.WORLD[1] + shift
    lo, hi = center - m.LOCK_HALF, center + m.LOCK_HALF
    bottom = m.WORLD[2] + m.RACK_LOW
    guard_top = m.WORLD[2] + m.YOKE_TOP + 3  # M3 cap height
    band = m.box(60, 100, lo, hi, bottom, guard_top)
    local = stock.intersect(band).solids()
    bounds = stock.bounding_box()
    posts = []
    for dx, dy in m.RACK_HOLES:
        x, y = m.WORLD[0] + dy, center - dx
        # Include the full insert boss diameter and screw head, not just the axis.
        guard = m.tube(2 * m.EAR_R, bottom, guard_top, x, y)
        gap = guard.distance_to(stock)
        assert gap > 0 and overlap(stock, guard) < LIMIT
        posts.append({"x_mm": x, "y_mm": y, "clearance_mm": round(gap, 6)})
    return {
        "stock_min_mm": list(bounds.min),
        "stock_max_mm": list(bounds.max),
        "y_separation_mm": round(max(0, bounds.min.Y - hi, lo - bounds.max.Y), 6),
        "audit_min_mm": list(band.bounding_box().min),
        "audit_max_mm": list(band.bounding_box().max),
        "local_stock": [
            {"min_mm": list(s.bounding_box().min), "max_mm": list(s.bounding_box().max)}
            for s in local
        ],
        "guard_diameter_mm": 2 * m.EAR_R,
        "guard_top_mm": guard_top,
        "posts": posts,
    }


def travel(installed: dict[str, Shape]) -> dict[str, object]:
    from Hardware.CAD.Archive.Redesign_Legacy.xcarriage_v2 import _mates, p
    from Hardware.CAD.Production.Frame.xidler_v2 import Y as idler_y

    mates = _mates()
    tools = {
        key: part for key, part in installed.items() if key not in ("2020", "MGN12")
    }
    tests = {}
    guards = {}
    # Solid, unrelieved block for the endpoint keep-out; threaded holes and
    # the rail relief must not mask a collision with either carriage print.
    bounds = installed["MGN12H"].bounding_box()
    assert dimensions(installed["MGN12H"]) == [10.0, 45.4, 27.0]
    envelope = Solid.make_box(10, 45.4, 27, Plane(origin=bounds.min))
    envelope_hits = {name: overlap(envelope, installed[name]) for name in m.PRINT}

    def check(name: str, stock: Shape, shift: float, nominal: bool) -> None:
        results = {}
        q = stock.bounding_box()
        for label, item in tools.items():
            if nominal and label == "MGN12H":
                continue
            # The supplied C block has the wrong pitch. Against its envelope
            # only, exclude the thread portion inside the mounting face.
            if name.startswith("mgn12c") and label.startswith("MGN screw"):
                item = m.one(item.cut(m.box(90, 108, 60, 130, 0, 70)))
            moved = item.translate((0, shift, 0)) if shift else item
            b = moved.bounding_box()
            separate = any(
                max(a, c) >= min(d, e) for a, d, c, e in zip(b.min, b.max, q.min, q.max)
            )
            results[label] = 0.0 if separate else overlap(moved, stock)
        peak = max(results.values())
        print(name, shift, peak, flush=True)
        assert peak <= LIMIT, (name, results)
        tests[name] = {"shift_y_mm": shift, "max_mm3": peak, "overlaps_mm3": results}

    for part in mates:
        check(part.label, part, 0.0, True)
    for shift, names in zip(
        p.X_TRAVEL_Y,
        [("ZGantry", "X-StepperMount"), ("X-Idler-Housing", "X-Idler-Slider")],
    ):
        for name in names:
            stock = import_step(p.PARTS / (name + ".step"))
            check(name, stock, shift, False)
            guards[name] = keepout(stock, shift)
            envelope_hits[name] = overlap(envelope.translate((0, shift, 0)), stock)
    assert max(envelope_hits.values()) <= LIMIT, envelope_hits
    boom = next(s for s in mates if s.label.startswith("20x20"))
    low = installed["Rack"].bounding_box().min.Z
    belt = installed["GT2 left"].bounding_box()
    pitch = belt.max.Z - (m.BACK - m.SQUEEZE) / 2
    lip = installed["Bellows"].bounding_box().min.Z
    clear = min(installed[n].bounding_box().min.Z for n in m.PRINT) - lip
    lip_gap = (
        min(
            part.bounding_box().min.Z
            for name, part in installed.items()
            if name != "Bellows"
        )
        - lip
    )
    gap = low - boom.bounding_box().max.Z
    assert abs(belt.center().X - p.BELT_X) < 1e-5 and gap >= 2.0
    assert installed["Rack"].distance_to(boom) >= 2.0
    # Fixed upper-tangent references, not a routed belt. Measure from the
    # outer edges of the seats, not the carriage centre or the screw axes.
    rise = pitch - 32.99
    entry = []
    for shift in p.X_TRAVEL_Y:
        center = m.WORLD[1] + shift
        for end, run in (
            ("motor", center - m.LOCK_HALF - p.X_AXIS_Y),
            ("idler", idler_y - center - m.LOCK_HALF),
        ):
            assert run > 0
            entry.append(
                {
                    "shift_y_mm": shift,
                    "end": end,
                    "run_mm": run,
                    "angle_deg": degrees(atan2(rise, run)),
                }
            )
    assert m.RACK_TOP + m.WORLD[2] > p.X_BLOCK_TOP + p.FIT and lip_gap >= 10
    assert m.FLOOR + m.WORLD[2] >= 10 and m.TOP + m.WORLD[2] <= 36
    return {
        "mates": tests,
        "clamp_keepouts": guards,
        "solid_MGN12H_envelope": {
            "bbox_mm": dimensions(envelope),
            "overlaps_mm3": envelope_hits,
        },
        "belt_x_mm": belt.center().X,
        "rack_bottom_z_mm": low,
        "boom_gap_mm": gap,
        "rack_top_z_mm": installed["Rack"].bounding_box().max.Z,
        "yoke_top_z_mm": installed["Yoke"].bounding_box().max.Z,
        "soffit_above_block_top_mm": m.RACK_TOP + m.WORLD[2] - p.X_BLOCK_TOP,
        "rack_to_solid_block_mm": installed["Rack"].distance_to(envelope),
        "belt_back_z_mm": belt.max.Z,
        "belt_tooth_min_z_mm": belt.min.Z,
        "backing_mid_z_mm": pitch,
        "offset_from_32_99_mm": rise,
        "entry_to_fixed_32_99_tangent": entry,
        "bridge_soffit_z_mm": m.RACK_TOP + m.WORLD[2],
        "lip_z_mm": lip,
        "lip_below_prints_mm": clear,
        "lip_below_hardware_mm": lip_gap,
        "stock_note": "mgn12c envelope excludes buried MGN screw threads only; MGN12H checks include threads.",
    }


def main() -> None:
    m.PARTS.mkdir(exist_ok=True)
    parts = m.assembly()
    pinion_only = "--pinion-only" in sys.argv
    records = {
        n: write_part(n, parts[n], export=not pinion_only or n == "Pinion")
        for n in m.PRINT
    }
    installed = {name: m.world(part) for name, part in parts.items()}
    external = travel(installed)
    assembly = check_step(Compound(children=list(installed.values())), m.ARCHIVE / m.ASM.name)
    report = {
        "parts": records,
        "assembly": assembly,
        "clamp": clamp_geometry(parts),
        "world_travel": external,
        "interference": interference(parts),
        "access": access(parts),
        "motion": motion(parts),
        "printed_comparison": compare(parts),
    }
    print(report["printed_comparison"], flush=True)
    report["augura"] = {n: dfm(n) for n in m.PRINT}
    (m.ARCHIVE / "verification_report.json").write_text(
        json.dumps(report, indent=2) + "\n", encoding="utf-8"
    )
    assert (
        not report["interference"]["unintended"] and not report["access"]["blocked_mm3"]
    )


if __name__ == "__main__":
    main()
