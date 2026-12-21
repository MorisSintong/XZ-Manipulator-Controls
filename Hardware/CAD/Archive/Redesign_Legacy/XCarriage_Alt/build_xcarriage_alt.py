"""Side-built carriage, flat spindle seat and short-bolt rotary kit.

Run from workspace root with the CAD interpreter:
    python -m Hardware.CAD.Archive.Redesign_Legacy.XCarriage_Alt.build_xcarriage_alt

+Y is build direction for the carriage. Assemble the four M3x8 rail screws
before the motor. Use two inverted keepers, each secured with two M3x10s.
The stationary case uses three M3x10 through short top ears, then three
M3x8 from below through the clocked retainer. No long through-studs.
"""

from __future__ import annotations

import json
from itertools import product
from math import cos, hypot, isclose, radians, sin
from pathlib import Path

import trimesh
from build123d import (
    Axis,
    Color,
    Edge,
    Face,
    GeomType,
    Plane,
    Solid,
    Wire,
    export_stl,
    import_step,
)

from Hardware.CAD.Archive.Redesign_Legacy import theta_head_v2 as head
from Hardware.CAD.Archive.Redesign_Legacy import xcarriage_v2 as old
from Hardware.CAD.Archive.Redesign_Legacy.build_redesign import (
    bed_down,
    box,
    checked_step,
    finish,
    xy,
    xz,
    zhole,
)
from Hardware.CAD.Production.Frame import assembly_params as p

OUT = Path(__file__).resolve().parent
BACK, WEB, BASE = p.X_BLOCK_FACE, 4.0, p.PAYLOAD_Z
FRONT = BACK + WEB
BED, END = p.TAB_Y[0] - 7.2, p.TAB_Y[1] + 7.2
TIP, TAIL = p.SPINDLE[0] + 12.0, p.NEMA11[1] + 19.6
MOTOR_EDGE = p.NEMA11[0] + 16.0
THICK = head.DECK  # no filler or recess: M3x8 engages 3 mm into the cartridge
DECK = BASE + THICK
PILOT, LAND = p.NEMA11_D + 2 * p.FIT, 2.0
SHELF, STOP, LANE = p.BELT_FLOOR, old.STOP, old.LANE
SHOULDER, BREAK = p.X_BLOCK_TOP + 0.45, 0.65
MGN_D, CUP_D, MOTOR_D = 3.5, 3.25, 2.85
ROOT, CHEEK = 5.1, 8.3
NOSE_RADIUS, HEEL_RADIUS = 6.0, 4.0
OUTER_TOE, OUTER_RISE = TIP - 10.6, STOP - 4.8
DRIVER_GAP, WEB_RUN = 3.5, 11.2
SPINE_LIFT, RELIEF_DEPTH = 1.0, 1.15
WAIST, SCALLOP_R = 2.6, 12.0
PAD_BLEND, RIM_BEVEL = 1.8, 0.65
GRIP_RADIUS, GRIP_DEPTH, GRIP_LAND = 7.0, 1.8, 2.4
RAMP_RATIO = 1.1  # margin for faceting on nominally 45-degree slopes
# Align the near motor head counterbore tangent with the rear guide hole.
MOTOR_HEAD = MGN_D + 2 * (p.NEMA11[1] - p.NEMA11_R - p.X_BLOCK_Y[1])
CASE_R, EAR_H, RET_CLOCK = 18.15, 5.6, 54.0
CLAMP_GRIP = 3.45


def roof(
    x: float, y: float, lo: float, hi: float, d: float, *, axial: bool = False
) -> Solid:
    """Preserve the circular register below two tangent, printable roof facets."""
    r = d / 2
    angle = radians(50)
    dx, dy = r * sin(angle), r * cos(angle)
    # A tangent roof avoids replacing the seat with a loose diamond.
    a, b, c = (x - dx, y + dy, lo), (x + dx, y + dy, lo), (x, y + r / cos(angle), lo)
    arc = Edge.make_three_point_arc(a, (x, y - r, lo), b)
    tool = Solid.extrude(
        Face(Wire([arc, Edge.make_line(b, c), Edge.make_line(c, a)])), (0, 0, hi - lo)
    )
    return tool.rotate(Axis.Y, 90) if axial else tool


