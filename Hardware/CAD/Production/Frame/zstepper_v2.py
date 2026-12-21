"""Floating Z motor cradle. Run as Hardware.CAD.Production.Frame.zstepper_v2 from repo root."""

from __future__ import annotations

import json
from itertools import pairwise
from math import isclose, sqrt

import numpy as np
from build123d import (
    Axis,
    Color,
    Compound,
    Edge,
    Face,
    GeomType,
    Plane,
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
    xy,
    zhole,
)
from Hardware.CAD.Production.Frame import assembly_params as p
from Hardware.CAD.Production.Frame.audit_baseline import transform_shape

BORE = p.POST_R + p.FIT
SEAT = p.POST_R + p.CLAMP.grip
BOSS = SEAT + p.CLAMP.depth
COLLAR = BOSS - 0.8
KEY_R, KEY_DEPTH, KEY_GAP = 3.8, 2.5, 6.2
BOSS_R = 8.0
BED = p.Z_FLANGE + p.Z_MOTOR.grip
HEEL, REAR = -130.0, -122.5
RAIL_END, RAIL_HALF = p.RAIL_X[1] + 1.7, p.RAIL_RELIEF + p.FIT
MOTOR_HALF = 21.2 + 2 * p.FIT
BRIDGE, NOSE = 39.0, p.SCREW_X + 22.4
THROAT, RETURN = 23.0, 3.0
FLANK = MOTOR_HALF + 4.0
ROOT, CORNER, BREAK, LEAD = 3.8, 4.0, 0.8, 0.5
SPRING, TOE = BRIDGE + 6.5, NOSE - 8.0
RELIEF_X = (BORE + 3.3, BRIDGE - 3.6)
RELIEF_Y = (RAIL_HALF + 3.0, MOTOR_HALF - 0.5)
VENT_R, VENT_Y, VENT_SPAN = 2.3, 17.2, 15.0
STUB = 94.0


def _near(a: float, b: float) -> bool:
    return isclose(a, b, abs_tol=1e-5)


def _outline() -> Solid:
    # Flare gently from the column cheeks to the motor flanks. The same
    # continuous outside surface carries the webs and the edge of the plate.
    points = [(-COLLAR, COLLAR), (11, COLLAR), (30, FLANK), (NOSE, FLANK)]
    blank = xy(HEEL, BED, *points, *((x, -y) for x, y in reversed(points)))
    blank = blank.fillet(14, [e for e in blank.edges().filter_by(Axis.Z)
                              if 0 < e.center().X < BRIDGE])
    blank = blank.fillet(3.5, [e for e in blank.edges().filter_by(Axis.Z) if e.center().X < 0])
    blank = blank.fillet(CORNER, [e for e in blank.edges().filter_by(Axis.Z)
                                  if _near(e.center().X, NOSE)])
    blank, = blank.chamfer(BREAK, None, blank.faces().sort_by(Axis.Z)[-1].edges()).solids()
    return blank


def _profile() -> Solid:
    # Side silhouette. With the deck on the bed each successive layer is a
    # subset of its predecessor, including the shallow runout at the toe.
    def at(x: float, z: float) -> tuple[float, float, float]:
        return x, -FLANK - 1, z

    back, front = -COLLAR - 1, NOSE + 1
    spring, toe = at(SPRING, HEEL), at(TOE, p.Z_FLANGE - 6.8)
    points = [toe, at(TOE, p.Z_FLANGE), at(front, p.Z_FLANGE), at(front, BED + 1),
              at(back, BED + 1), at(back, REAR), at(-COLLAR + 5, REAR),
              at(18, HEEL), spring]
    curve = Edge.make_bezier(spring, at(SPRING + 4, HEEL + 19),
                             at(TOE - 20, p.Z_FLANGE - 12), toe)
    wire = Wire([curve, *(Edge.make_line(a, b) for a, b in pairwise(points))])
    mold = Solid.extrude(Face(wire), (0, 2 * (FLANK + 1), 0))
    for radius, stations in [(14, (-COLLAR + 5, 18)), (ROOT, (SPRING,)), (3.3, (TOE,))]:
        mold = mold.fillet(radius, [e for e in mold.edges().filter_by(Axis.Y)
                                    if any(_near(e.center().X, x) for x in stations)])
    result, = mold.solids()
    return result


