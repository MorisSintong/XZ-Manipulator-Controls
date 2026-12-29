"""MAL20-class sorting stations, retracted in FrameASm mm (nominal SIL fit)."""

from __future__ import annotations

import math
from copy import deepcopy

from bd_warehouse.fastener import HexNut, SocketHeadCapScrew
from bd_warehouse.thread import IsoThread
from build123d import Axis, Color, Compound, Face, Plane, Pos, Rot, Solid, Wire
from build123d.topology.shape_core import Shape

# Station letter, PLC label, longitudinal position (mm), anodized finish.
STATIONS = (
    ('A', 'Cylinder A (Y001 Non-Cap)', -850.0, '#c64240'),
    ('B', 'Cylinder B (Y002 Cap)', -1010.0, '#008884'),
)
STROKE = 180.0
PADDLE_FACE = 45.0
WIDTH, HEIGHT, THICKNESS = 40.0, 30.0, 6.0
AXIS_Z = 71.0
BORE, OD, ROD = 20.0, 25.0, 8.0
HEAD_LENGTH, END_GAP = 14.0, 1.0
CAP_LENGTH = 18.0
NOSE_SEAT = -8.0
BARREL_FRONT = NOSE_SEAT - CAP_LENGTH
BARREL_REAR = BARREL_FRONT - STROKE - HEAD_LENGTH - 2 * END_GAP
# Measured folded ConvBeltPlate flange (not the lower 4040 extrusion).
SIDE, BOTTOM, TOP = 20.0, 2.5, 52.5
JAW_DEPTH, JAW_WIDTH = 16.0, 46.0
BOLT_X = 14.0
SILVER, SLATE, STEEL, BRASS = '#c7d2d9', '#455965', '#91a4b2', '#d7a459'


def _box(x: float, y: float, z: float, dx: float, dy: float, dz: float) -> Solid:
    return Solid.make_box(dx, dy, dz, Plane(origin=(x, y, z)))


def _shaft(diameter: float, start: float, end: float, z: float = AXIS_Z) -> Solid:
    return Solid.make_cylinder(diameter / 2, end - start,
                               Plane(origin=(0, start, z), z_dir=(0, 1, 0)))


def _profile(width: float, yz: list[tuple[float, float]]) -> Solid:
    wire = Wire.make_polygon([(-width / 2, y, z) for y, z in yz])
    return Solid.extrude(Face(wire), (width, 0, 0))


def _part(name: str, shape: Shape, color: str) -> Solid:
    (solid,) = shape.solids()
    solid.label, solid.color = name, Color(color)
    return solid


def _clamp() -> list[Solid]:
    """Split C-clamp: two M6 screws draw the lower jaw up under the return."""
    seat = BOTTOM - 2
    reach = SIDE + JAW_DEPTH
    # The tapered web carries nose thrust to the two flange contact strips.
    body = _profile(JAW_WIDTH, [
        (4, seat), (SIDE, seat), (SIDE, TOP), (reach, TOP), (reach, TOP + 5),
        (0, TOP + 5), (0, AXIS_Z + 19), (NOSE_SEAT, AXIS_Z + 19),
        (NOSE_SEAT, 38), (4, 14),
    ])
    body = body.fillet(10, body.edges().filter_by(Axis.Y).group_by(Axis.Z)[-1])
    # Relieve the inside corner so the square pan edge seats on both flats.
    relief = Solid.make_cylinder(1.5, JAW_WIDTH + 2,
                                 Plane(origin=(-JAW_WIDTH / 2 - 1, SIDE, TOP), z_dir=(1, 0, 0)))
    body = body.cut(relief, _shaft(16.5, NOSE_SEAT - 1, 1))
    jaw = _profile(JAW_WIDTH, [(4, seat - 8), (reach, seat - 8), (reach, BOTTOM),
                               (SIDE + 2, BOTTOM), (SIDE + 2, seat), (4, seat)])
    jaw = jaw.fillet(3, jaw.edges().filter_by(Axis.Z).filter_by_position(Axis.Y, 4, 4))
    screw = SocketHeadCapScrew('M6-1', 20)
    screws = []
    for sign, side in ((-1, 'left'), (1, 'right')):
        x, y = sign * BOLT_X, (SIDE + 4) / 2
        jaw = jaw.cut(Solid.make_cylinder(3.3, 10, Plane(origin=(x, y, seat - 9))))
        body = body.cut(Solid.make_cylinder(3, 15, Plane(origin=(x, y, seat - 1))))
        bolt = screw.moved(Pos(x, y, seat - 8) * Rot(X=180))
        screws.append(_part(f'Bracket M6x20 {side}', bolt, SLATE))
    return [_part('Bracket nose support', body, STEEL),
            _part('Bracket lower jaw', jaw, STEEL), *screws]


