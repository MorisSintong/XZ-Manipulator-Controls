"""Forked X motor cradle. Run as Hardware.CAD.Production.Frame.xstepper_v2 from repo root."""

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
    Solid,
    Wire,
    export_step,
    import_step,
)
from build123d.topology.shape_core import Shape

from Hardware.CAD.Archive.Redesign_Legacy.build_redesign import export_part, xhole
from Hardware.CAD.Production.Frame import assembly_params as p
from Hardware.CAD.Production.Frame.audit_baseline import transform_shape

FLANGE, FACE = p.X_FLANGE, p.X_FLANGE + p.X_MOTOR.grip
Y, Z = p.X_AXIS_Y, p.X_AXIS_Z
# The original through joint measures 3 + 6.30 + 3 mm, not 3 + 6 + 3.
PLAY = (6.30 - p.TIE.grip) / 2
REAR, FRONT = p.HGH_X - PLAY - p.FORK, p.SADDLE_X + PLAY
INNER, OUTER = Y + 21.2 + p.FIT, -p.SADDLE_R - p.FIT / 2
END, BED, FOOT = Y - 24.6, Z + 25.6, Z - 26.8
CORNER, ROOT, BREAK, LEAD = 4.0, 3.0, 0.8, 0.5
CROWN, HEEL = Z + 21.2 + p.FIT, INNER - 5.4
LOWER = Z - 17.85
RETURN, SPRING = 3.65, INNER - 8.5
TIP, RAMP, BASE = p.TIE_Y + 5.6, OUTER + 3.7, min(p.TIE_Z) - 6.55
NUT_AF, NUT_DEPTH = 5.75, 2.0
SEAT = FRONT + p.FORK
STUB = 96.0


def _near(a: float, b: float) -> bool:
    return isclose(a, b, abs_tol=1e-5)


def _section(start: float, end: float, *points: tuple[float, float]) -> Solid:
    face = Face(Wire.make_polygon([(start, y, z) for y, z in points]))
    return Solid.extrude(face, (end - start, 0, 0))


def _plan() -> Solid:
    # Sweep the shoulder into the back of the flange, tangent at the toe.
    def at(x: float, y: float) -> tuple[float, float, float]:
        return x, y, FOOT

    start, toe = at(REAR, SPRING), at(FLANGE, Y - 14)
    points = [toe, at(FLANGE, END), at(FACE, END), at(FACE, OUTER),
              at(REAR, OUTER), start]
    curve = Edge.make_bezier(start, at(REAR + 12, SPRING - 1.5), at(FLANGE, Y - 2), toe)
    wire = Wire([curve, *(Edge.make_line(a, b) for a, b in pairwise(points))])
    blank = Solid.extrude(Face(wire), (0, 0, BED - FOOT))
    blank, = blank.fillet(ROOT, [e for e in blank.edges().filter_by(Axis.Z)
                                  if _near(e.center().Y, SPRING)]).solids()
    return blank


def _relief() -> Solid:
    # Leave extra stock at the open end of the channel and at the flange.
    def at(x: float, y: float) -> tuple[float, float, float]:
        return x, y, FOOT - 1

    start, toe = at(REAR - 1, HEEL), at(FLANGE, HEEL - 1.1)
    curve = Edge.make_bezier(start, at(REAR + 10, HEEL + 0.15), at(FLANGE, HEEL + 0.45), toe)
    path = [toe, at(FLANGE, END - 1), at(REAR - 1, END - 1), start]
    wire = Wire([curve, *(Edge.make_line(a, b) for a, b in pairwise(path))])
    return Solid.extrude(Face(wire), (0, 0, LOWER - FOOT + 1))


def _bridge() -> Solid:
    # The motor's bevels leave space for the two 45° inner returns. The
    # lower one grows *out* of the web as the part builds from +Z to -Z.
    opening = _section(REAR - 1, FLANGE, (END - 1, CROWN), (INNER - RETURN, CROWN),
                       (INNER, CROWN - RETURN), (INNER, LOWER),
                       (INNER - (LOWER - FOOT) - 1, FOOT - 1), (END - 1, FOOT - 1))
    opening = opening.fillet(ROOT, [e for e in opening.edges().filter_by(Axis.X)
                                     if e.center().Y >= INNER - RETURN - 0.01])
    # A return into the flange gives the lower rib a broad, radiused foot.
    frame, = _plan().cut(opening, _relief()).clean().solids()
    # Tangent 45° bed-side lead avoids the unsupported first quadrant of
    # a full round on the print bed. The opposite two corners are full R4.
    frame = frame.chamfer(2.8, None, [e for e in frame.edges().filter_by(Axis.X)
                                      if _near(e.center().Y, END) and _near(e.center().Z, BED)])
    frame = frame.fillet(CORNER, [e for e in frame.edges().filter_by(Axis.X)
                                  if _near(e.center().Y, END) or
                                  (_near(e.center().Y, OUTER) and _near(e.center().Z, FOOT))])
    frame = frame.chamfer(BREAK, None, frame.faces().filter_by(Axis.X).sort_by(Axis.X)[-1].edges())
    frame, = frame.chamfer(BREAK, None, [e for e in frame.edges().filter_by(Axis.Z)
                                         if _near(e.center().Y, END) and _near(e.center().X, FLANGE)]).solids()
    return frame


