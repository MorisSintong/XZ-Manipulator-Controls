"""Keyed 4040 head and KFL08 bridge. Run as Hardware.CAD.Production.Frame.ztop_v2."""

from __future__ import annotations

import json
from math import asin, cos, isclose, sin, sqrt

import numpy as np
from build123d import (
    Axis,
    Color,
    Compound,
    Edge,
    Face,
    GeomType,
    Plane,
    Pos,
    RegularPolygon,
    Shape,
    Solid,
    Wire,
    export_step,
    import_step,
)

from Hardware.CAD.Archive.Redesign_Legacy.build_redesign import (
    box,
    export_part,
    reflected,
    xz,
    zhole,
)
from Hardware.CAD.Production.Frame import assembly_params as p
from Hardware.CAD.Production.Frame.audit_baseline import transform_shape

BASE, BED = p.POST_TOP, p.CAP_TOP
# The audited flange and the legacy cap are both 0.05 mm behind the screw.
FLANGE_X = p.SCREW_X - 0.05
EAR_Y = max(p.BEARING_Y)
LAND = BED - p.BEARING_BASE.grip
BORE = 16.0
NUT_AF, NUT_ENTRY, NUT_WALL = 8.25, 0.4, 2.0
# Leave two full millimetres between the hex entry and the perimeter break.
BORDER = 2.8
NOSE_R, EAR_R = 13.5 + BORDER, 5.5 + BORDER
CAP = p.POST_R + 1.0
FLANK = EAR_Y + EAR_R
CORNER, BREAK, LEAD = 4.0, 0.8, 0.5
RIM_START, RIM_END, RUNOUT = 23.8, FLANGE_X - 11.0, 3.2
INNER, OUTER = p.HGH_HALF + 1.25, 22.85
RETURN_Y, STEP_X = p.POST_R + 0.15, p.POST_R + 2.0
TURN_R, EDGE_R = 1.6, 2.0
LOW = BASE - 23.0
RIB_PROFILE = ((9, BASE), (9, BASE - 12), (21, LOW), (30, LOW), (52, BASE - 8), (52, BASE))
KEY_START, KEY_DEPTH = 10.6, 4.4
RAIL_MARGIN, ROOF = 2.0, p.RAIL_TOP + 0.6
STUB = 65.0


def _near(a: float, b: float) -> bool:
    return isclose(a, b, abs_tol=1e-5)


def _outline() -> Solid:
    angle = asin((NOSE_R - EAR_R) / EAR_Y)

    def at(x: float, y: float) -> tuple[float, float, float]:
        return x, y, LOW - 1

    rear, shoulder = at(-CAP, CAP), at(-3, CAP)
    root, end = at(19, FLANK), at(32, FLANK)
    ear = at(FLANGE_X, FLANK)
    tangent = at(FLANGE_X + EAR_R * cos(angle), EAR_Y + EAR_R * sin(angle))
    nose = at(FLANGE_X + NOSE_R * cos(angle), NOSE_R * sin(angle))
    half = [
        Edge.make_line(rear, shoulder),
        Edge.make_bezier(shoulder, at(6, CAP), at(11, FLANK), root),
        Edge.make_line(root, end),
        Edge.make_bezier(end, at(41, FLANK), at(43, 18.0), at(54, FLANK), ear),
        Edge.make_three_point_arc(ear, at(FLANGE_X + EAR_R * 0.6, EAR_Y + EAR_R * 0.8), tangent),
        Edge.make_line(tangent, nose),
    ]
    front = Edge.make_three_point_arc(nose, at(FLANGE_X + NOSE_R, 0), at(nose[0], -nose[1]))
    back = Edge.make_line(rear, at(-CAP, -CAP))
    rim = Wire([*half, front, *(e.mirror(Plane.XZ) for e in half), back])
    blank = Solid.extrude(Face(rim), (0, 0, BED - LOW + 1))
    blank, = blank.fillet(CORNER, [e for e in blank.edges().filter_by(Axis.Z)
                                   if _near(e.center().X, -CAP)]).solids()
    return blank