def _sweep(y: float, width: float, toe: float, crown: float, tension: float) -> Solid:
    """Cubic tangent to both lands; extrusion runs along the print direction."""
    heel, top, end = (FRONT, y, DECK), (FRONT, y, crown), (toe, y, DECK)
    span = Edge.make_bezier(
        top,
        (FRONT, y, crown - tension * (crown - DECK)),
        (toe - tension * (toe - FRONT), y, DECK),
        end,
    )
    outline = Wire([Edge.make_line(heel, top), span, Edge.make_line(end, heel)])
    return Solid.extrude(Face(outline), (0, width, 0))


def saddle() -> Solid:
    # Compact C-section; outside corners are continuous along the print axis.
    section = xz(
        BED,
        END,
        (old.EDGE, SHELF),
        (96, SHELF),
        (97.5, SHOULDER),
        (BACK, SHOULDER),
        (BACK, DECK),
        (FRONT, DECK),
        (FRONT, STOP + SPINE_LIFT),
        (98, STOP + SPINE_LIFT),
        (96.5, STOP),
        (old.EDGE, STOP),
    )
    section = section.fillet(
        3.0,
        [
            e
            for e in section.edges().filter_by(Axis.Y)
            if e.center().X > FRONT - 0.01 and e.center().Z > STOP - 0.01
        ],
    )
    section = section.fillet(
        1.8,
        [
            e
            for e in section.edges().filter_by(Axis.Y)
            if e.center().X < old.EDGE + 0.01
        ],
    )
    # Flat spindle land takes the cartridge directly. The underside stays at the
    # original Z, so the spindle, hose, gears and working lip need no re-datum.
    plate = xy(
        BASE,
        DECK,
        (BACK, BED),
        (TIP - 9, BED),
        (TIP, BED + 13),
        (TIP, p.SPINDLE[1] + 8),
        (MOTOR_EDGE, p.NEMA11[1] + 2),
        (MOTOR_EDGE, TAIL),
        (BACK, TAIL),
    )
    plate = plate.fillet(
        NOSE_RADIUS,
        [
            e
            for e in plate.edges().filter_by(Axis.Z)
            if e.center().Y > BED + 1 and e.center().X > BACK + 1
        ],
    )
    # Carry both bevels around the entire outboard tangent chain, stopping
    # short of the motor face and the square locating corner at the block.
    plate = plate.chamfer(
        BREAK,
        None,
        [e for e in plate.edges().filter_by(Axis.Y) if e.center().X > TIP - 0.01],
    )
    (body,) = section.fuse(plate).clean().solids()
    roots = [
        e
        for e in body.edges().filter_by(Axis.Y)
        if abs(e.center().X - FRONT) < 1e-4 and abs(e.center().Z - DECK) < 1e-4
    ]
    body = body.fillet(ROOT, roots)
    heel = [
        e
        for e in body.edges().filter_by(Axis.Y)
        if abs(e.center().X - BACK) < 1e-4 and abs(e.center().Z - BASE) < 1e-4
    ]
    body = body.fillet(HEEL_RADIUS, heel)
    cheek = _sweep(BED, CHEEK, OUTER_TOE, OUTER_RISE, 0.31)
    start, stop = p.X_BLOCK_Y[0] + DRIVER_GAP, p.X_BLOCK_Y[1] - DRIVER_GAP
    toe = FRONT + WEB_RUN
    web = _sweep(start, stop - start, toe, 36.0, 0.32)
    # Grow the web laterally beneath the arch at less than one mm per mm.
    mask = xy(BASE, STOP, (FRONT, start), (toe, stop - 1.4), (toe, stop), (FRONT, stop))
    (brace,) = (web & mask).solids()
    (body,) = body.fuse(cheek, brace).clean().solids()
    foot = min(body.faces().filter_by(Axis.Y), key=lambda f: f.center().Y)
    (relieved,) = body.chamfer(
        BREAK,
        BREAK * RAMP_RATIO,
        [e for e in foot.edges() if e.center().X < OUTER_TOE],
        foot,
    ).solids()
    return relieved