def _end_cap(front: bool) -> list[Solid]:
    name = 'Body front' if front else 'Body rear'
    y = BARREL_FRONT if front else BARREL_REAR - CAP_LENGTH
    port = y + CAP_LENGTH / 2
    # Round blank with four 26 mm wrench flats and a cross-drilled M5 port.
    (cap,) = _shaft(30, y, y + CAP_LENGTH).intersect(
        _box(-13, y, AXIS_Z - 13, 26, CAP_LENGTH, 26)).solids()
    rims = cap.edges().group_by(Axis.Y)
    cap = cap.chamfer(0.8, None, [*rims[0], *rims[-1]])

    def vertical(d: float, low: float, high: float) -> Solid:
        return Solid.make_cylinder(d / 2, high - low, Plane(origin=(0, port, AXIS_Z + low)))

    cap = cap.cut(vertical(5, 5, 14), _shaft(2, y if front else port,
                                           port if front else y + CAP_LENGTH, AXIS_Z + 6))
    if front:
        cap = cap.cut(_shaft(ROD + 0.2, y - 1, NOSE_SEAT + 1))
    # Hex brass stem, nickel sleeve, dark grab ring and release collet, Ø4 tube.
    radius = 5 / math.cos(math.pi / 6)
    hexagon = Wire.make_polygon([(radius * math.cos(i * math.pi / 3),
                                  port + radius * math.sin(i * math.pi / 3), AXIS_Z + 13)
                                 for i in range(6)])
    stem = Solid.extrude(Face(hexagon), (0, 0, 5)).fuse(vertical(5, 8, 13))
    sleeve = vertical(10, 18, 25)
    sleeve = sleeve.fillet(0.7, sleeve.edges().group_by(Axis.Z)[-1])
    bore = vertical(4, 17, 30)
    return [
        _part(name + ' cap', cap, SLATE),
        _part(name + ' M5 fitting', stem.cut(vertical(2, 7, 19)), BRASS),
        _part(name + ' socket', sleeve.cut(bore), SILVER),
        _part(name + ' grip', vertical(7, 25, 26.5).cut(bore), '#25343b'),
        _part(name + ' collet', vertical(9, 26.5, 28).cut(bore), '#27618a'),
    ]


def _body() -> list[Solid]:
    barrel = _shaft(OD, BARREL_REAR, BARREL_FRONT).cut(
        _shaft(BORE, BARREL_REAR - 1, BARREL_FRONT + 1))
    lock = HexNut('M16-2', 'iso4035')
    start = round(lock.nut_thickness, 6)
    # Model the exposed turns only. Threaded engagements use the nominal major OD.
    thread = IsoThread(16, 2, 4, end_finishes=('fade', 'fade'))
    crest = thread.moved(Pos(0, start, AXIS_Z) * Rot(X=-90))
    nose = _shaft(16, NOSE_SEAT, start).fuse(
        _shaft(2 * thread.min_radius, start, start + 4), *crest.solids())
    return [
        _part('Body barrel', barrel, SILVER), *_end_cap(False), *_end_cap(True),
        _part('Body M16 nose', nose.cut(_shaft(ROD + 0.2, NOSE_SEAT - 1, start + 5)), STEEL),
        _part('Body locknut', lock.moved(Pos(0, 0, AXIS_Z) * Rot(X=-90)), SILVER),
    ]


def _piston() -> list[Solid]:
    head_y = BARREL_REAR + END_GAP
    shoulder = 14.0
    jam = HexNut('M6-1', 'iso4035')
    base = shoulder + round(jam.nut_thickness, 6)
    rod = _shaft(ROD, head_y + HEAD_LENGTH, shoulder).fuse(_shaft(6, shoulder, 23))
    fork = _box(-8, base, AXIS_Z - 7, 16, 36 - base, 14)
    fork = fork.fillet(5, fork.edges().filter_by(Axis.X).group_by(Axis.Y)[-1])
    fork = fork.cut(_shaft(6, base - 1, 24), _box(-3.5, 24, AXIS_Z - 8, 7, 14, 16))
    pin_plane = Plane(origin=(-8, 30, AXIS_Z), z_dir=(1, 0, 0))
    pin = Solid.make_cylinder(3, 16, pin_plane)
    back = PADDLE_FACE - THICKNESS
    lug = _box(-3, 25, AXIS_Z - 6, 6, back - 25, 12)
    lug = lug.fillet(4, lug.edges().filter_by(Axis.X).group_by(Axis.Y)[0])
    paddle = _box(-WIDTH / 2, back, AXIS_Z - HEIGHT / 2, WIDTH, THICKNESS, HEIGHT)
    paddle = paddle.fillet(3, paddle.edges().filter_by(Axis.Y))
    rims = paddle.edges().group_by(Axis.Y)
    paddle = paddle.chamfer(0.8, None, [*rims[0], *rims[-1]])
    return [
        _part('Piston head', _shaft(BORE, head_y, head_y + HEAD_LENGTH), SLATE),
        _part('Piston rod', rod, '#dde5ed'),
        _part('Piston jam nut', jam.moved(Pos(0, shoulder, AXIS_Z) * Rot(X=-90)), STEEL),
        _part('Piston clevis', fork.cut(pin), STEEL),
        _part('Piston pin', pin, SLATE),
        _part('Piston lug', lug.cut(pin), STEEL),
        _part('Piston paddle', paddle, SLATE),
    ]


def stations() -> list[Compound]:
    template = [*_clamp(), *_body(), *_piston()]
    result = []
    for letter, label, x, accent in STATIONS:
        parts = []
        for source in template:
            part = deepcopy(source).moved(Pos(x, 0, 0))
            part.label = f'Cyl{letter} {source.label}'
            if source.label == 'Piston paddle':
                part.color = Color(accent)
            parts.append(part)
        result.append(Compound(children=parts, label=label))
    return result