def _plate() -> Solid:
    # Preserve the cap's interrupted underside chamfer. The temporary land
    # carries the edge break below the trim plane between the two runouts.
    width = FLANK + 1
    land = box(RIM_START, RIM_END, -width, width, LOW, BASE)
    slab = box(-CAP - 1, FLANGE_X + NOSE_R + 1, -width, width, BASE, BED)
    mold, = slab.fuse(land).clean().solids()
    roots = [e for e in mold.edges().filter_by(Axis.Y) if _near(e.center().Z, BASE)
             and any(_near(e.center().X, x) for x in (RIM_START, RIM_END))]
    mold, = mold.fillet(RUNOUT, roots).solids()
    blank, = _outline().intersect(mold).solids()
    rim = [e for e in blank.edges().filter_by(Axis.Y) if _near(e.center().X, -CAP)]
    nose = [e for e in blank.edges().filter_by(GeomType.CIRCLE)
            if _near(e.radius, NOSE_R) and _near(e.center().Z, BASE)]
    blank, = blank.chamfer(BREAK, None, rim + nose).solids()
    plate, = blank.intersect(slab).solids()
    return plate


def _rib() -> Solid:
    # Carry the web back past the front bolts, leaving a slip fit beside
    # the post. The tapered lower contour prints from the +Z face down.
    rib = xz(INNER, OUTER, *RIB_PROFILE)
    relief = box(-CAP, STEP_X, INNER - 1, RETURN_Y, LOW - 1, BASE + 1)
    rib, = rib.cut(relief).clean().solids()
    turn = [e for e in rib.edges().filter_by(Axis.Z)
            if _near(e.center().X, STEP_X) and _near(e.center().Y, RETURN_Y)]
    rib, = rib.fillet(TURN_R, turn).solids()
    lower = [e for e in rib.edges().filter_by(Axis.Y)
             if not _near(e.center().Z, BASE) and not _near(e.center().X, STEP_X)]
    rib, = rib.fillet(EDGE_R, lower).solids()
    return rib


def _key() -> Solid:
    # The 8.3 mm slot mouths, not the bolt shanks, locate the head in XY.
    key = box(-p.SLOT_R, p.SLOT_R, KEY_START, p.SLOT_TIP, BASE - KEY_DEPTH, BASE)
    key = key.fillet(1.4, key.edges().filter_by(Axis.Z))
    key, = key.chamfer(BREAK, None, key.faces().sort_by(Axis.Z)[0].edges()).solids()
    return key


def top_cap() -> Solid:
    key = _key()
    # Leave the fourth slot free on the side carrying the linear rail.
    part, = _plate().fuse(*reflected(_rib()), *reflected(key), key.rotate(Axis.Z, 90)).clean().solids()
    a, b = p.RAIL_X
    width = p.RAIL_R + RAIL_MARGIN
    rail = box(a - RAIL_MARGIN, b + RAIL_MARGIN, -width, width, BASE - 1, ROOF)
    rail = rail.fillet(2.5, rail.edges().filter_by(Axis.Z))
    rail = rail.fillet(LEAD, rail.faces().sort_by(Axis.Z)[-1].edges())
    bores = [(x, y, p.COLUMN.diameter) for x, y in p.POST_TAPS]
    bores += [(FLANGE_X, y, p.BEARING_BASE.diameter) for y in p.BEARING_Y]
    bores.append((p.SCREW_X, 0, BORE))
    tools = [zhole(x, y, BASE - 1, BED + 1, d) for x, y, d in bores]
    # X-parallel flats capture the 8 mm DIN 934 nuts. Their lower millimetre
    # remains proud so a 4 mm nut bears directly on the Z153 seat.
    hexagon = RegularPolygon(NUT_AF / 2, 6, major_radius=False)
    pocket = Solid.extrude(hexagon.face(), (0, 0, LAND - BASE))
    seats = [Pos(FLANGE_X, y, BASE) * pocket for y in p.BEARING_Y]
    part, = part.cut(rail, *tools, *seats).clean().solids()
    mouths = [e for e in part.edges().filter_by(GeomType.LINE)
              if _near(e.center().Z, BASE) and _near(e.length, NUT_AF / sqrt(3))
              and abs(e.center().X - FLANGE_X) < NUT_AF / 2]
    assert len(mouths) == 6 * p.BEARING_BASE.count
    part, = part.chamfer(NUT_ENTRY, None, mouths).solids()
    leads = [e for e in part.edges().filter_by(GeomType.CIRCLE)
             if _near(e.center().Z, BED) and any(_near(e.radius, d/2) for _, _, d in bores)]
    part, = part.chamfer(LEAD, None, leads).solids()
    part.label = 'ZaxisTopMount'
    part.color = Color(0.13, 0.51, 0.62)
    return part