def carriage() -> Solid:
    # Open channel on the unloaded spine, with a self-supporting run-out.
    floor = STOP + SPINE_LIFT - RELIEF_DEPTH
    recess = box(99, 107.5, BED + 5, END - 5, floor, STOP + SPINE_LIFT + 1)
    (recess,) = recess.fillet(4, recess.edges().filter_by(Axis.Z)).solids()
    (recess,) = recess.chamfer(
        RELIEF_DEPTH * RAMP_RATIO,
        RELIEF_DEPTH,
        head.edges_at(recess, floor),
        min(recess.faces().filter_by(Axis.Z), key=lambda f: f.center().Z),
    ).solids()
    # Between keeper seats a shallow circular waist turns back at <1:1.
    waist = zhole(
        old.EDGE + WAIST - SCALLOP_R,
        sum(p.TAB_Y) / 2,
        SHELF - 1,
        STOP + 1,
        2 * SCALLOP_R,
    )
    cuts = [
        recess,
        waist,
        old._lane(),
        roof(*p.SPINDLE, BASE - 1, DECK + 1, 8.0),
        roof(*p.NEMA11, BASE - 1, DECK + 1, 6.6),
        roof(*p.NEMA11, DECK - 2.35, DECK + 1, PILOT),
    ]
    for y, z in product(p.X_BLOCK_Y, (p.X_BLOCK_Z[0], p.X_BLOCK_Z[0] + 20)):
        cuts.append(roof(-z, y, BACK - 1, FRONT + 1, MGN_D, axial=True))
    for x, y in product(old.PILOT_X, p.TAB_Y):
        cuts.append(roof(x, y, STOP - old.PILOT_DEPTH, STOP + 1, old.PILOT_D))
    for x, y in p.CUP_HOLES:
        cuts.append(roof(x, y, BASE - 1, DECK + 1, CUP_D))
    for a, b in product(p.SIGNS, repeat=2):
        x, y = p.NEMA11[0] + a * p.NEMA11_R, p.NEMA11[1] + b * p.NEMA11_R
        cuts.extend(
            [
                roof(x, y, BASE - 1, DECK + 1, MOTOR_D),
                roof(x, y, BASE - 1, DECK - LAND, MOTOR_HEAD),
            ]
        )
    body = finish(saddle(), [], cuts)
    body.label, body.color = "XCarriage_Alt", Color(head.TEAL)
    return body


def case() -> Solid:
    """Clock the two patterns so that all six screws remain independently accessible."""
    top, low = head.BARREL_TOP, head.RING_TOP
    rim = head.cyl(CASE_R * 2, low, top)
    additions: list[Solid] = []
    holes = [
        head.cyl(head.RACE_OPENING, low - 1, top + 1),
        head.cyl(head.SEAT, low - 1, head.BEARING_TOP),
        Solid.make_cone(
            head.SEAT / 2 + 0.5, head.SEAT / 2, 0.5, Plane(origin=(0, 0, low))
        ),
    ]
    for a in head.POST_ANGLES:
        for angle, start, d in (
            (a, top - EAR_H, head.CLEAR),
            (a + RET_CLOCK, low, head.PILOT),
        ):
            x, y = head.polar(head.POST_PCD / 2, angle)
            # The lower lugs run all the way to the print bed at the top face.
            pad = box(
                15, head.POST_PCD / 2, -head.ARM_R, head.ARM_R, start, top
            ).rotate(Axis.Z, angle)
            additions.extend([pad, zhole(x, y, start, top, 2 * head.ARM_R)])
            holes.append(
                zhole(
                    x,
                    y,
                    start - 1,
                    top + 1 if start > low else low + head.POST_DEPTH,
                    d,
                )
            )
    (blank,) = rim.fuse(*additions).clean().solids()
    roots = [
        e
        for e in blank.edges().filter_by(Axis.Z)
        if isclose(hypot(e.center().X, e.center().Y), CASE_R, abs_tol=1e-5)
    ]
    (blank,) = blank.fillet(PAD_BLEND, roots).solids()
    (blank,) = blank.chamfer(RIM_BEVEL, None, head.edges_at(blank, top)).solids()
    return finish(blank, [], holes)


def _cartridge() -> Solid:
    # Register the three pads on flat lands; mirror the case edge break.
    cap = head.cartridge()
    outside = [
        e
        for e in head.edges_at(cap, head.BARREL_TOP)
        if e.geom_type == GeomType.CIRCLE and isclose(e.radius, head.POST_R)
    ]
    (cap,) = cap.chamfer(RIM_BEVEL, None, outside).solids()
    return cap