def _fork(frame: Solid) -> Solid:
    # Two inclined ears instead of an unsupported flat ceiling over a slot.
    # The sloping lower heel clears the diagonal rib on the 2020 casting.
    profile = [(OUTER, BASE + 4.5), (p.TIE_Y - 1.1, BASE), (p.TIE_Y + 1.1, BASE),
               (TIP, BASE + 4.5), (TIP, BED - (TIP - RAMP)), (RAMP, BED), (OUTER, BED)]
    cheeks: list[Solid] = []
    for start, stop in [(REAR, REAR + p.FORK), (FRONT, SEAT + NUT_DEPTH)]:
        cheek = _section(start, stop, *profile)
        cheek = cheek.fillet(CORNER, [e for e in cheek.edges().filter_by(Axis.X)
                                      if _near(e.center().Y, TIP)])
        cheek, = cheek.fillet(2.2, [e for e in cheek.edges().filter_by(Axis.X)
                                    if _near(e.center().Z, BASE)]).solids()
        cheeks.append(cheek)
    frame, = frame.fuse(*cheeks).clean().solids()
    seat = [e for e in frame.edges().filter_by(Axis.Z)
            if _near(e.center().X, SEAT + NUT_DEPTH) and _near(e.center().Y, OUTER)]
    frame, = frame.fillet(1.8, seat).solids()
    rim = [e for e in frame.edges() if _near(e.center().Z, BED) and
           (_near(e.center().Y, OUTER) or _near(e.center().X, REAR + p.FORK)
            or _near(e.center().X, FRONT) or e.geom_type == GeomType.BEZIER)]
    frame, = frame.chamfer(BREAK, None, rim).solids()
    ear = [e for e in frame.edges().filter_by(Axis.Z)
           if _near(e.center().X, REAR) and _near(e.center().Y, TIP)]
    frame, = frame.chamfer(BREAK, None, ear).solids()
    return frame


def _nut(z: float) -> Solid:
    # Drive from -X: the lower +X screw line is blocked by the elbow.
    # The two extra mm capture the flats without moving the bearing face.
    y, h = p.TIE_Y, NUT_AF / 2
    t = h / sqrt(3)
    return _section(SEAT, SEAT + NUT_DEPTH + 1, (y - t, z + h), (y + t, z + h),
                    (y + 2*t, z), (y + t, z - h), (y, z - h - t),
                    (y - t, z - h), (y - 2*t, z))


def _drill(x: float, y: float, z: float, diameter: float, length: float) -> Solid:
    # Circular gauge up to the two tangent points, then a 45° roof to -Z.
    r = diameter / 2
    t = r / sqrt(2)
    a, b, peak = (x, y - t, z - t), (x, y + t, z - t), (x, y, z - 2*t)
    profile = Wire([Edge.make_three_point_arc(a, (x, y, z + r), b),
                    Edge.make_line(b, peak), Edge.make_line(peak, a)])
    return Solid.extrude(Face(profile), (length, 0, 0))


def x_stepper() -> Solid:
    frame = _fork(_bridge())
    bores = [(Y, Z, p.X_PILOT), *((Y + u, Z + v, p.X_MOTOR.diameter) for u, v in p.MOTOR_HOLES)]
    tools = [_drill(FLANGE - 1, y, z, d, p.X_MOTOR.grip + 2) for y, z, d in bores]
    tools += [_drill(REAR - 1, p.TIE_Y, z, p.TIE.diameter, SEAT - REAR + 2)
              for z in p.TIE_Z]
    frame, = frame.cut(*tools, *(_nut(z) for z in p.TIE_Z)).clean().solids()
    seats = [e for e in frame.edges().filter_by(GeomType.CIRCLE)
             if (_near(e.center().X, FACE) and any(_near(e.radius, d/2) for _, _, d in bores))
             or (_near(e.radius, p.TIE.diameter/2) and _near(e.center().X, REAR))]
    assert len(seats) == len(bores) + p.TIE.count
    frame, = frame.chamfer(LEAD, None, seats).solids()
    frame.label = 'X-StepperMount'
    frame.color = Color(0.13, 0.51, 0.62)
    return frame