def _mates() -> tuple[list[Shape], list[Shape]]:
    colors = {'4040 ': (0.64, 0.69, 0.76), '6709K302': (0.39, 0.46, 0.54),
              'Z-Rod-Bearing.stp': (0.78, 0.81, 0.84), '97783A180': (0.73, 0.54, 0.27)}
    mates: list[Shape] = []
    moving: list[Shape] = []
    for item in json.loads(p.AUDIT.read_text(encoding='utf-8'))['parts']:
        file = item['file']
        if file.startswith('6709K12'):
            carriage = transform_shape(import_step(p.source_step(file)), np.array(item['matrix']))
            carriage.label = 'HGH15'
            moving.append(carriage)
            continue
        if not file.startswith(tuple(colors)):
            continue
        key = next(k for k in colors if file.startswith(k))
        if key == '97783A180':
            mate = zhole(p.SCREW_X, 0, item['bbox_min'][2], item['bbox_max'][2], 2 * p.SCREW_R)
        else:
            mate = transform_shape(import_step(p.source_step(file)), np.array(item['matrix']))
        if key == '4040 ':
            end = max(mate.faces().filter_by(Axis.Z), key=lambda f: f.center().Z)
            mate = Solid.extrude(end, (0, 0, -STUB))
        mate.label = key.strip()
        mate.color = Color(*colors[key])
        mates.append(mate)
    assert len(mates) == len(colors) and len(moving) == 1
    gantry = import_step(p.PARTS / 'ZGantry.step')
    gantry.label = 'ZGantry'
    moving.append(gantry)
    return mates, [mate.translate((0, 0, max(p.Z_TRAVEL))) for mate in moving]


def main() -> None:
    part = top_cap()
    assert part.is_valid and len(part.solids()) == 1
    assert 25 <= part.volume * p.PLA_G_CM3 / 1000 <= 38
    assert min(OUTER - RETURN_Y, OUTER - INNER) >= p.WALL
    tap_offset = max(x for x, _ in p.POST_TAPS)
    assert min(BED - ROOF, CAP - tap_offset - p.COLUMN.diameter / 2 - BREAK - LEAD) >= p.WALL
    bottom = max((f for f in part.faces() if _near(f.center().Z, BASE)), key=lambda f: f.area)
    mouths = [w for w in bottom.inner_wires() if len(w.edges()) == 6]
    assert len(mouths) == p.BEARING_BASE.count
    for mouth in mouths:
        assert _near(mouth.bounding_box().size.Y, NUT_AF + 2 * NUT_ENTRY)
        assert mouth.distance_to(bottom.outer_wire()) >= NUT_WALL
    print(f'Minimum hex entry wall: {min(w.distance_to(bottom.outer_wire()) for w in mouths):.4f} mm')
    cylinders = [f.bounding_box() for f in part.faces().filter_by(GeomType.CYLINDER)]
    for joint, points in [(p.COLUMN, p.POST_TAPS),
                          (p.BEARING_BASE, [(FLANGE_X, y) for y in p.BEARING_Y])]:
        for x, y in points:
            bore, = [bb for bb in cylinders if _near(bb.size.X, joint.diameter)
                     and _near(bb.size.Y, joint.diameter)
                     and _near(bb.center().X, x) and _near(bb.center().Y, y)]
            assert _near(bore.min.Z, BED - joint.grip)
            assert _near(bore.max.Z, BED - LEAD)
    mates, moving = _mates()
    for mate in [*mates, *moving]:
        overlap = part.intersect(mate)
        volume = sum(s.volume for s in overlap.solids()) if overlap else 0.0
        print(f'{mate.label}: {volume:.9f} mm³', flush=True)
        assert volume <= p.INTERFERENCE_MM3
    export_part(part.label, part)
    preview = Compound(children=[part, *mates], label='4040 head and KFL08')
    if not export_step(preview, p.ROOT / 'ztop_v2_mated.step'):
        raise OSError('Mated STEP export failed')


if __name__ == '__main__':
    main()