def _keeper() -> Solid:
    # Two shallow thumb scallops, clear of the tongue and screw bearing lands.
    cap = old.tab()
    y = p.TAB_Y[0]
    reliefs: list[Solid] = []
    for side in p.SIGNS:
        center = y + side * (old.CAP_HALF + GRIP_RADIUS - GRIP_DEPTH)
        z = STOP + GRIP_LAND
        tool = zhole(old.X, center, z, old.CAP_TOP + 1, 2 * GRIP_RADIUS)
        (tool,) = tool.chamfer(GRIP_DEPTH + 0.2, None, head.edges_at(tool, z)).solids()
        reliefs.append(tool)
    return finish(cap, [], reliefs)


def short_hub(pin: bool) -> Solid:
    """Retain the certified involutes and journal; shorten the pinch ears for M3x10."""
    name = "Pinion" if pin else "HexClamp"
    (part,) = head.local(import_step(p.LEGACY / f"parts/Theta-{name}.step")).solids()
    x = head.DISTANCE + head.PINCH_X if pin else head.CLAMP_X
    lo, hi = (
        (head.GEAR_TOP, head.HUB_TOP) if pin else (head.COLLAR_END, head.COLLAR_TOP)
    )
    # Nut fence begins beyond the nut flat. Do not shave the shaft/journal.
    start = x - 3.1
    tools = [
        box(start, x + 5, -9, -CLAMP_GRIP, lo, hi + 0.1),
        box(start, x + 2.9, CLAMP_GRIP, 9, lo, hi + 0.1),
    ]
    hub = finish(part, [], tools)
    if not pin:
        arcs = [
            e
            for e in head.edges_at(hub, hi)
            if e.geom_type == GeomType.CIRCLE and isclose(e.radius, head.CLAMP_OD / 2)
        ]
        (hub,) = hub.chamfer(RIM_BEVEL, None, arcs).solids()
    return hub


def designs() -> dict[str, tuple[Solid, str]]:
    return {
        "XCarriage_Alt": (carriage(), "-Y"),
        "Keeper": (_keeper(), "+Z"),
        "Cartridge": (head.world(_cartridge()), "+Z"),
        "BearingCase": (head.world(case()), "+Z"),
        "Retainer": (
            head.world(head.bearing_plate(True).rotate(Axis.Z, RET_CLOCK)),
            "-Z",
        ),
        "SpindleGear": (head.world(head.spindle(head.gear_blank())), "+Z"),
        "Pinion": (head.world(short_hub(True)), "-Z"),
        "HexClamp": (head.world(short_hub(False)), "-Z"),
    }


def export(name: str, part: Solid, face: str) -> dict[str, object]:
    assert part.is_valid and len(part.solids()) == 1
    bed = bed_down(part, face)
    checked_step(part, OUT / f"{name}.step")
    print_dir = OUT / "parts_print"
    print_dir.mkdir(exist_ok=True)
    checked_step(bed, print_dir / f"{name}_print.step")
    path = OUT / f"{name}.stl"
    if not export_stl(bed, path, tolerance=0.025, angular_tolerance=0.08):
        raise OSError(path)
    mesh = trimesh.load_mesh(path)
    assert mesh.is_watertight and mesh.is_winding_consistent and mesh.is_volume
    assert isclose(mesh.volume, part.volume, rel_tol=0.002)
    if name == "XCarriage_Alt":
        # Exclude only triangles on the bed. Allow float32 STL rounding.
        off_bed = mesh.triangles_center[:, 2] > 1e-4
        assert mesh.face_normals[off_bed, 2].min() >= -cos(radians(45)) - 1e-6
    return {
        "volume_mm3": part.volume,
        "mass_g": part.volume * p.PLA_G_CM3 / 1000,
        "size_mm": tuple(part.bounding_box().size),
        "bed_face": face,
        "solids": 1,
        "valid": True,
        "watertight": True,
        "consistent_winding": True,
        "mesh_volume_mm3": float(mesh.volume),
    }


if __name__ == "__main__":
    metrics: dict[str, dict[str, object]] = {}
    for stem, (solid, orientation) in designs().items():
        metrics[stem] = export(stem, solid, orientation)
        print(stem, metrics[stem], flush=True)
    _ = (OUT / "geometry.json").write_text(
        json.dumps(metrics, indent=2), encoding="utf-8"
    )