def _mates() -> tuple[list[Shape], list[Shape]]:
    colors = {'6627T91': (0.20, 0.24, 0.30), '6709K12': (0.39, 0.46, 0.54),
              'Angle Bracket': (0.77, 0.80, 0.84), '20x20_': (0.50, 0.56, 0.64)}
    gantry = import_step(p.PARTS / 'ZGantry.step')
    gantry.color = Color(0.39, 0.53, 0.63)
    gantry.label = 'ZGantry'
    encoder = import_step(p.PARTS / 'Encoder-Housing-x.step')
    encoder.label = 'Encoder-Housing-x'
    mates: list[Shape] = [gantry]
    checks: list[Shape] = [encoder]
    raw: dict[str, Shape] = {}
    for item in json.loads(p.AUDIT.read_text(encoding='utf-8'))['parts']:
        file = item['file']
        key = next((k for k in (*colors, '4040 ', '6709K302') if file.startswith(k)), None)
        if key is None:
            continue
        if file not in raw:
            raw[file] = import_step(p.source_step(file))
        mate = transform_shape(raw[file], np.array(item['matrix']))
        mate.label = f"{key} {item['idx']}"
        if key not in colors:
            checks.append(mate)
            continue
        if key == '20x20_':
            checks.append(mate)
            end = min(mate.faces().filter_by(Axis.Y), key=lambda f: f.center().Y)
            mate = Solid.extrude(end, (0, STUB, 0))
            mate.label = 'Boom stub'
        mate.color = Color(*colors[key])
        mates.append(mate)
    assert len(mates) == 6 and len(checks) == 4
    return mates, checks


def _check_interfaces(part: Solid, stock: list[Shape]) -> None:
    # Verify each cylindrical bearing surface, not just the cutter sizes.
    holes = [(f.radius, f.bounding_box()) for f in part.faces().filter_by(GeomType.CYLINDER)
             if f.radius is not None and f.axis_of_rotation and _near(abs(f.axis_of_rotation.direction.X), 1)]
    motor = [(Y + u, Z + v) for u, v in p.MOTOR_HOLES]
    gauges = [(y, z, p.X_MOTOR.diameter, FLANGE, FACE - LEAD) for y, z in motor]
    gauges.append((Y, Z, p.X_PILOT, FLANGE, FACE - LEAD))
    for z in p.TIE_Z:
        gauges.extend([(p.TIE_Y, z, p.TIE.diameter, REAR + LEAD, REAR + p.FORK),
                       (p.TIE_Y, z, p.TIE.diameter, FRONT, SEAT)])
    for y, z, d, start, end in gauges:
        hole, = [bb for radius, bb in holes if _near(radius, d/2) and _near(bb.center().Y, y)
                 and _near(bb.max.Z, z + d/2) and _near(bb.min.X, start)]
        assert _near(hole.max.X, end)
    assert _near(SEAT - REAR, 12.3)
    assert min(OUTER - INNER, BED - CROWN, p.FORK,
               min(p.TIE_Z) - BASE - NUT_AF/2*(1 + 1/sqrt(3))) >= p.WALL
    # Straight tool and cap-head clearance from the accessible sides.
    paths = [xhole(FACE, p.BOOM_X[1] + 15, y, z, 7.0) for y, z in motor]
    paths += [xhole(0, REAR, p.TIE_Y, z, 6.0) for z in p.TIE_Z]
    tools = Compound(children=paths)
    for mate in stock:
        overlap = tools.intersect(mate)
        assert not overlap or sum(s.volume for s in overlap.solids()) <= p.INTERFERENCE_MM3, mate.label


def main() -> None:
    part = x_stepper()
    assert part.is_valid and len(part.solids()) == 1
    assert 14 <= part.volume * p.PLA_G_CM3 / 1000 <= 26
    assert p.BED_FACE[part.label] == '+Z'
    mates, checks = _mates()
    stock = [*mates, *checks]
    _check_interfaces(part, stock)
    for mate in stock:
        overlap = part.intersect(mate)
        volume = sum(s.volume for s in overlap.solids()) if overlap else 0.0
        print(f'{mate.label}: {volume:.9f} mm³', flush=True)
        assert volume <= p.INTERFERENCE_MM3
    export_part(part.label, part)
    preview = Compound(children=[part, *mates], label='X motor cradle and saddle')
    if not export_step(preview, p.ROOT / 'xstepper_v2_mated.step'):
        raise OSError('Mated STEP export failed')


if __name__ == '__main__':
    main()