def _motor_clearance() -> Solid:
    # Flare the inner web faces near the bridge so the 3 mm root returns
    # clear even the square envelope of the motor, not just its bevels.
    waist = BRIDGE + 12
    side = [(BRIDGE, THROAT), (waist, MOTOR_HALF), (NOSE + 1, MOTOR_HALF)]
    cavity = xy(HEEL - 1, p.Z_FLANGE, *side, *((x, -y) for x, y in reversed(side)))
    cavity = cavity.fillet(RETURN, [e for e in cavity.edges().filter_by(Axis.Z)
                                    if _near(e.center().X, BRIDGE)])
    cavity, = cavity.fillet(10, [e for e in cavity.edges().filter_by(Axis.Z)
                                 if _near(e.center().X, waist)]).solids()
    return cavity


def _frame() -> Solid:
    frame, = _outline().intersect(_profile()).solids()
    # R3.8 vertical returns around the through-windows leave a closed box
    # section beside the guide, instead of filling the entire span solid.
    window = box(*RELIEF_X, *RELIEF_Y, HEEL - 1, BED + 1)
    window, = window.fillet(ROOT, window.edges().filter_by(Axis.Z)).solids()
    post = box(-BORE, BORE, -BORE, BORE, HEEL - 1, BED + 1)
    rail = box(p.POST_R, RAIL_END, -RAIL_HALF, RAIL_HALF, HEEL - 1, BED + 1)
    rail = rail.fillet(0.65, [e for e in rail.edges().filter_by(Axis.Z)
                              if _near(e.center().X, RAIL_END)])
    frame, = frame.cut(post, rail, *reflected(window), _motor_clearance()).clean().solids()
    frame = frame.fillet(1.5, [e for e in frame.edges().filter_by(Axis.Z)
                               if _near(e.center().X, BORE) and _near(abs(e.center().Y), RAIL_HALF)])
    # Break the entire flowing edge, following the swept underside and toe.
    rim = [e for e in frame.edges().filter_by(Axis.Y)
           if _near(e.center().X, NOSE) and _near(e.center().Z, p.Z_FLANGE)]
    frame, = frame.chamfer(BREAK, None, rim).solids()
    return frame


def _keys() -> Solid:
    # The central land meets the slot mouth at exactly Y=20. Only the keys
    # enter the extrusion, with a long 45° ramp restarting below the T-nut.
    tip = BORE - KEY_DEPTH
    land = p.POST_R
    top, bottom = p.CLAMP_Z + KEY_GAP, p.CLAMP_Z - KEY_GAP
    end = HEEL + 5.2
    outline = [(BORE + 0.5, BED), (tip + BREAK, BED), (tip, BED - BREAK),
               (tip, top + (land - tip)), (land, top), (land, bottom),
               (tip, bottom - (land - tip)), (tip, end + KEY_DEPTH),
               (BORE, end), (BORE + 0.5, end)]
    key = Solid.extrude(Face(Wire.make_polygon([(-KEY_R, y, z) for y, z in outline])),
                        (2 * KEY_R, 0, 0))
    key, = key.chamfer(LEAD, None, [e for e in key.edges().filter_by(Axis.Z)
                                    if _near(e.center().Y, tip)]).solids()
    return key


def _teardrop(d: float, start: float, end: float) -> Solid:
    """Circular gauge continued tangentially into a 45° roof toward -Z."""
    r, t, z = d / 2, d / (2 * sqrt(2)), p.CLAMP_Z
    a, b, crown = (t, start, z - t), (-t, start, z - t), (0, start, z - 2*t)
    wire = Wire([Edge.make_three_point_arc(a, (0, start, z + r), b),
                 Edge.make_line(b, crown), Edge.make_line(crown, a)])
    return Solid.extrude(Face(wire), (0, end - start, 0))


