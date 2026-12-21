"""Side-built MGN12H carriage and two top-built GT2 retainers, in assembly mm.

Run as Hardware.CAD.Archive.Redesign_Legacy.xcarriage_v2 with the build123d interpreter.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from itertools import combinations, product
from math import isclose, sqrt
from pathlib import Path
from typing import TypedDict, cast

import build123d as bd
import numpy as np
from build123d import (
    Axis,
    Color,
    Compound,
    Edge,
    Face,
    GeomType,
    Plane,
    Solid,
    Wire,
)
from build123d.topology.shape_core import Shape

from Hardware.CAD.Archive.Redesign_Legacy.build_redesign import (
    box,
    export_part,
    xhole,
    xy,
    xz,
    zhole,
)
from Hardware.CAD.Production.Frame import assembly_params as p
from Hardware.CAD.Production.Frame.audit_baseline import transform_shape

BACK, DECK, LOW = p.X_BLOCK_FACE, p.DECK_TOP, p.PAYLOAD_Z
FRONT = BACK + p.MGN.grip + p.MGN.depth
CORNER, ROOT, BREAK, LEAD = 4.0, 2.0, 0.8, 0.5
X, FLOOR = p.BELT_X, p.BELT_FLOOR
BED, END = p.TAB_Y[0] - 7.2, p.TAB_Y[1] + 7.2
TAIL, TIP = p.NEMA11[1] + 17.6, p.SPINDLE[0] + 13.5
BRIDGE, RAMP = p.X_BLOCK_TOP + p.FIT, p.X_BLOCK_MIN - p.FIT
CROWN = BRIDGE + 4.4
# Raise the hard stops rather than drilling into the wall over the 2020 boom.
INSERT_OD, INSERT_LEN, PILOT_D, PILOT_DEPTH = 4.5, 3.0, 4.0, 6.0
INSERT_PITCH = 15.0
PILOT_X = tuple(X + sign * INSERT_PITCH / 2 for sign in p.SIGNS)
BELT_W, BACKING, TOOTH_H = 6.0, 0.63, 0.75
LANE = BELT_W / 2 + p.FIT
LAND = INSERT_PITCH / 2 - LANE
EDGE = min(PILOT_X) - LAND
STOP = CROWN
CAP_TOP, CAP_R, CAP_HALF = STOP + p.TAB.grip, 3.5, 6.3
VALLEY = FLOOR + p.WALL
NOMINAL = VALLEY + p.LAYER
ROOF = NOMINAL + p.BELT_DEPTH
PITCH_Z = ROOF - BACKING / 2  # estimate only: cord depth not specified
TEETH, CREST, HEIGHT = 6, 0.4, 0.68
RIB_END, RIB_T = 148.0, 5.0
CAR_COLOR, TAB_COLOR = (0.13, 0.51, 0.62), (0.98, 0.56, 0.16)


def _near(a: float, b: float) -> bool:
    return isclose(a, b, abs_tol=1e-5)


def _shelf() -> Solid:
    # The full side silhouette is on the bed. The shallow rack floor is
    # independent of the deeper insert lands on either side of the belt.
    blank = xz(BED, END, (EDGE, FLOOR), (RAMP - 1.1, FLOOR), (RAMP, BRIDGE),
               (BACK, BRIDGE), (BACK, DECK), (FRONT, DECK), (FRONT, CROWN), (EDGE, STOP))
    blank = blank.fillet(CORNER, [e for e in blank.edges().filter_by(Axis.Y)
                                   if _near(e.center().X, FRONT) and _near(e.center().Z, CROWN)])
    blank = blank.fillet(1.4, [e for e in blank.edges().filter_by(Axis.Y)
                               if _near(e.center().X, RAMP - 1.1) and _near(e.center().Z, FLOOR)])
    blank = blank.chamfer(2.2, None, [e for e in blank.edges().filter_by(Axis.Z)
                                      if _near(e.center().X, EDGE) and _near(e.center().Y, BED)])
    blank = blank.fillet(CORNER, [e for e in blank.edges().filter_by(Axis.Z)
                                  if _near(e.center().X, EDGE)])
    blank, = blank.chamfer(BREAK, None, [e for e in blank.edges().filter_by(Axis.Y)
                                         if _near(e.center().X, EDGE)
                                         and _near(e.center().Z, FLOOR)]).solids()
    return blank


def _deck() -> Solid:
    # The nose grows at 45 degrees in +Y; the return contours the two pads.
    shoulder = TIP - 15.0
    pad = p.NEMA11[0] + 17.5
    base = xy(LOW, DECK, (BACK, BED), (shoulder, BED), (TIP, BED + TIP - shoulder),
              (TIP, p.SPINDLE[1] + 8), (pad, p.SPINDLE[1] + 8 + TIP - pad),
              (pad, TAIL), (BACK, TAIL))
    base, = base.fillet(CORNER, [e for e in base.edges().filter_by(Axis.Z)
                                 if not _near(e.center().Y, BED) and e.center().X > BACK]).solids()
    return base


def _web(y: float, width: float, toe: float, high: float) -> Solid:
    # A concave cubic carries material out to the spindle, tangent to the
    # vertical web at its spring and to the deck at the other end.
    a, b, c = (FRONT, y, high), (toe, y, DECK), (FRONT, y, DECK)
    curve = Edge.make_bezier(a, (FRONT, y, high - 0.45 * (high - DECK)),
                             (toe - 0.55 * (toe - FRONT), y, DECK), b)
    return Solid.extrude(Face(Wire([curve, Edge.make_line(b, c), Edge.make_line(c, a)])),
                         (0, width, 0))


def _motor_lip() -> Solid:
    # The nose chamfer wraps around to the motor end. Taper it to one nozzle
    # width only over the apex, blending back into the full break on both sides.
    shoulder = p.WALL + BREAK - p.NOZZLE
    overlap = 2 * BREAK
    sections: list[Wire] = []
    for dx, bevel in ((-shoulder, BREAK), (-p.WALL, p.NOZZLE),
                      (p.WALL, p.NOZZLE), (shoulder, BREAK)):
        x = p.NEMA11[0] + dx
        sections.append(Wire.make_polygon([
            (x, TAIL - overlap, DECK - overlap), (x, TAIL, DECK - overlap),
            (x, TAIL, DECK - bevel), (x, TAIL - bevel, DECK), (x, TAIL - overlap, DECK),
        ]))
    return Solid.loft(sections, ruled=True)


def _chassis() -> Solid:
    # Second rib grows diagonally from the plate, not from thin air. Stop
    # short of both the MGN head-access corridor and the NEMA11 body.
    start = p.X_BLOCK_Y[0] + 4.7
    run, width = 10.5, 4.0
    mask = xy(DECK, 35, (FRONT, start), (FRONT + run, start + run),
              (FRONT + run, start + run + width), (FRONT, start + width))
    diagonal, = (_web(start, run + width, FRONT + run, 34) & mask).solids()
    main = _web(BED, RIB_T, RIB_END, 39.5)
    body, = _shelf().fuse(_deck(), main, diagonal).clean().solids()
    heel = [e for e in body.edges().filter_by(Axis.Y)
            if _near(e.center().X, BACK) and _near(e.center().Z, LOW)]
    body = body.fillet(CORNER, heel)
    roots = [e for e in body.edges().filter_by(Axis.Y)
             if _near(e.center().X, FRONT) and _near(e.center().Z, DECK)]
    body = body.fillet(ROOT, roots)
    bed = min(body.faces().filter_by(Axis.Y), key=lambda f: f.center().Y)
    body = body.chamfer(BREAK, None, [e for e in bed.edges() if RAMP - 2 < e.center().X
                                     < TIP - 15.0 - p.FIT])
    rim = [e for e in body.edges().filter_by(Axis.Y) if _near(e.center().X, TIP)]
    body, = body.chamfer(BREAK, None, rim).fuse(_motor_lip()).clean().solids()
    return body


def _lane() -> Solid:
    # One negative across the full rack. Every rising flank is at 45° in
    # the build direction; the retreating flank can be steeper. No slivers
    # between separate teeth, and one nozzle width across each crest.
    left = X - LANE
    points = [(left, BED - 1, VALLEY)]
    for y in p.TAB_Y:
        for i in range(TEETH):
            mid = y + (i - (TEETH - 1) / 2) * p.BELT_PITCH
            points.extend((left, mid + dy, VALLEY + h) for dy, h in (
                (-CREST / 2 - HEIGHT, 0), (-CREST / 2, HEIGHT),
                (CREST / 2, HEIGHT), (CREST / 2 + 0.22, 0)))
    points.extend([(left, END + 1, VALLEY), (left, END + 1, STOP + 1),
                   (left, BED - 1, STOP + 1)])
    return Solid.extrude(Face(Wire.make_polygon(points)), (2 * LANE, 0, 0))


def _lead(x: float, y: float, end: float, diameter: float, up: bool = True) -> Solid:
    sign = 1 if up else -1
    return Solid.make_cone(diameter / 2, diameter / 2 + LEAD, LEAD,
                           Plane(origin=(x, y, end - sign * LEAD), z_dir=(0, 0, sign)))


def _pocket(x: float, y: float, floor: float, diameter: float) -> Solid:
    # Keep the lower 270° register; the tangents meet at 45° to build +Y.
    radius = diameter / 2
    offset = radius / sqrt(2)
    left = (x - offset, y + offset, floor)
    right = (x + offset, y + offset, floor)
    apex = (x, y + 2 * offset, floor)
    arc = Edge.make_three_point_arc(left, (x, y - radius, floor), right)
    profile = Wire([arc, Edge.make_line(right, apex), Edge.make_line(apex, left)])
    return Solid.extrude(Face(profile), (0, 0, DECK + 1 - floor))


def _payload() -> list[Solid]:
    motor, cup = p.PAYLOAD, p.CUP
    holes = [zhole(*p.NEMA11, LOW - 1, DECK + 1, p.NEMA11_BORE),
             _pocket(*p.NEMA11, LOW + motor.grip, p.NEMA11_D),
             zhole(*p.SPINDLE, LOW - 1, DECK + 1, p.SPINDLE_BORE),
             _pocket(*p.SPINDLE, LOW + cup.grip, p.SPINDLE_D)]
    for u, v in product(p.SIGNS, repeat=2):
        x, y = p.NEMA11[0] + u * p.NEMA11_R, p.NEMA11[1] + v * p.NEMA11_R
        holes.extend([zhole(x, y, LOW - 1, DECK + 1, motor.diameter),
                      zhole(x, y, LOW - 1, DECK - motor.grip, motor.recess),
                      _lead(x, y, LOW, motor.recess, False)])
    for x, y in p.CUP_HOLES:
        holes.extend([zhole(x, y, LOW - 1, DECK + 1, cup.diameter),
                      _lead(x, y, LOW, cup.diameter, False)])
    return holes


def carriage() -> Solid:
    body = _chassis()
    cuts = [_lane(), *_payload()]
    for x, y in product(PILOT_X, p.TAB_Y):
        cuts.extend([zhole(x, y, STOP - PILOT_DEPTH, STOP + 1, PILOT_D),
                     _lead(x, y, STOP, PILOT_D)])
    for y, z in product(p.X_BLOCK_Y, p.X_BLOCK_Z):
        cuts.extend([xhole(BACK - 1, FRONT + 1, y, z, p.MGN.diameter),
                     xhole(BACK + p.MGN.grip, FRONT + 1, y, z, p.MGN.recess),
                     Solid.make_cone(p.MGN.recess / 2, p.MGN.recess / 2 + LEAD, LEAD,
                                     Plane(origin=(FRONT - LEAD, y, z), z_dir=(1, 0, 0)))])
    body, = body.cut(*cuts).clean().solids()
    body.label, body.color = 'X-Carriage', Color(*CAR_COLOR)
    return body


def tab() -> Solid:
    # Print inverted. Both feet seat metal-free on the top lands. The
    # central tongue sets the backing stop independently of screw torque.
    y, half = p.TAB_Y[0], INSERT_PITCH / 2 + CAP_R
    cap = box(X - half, X + half, y - CAP_HALF, y + CAP_HALF, STOP, CAP_TOP)
    cap = cap.fillet(CAP_R, cap.edges().filter_by(Axis.Z))
    cap = cap.chamfer(BREAK, None, cap.faces().sort_by(Axis.Z)[-1].edges())
    cap = cap.chamfer(LEAD, None, cap.faces().sort_by(Axis.Z)[0].edges())
    length = CAP_HALF - LEAD
    tongue = box(X - BELT_W / 2, X + BELT_W / 2, y - length, y + length, ROOF, STOP)
    tongue = tongue.chamfer(LEAD, None, [e for e in tongue.edges().filter_by(Axis.X)
                                          if _near(e.center().Z, ROOF)])
    holes = [tool for x in PILOT_X for tool in
             (zhole(x, y, STOP - 1, CAP_TOP + 1, p.TAB.diameter), _lead(x, y, CAP_TOP, p.TAB.diameter))]
    cap, = cap.fuse(tongue).cut(*holes).clean().solids()
    cap.label, cap.color = 'tabs', Color(*TAB_COLOR)
    return cap


# Narrow build123d's generic PathLike arguments to the paths used here.
_read_step = cast(Callable[[Path], Compound], bd.import_step)
_write_step = cast(Callable[[Compound, Path], bool], bd.export_step)


class _Occurrence(TypedDict):
    file: str
    solids: int
    matrix: list[list[float]]


def _mates() -> list[Shape]:
    colors = {'20x20_': (0.58, 0.65, 0.73), 'MGN12 ': (0.30, 0.37, 0.43),
              'mgn12c': (0.83, 0.86, 0.89)}
    mates: list[Shape] = []
    entries = cast(list[_Occurrence], json.loads(p.AUDIT.read_text(encoding='utf-8'))['parts'])
    for item in entries:
        name = item['file']
        key = next((k for k in colors if name.startswith(k)), None)
        if not key or not item['solids']:
            continue
        mate = transform_shape(_read_step(p.source_step(name)), np.array(item['matrix']))
        mate.label, mate.color = name, Color(*colors[key])
        mates.append(mate)
    assert len(mates) == 3
    return mates


def _clear(a: Shape, b: Shape) -> None:
    volume = sum(s.volume for s in (a & b).solids())
    print(f'{a.label} / {b.label}: {volume:.9f} mm³')
    assert volume <= p.INTERFERENCE_MM3


def _gauge(body: Solid, cap: Solid) -> None:
    deck = max((f for f in body.faces().filter_by(Axis.Z) if _near(f.center().Z, DECK)),
               key=lambda f: f.area)
    apex = (p.NEMA11[0], p.NEMA11[1] + p.NEMA11_D / sqrt(2), DECK)
    assert deck.outer_wire().distance_to(apex) >= p.WALL
    assert LAND - INSERT_OD / 2 - p.FIT >= 1.8
    assert PILOT_DEPTH - INSERT_LEN >= 0.8 and STOP - PILOT_DEPTH - FLOOR >= p.WALL
    assert ROOF - VALLEY >= BACKING + TOOTH_H and ROOF - VALLEY - HEIGHT >= BACKING
    assert _near(ROOF - NOMINAL, 1.2)
    bounds = cap.bounding_box()
    assert _near(bounds.min.Z, ROOF)
    grip = bounds.max.Z - STOP
    assert _near(grip, p.TAB.grip)
    assert min(INSERT_LEN, p.M3X8_MIN - grip) >= 2.5
    assert p.M3X10_LENGTH - grip >= INSERT_LEN
    assert grip + PILOT_DEPTH - p.M3X10_MAX >= 0.5 - 1e-5
    bores = [f for f in body.faces().filter_by(GeomType.CYLINDER)
             if f.radius is not None and _near(f.radius, PILOT_D / 2)]
    for x, y in product(PILOT_X, p.TAB_Y):
        bore, = [f.bounding_box() for f in bores if _near(f.bounding_box().center().X, x)
                 and _near(f.bounding_box().center().Y, y)]
        assert _near(bore.max.Z, STOP - LEAD) and _near(bore.min.Z, STOP - PILOT_DEPTH)
        iron = zhole(x, y, STOP + 0.01, STOP + 60, 8)
        assert not (body & iron)
    for part in (body, cap):
        assert part.is_valid and len(part.solids()) == 1
    assert 28 <= body.volume * p.PLA_G_CM3 / 1000 <= 38
    assert p.BED_FACE[body.label] == '-Y' and p.BED_FACE[cap.label] == '+Z'


def main() -> None:
    body, cap = carriage(), tab()
    _gauge(body, cap)
    for part in (body, cap):
        export_part(part.label, part)
    second = cap.translate((0, p.TAB_Y[1] - p.TAB_Y[0], 0))
    second.label = 'tabs-2'
    moving = [body, cap, second]
    mates = _mates()
    for a, b in combinations(moving, 2):
        _clear(a, b)
    for part, mate in product(moving, mates):
        _clear(part, mate)
    for name in ('ZGantry', 'X-StepperMount'):
        neighbor = _read_step(p.PARTS / f'{name}.step')
        neighbor.label = name
        for part in moving:
            _clear(part.translate((0, min(p.X_TRAVEL_Y), 0)), neighbor)
    preview = Compound(children=[*moving, *mates], label='X carriage and belt locks')
    if not _write_step(preview, p.LEGACY / 'xcarriage_v2_mated.step'):
        raise OSError('Mated STEP export failed')


if __name__ == '__main__':
    main()