def _clamps(frame: Solid) -> Solid:
    # A 45° conical skirt carries the seat out to its original counterbore depth.
    pad = Solid.make_cone(BOSS_R + BOSS - COLLAR, BOSS_R, BOSS - COLLAR,
                          Plane(origin=(0, COLLAR, p.CLAMP_Z), z_dir=(0, 1, 0)))
    frame, = frame.fuse(*reflected(_keys()), *reflected(pad)).clean().solids()
    shank = _teardrop(p.CLAMP.diameter, p.POST_R - 1, SEAT)
    head = _teardrop(p.CLAMP.recess, SEAT, BOSS + 1)
    frame, = frame.cut(*reflected(shank), *reflected(head)).clean().solids()
    seats = [e for e in frame.edges().filter_by(GeomType.CIRCLE)
             if _near(abs(e.center().Y), BOSS) and _near(e.radius, p.CLAMP.recess / 2)]
    frame, = frame.chamfer(LEAD, None, seats).solids()
    return frame


def z_stepper() -> Solid:
    frame = _clamps(_frame())
    vent = box(p.SCREW_X - VENT_SPAN / 2, p.SCREW_X + VENT_SPAN / 2,
               VENT_Y - VENT_R, VENT_Y + VENT_R, p.Z_FLANGE - 1, BED + 1)
    vent, = vent.fillet(VENT_R - 0.1, vent.edges().filter_by(Axis.Z)).solids()
    bores = [(p.SCREW_X, 0, p.Z_PILOT),
             *((p.SCREW_X + dx, dy, p.Z_MOTOR.diameter) for dx, dy in p.MOTOR_HOLES)]
    drills = [zhole(x, y, p.Z_FLANGE - 1, BED + 1, d) for x, y, d in bores]
    frame, = frame.cut(*drills, *reflected(vent)).clean().solids()
    leads = [e for e in frame.edges().filter_by(GeomType.CIRCLE)
             if _near(e.center().Z, BED) and e.center().X > BORE
             and any(_near(e.radius, r) for r in (p.Z_PILOT / 2, p.Z_MOTOR.diameter / 2, VENT_R - 0.1, ROOT))]
    frame, = frame.chamfer(LEAD, None, leads).solids()
    frame.label = 'Z-StepperMount'
    frame.color = Color(0.13, 0.51, 0.62)
    return frame


def _mates() -> list[Shape]:
    colors = {'4040 ': (0.64, 0.69, 0.76), '6709K302': (0.39, 0.46, 0.54),
              '6627T92': (0.20, 0.24, 0.30), '2764K135': (0.84, 0.57, 0.22)}
    mates: list[Shape] = []
    for item in json.loads(p.AUDIT.read_text(encoding='utf-8'))['parts']:
        file = item['file']
        if not file.startswith(tuple(colors)):
            continue
        key = next(k for k in colors if file.startswith(k))
        mate = transform_shape(import_step(p.source_step(file)), np.array(item['matrix']))
        if key == '4040 ':
            end = max(mate.faces().filter_by(Axis.Z), key=lambda f: f.center().Z)
            end = end.translate((0, 0, p.CLAMP_Z + STUB / 2 - end.center().Z))
            mate = Solid.extrude(end, (0, 0, -STUB))
        mate.label = key.strip()
        mate.color = Color(*colors[key])
        mates.append(mate)
    assert len(mates) == len(colors)
    return mates


def main() -> None:
    part = z_stepper()
    assert part.is_valid and len(part.solids()) == 1
    assert 45 <= part.volume * p.PLA_G_CM3 / 1000 <= 62
    assert VENT_Y - VENT_R - p.Z_PILOT / 2 - 2 * LEAD >= p.WALL
    mates = _mates()
    screw = zhole(p.SCREW_X, 0, HEEL - 1, BED + 1, 2 * p.SCREW_R)
    screw.label = 'Leadscrew OD'
    for mate in [*mates, screw]:
        overlap = part.intersect(mate)
        volume = sum(s.volume for s in overlap.solids()) if overlap else 0.0
        print(f'{mate.label}: {volume:.9f} mm³', flush=True)
        assert volume <= p.INTERFERENCE_MM3
    export_part(part.label, part)
    preview = Compound(children=[part, *mates], label='Z motor cradle and mating hardware')
    if not export_step(preview, p.ROOT / 'zstepper_v2_mated.step'):
        raise OSError('Mated STEP export failed')


if __name__ == '__main__':
    main()
