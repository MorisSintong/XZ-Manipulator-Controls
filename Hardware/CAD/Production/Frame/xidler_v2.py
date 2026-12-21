"""End-loaded X belt take-up. Run as Hardware.CAD.Production.Frame.xidler_v2.

Slide the empty clevis into the open (-Y) end, nut first. Register only in
the -X slot, seat the shoulders against the boom end and lock both side screws.
Insert the wheel through the top window at full extension.
"""

from __future__ import annotations

from itertools import combinations, product
from math import isclose, pi, sqrt
from pathlib import Path
from shutil import which
from subprocess import run
from tempfile import TemporaryDirectory

from bd_warehouse.fastener import HexNut, SocketHeadCapScrew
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
    export_step,
    import_step,
)
from build123d.topology.shape_core import Shape

from Hardware.CAD.Archive.Redesign_Legacy.build_redesign import (
    box,
    export_part,
    xhole,
    xy,
    xz,
)
from Hardware.CAD.Archive.Redesign_Legacy.xcarriage_v2 import (
    BACKING,
    BELT_W,
    PITCH_Z,
    TOOTH_H,
    _mates,
)
from Hardware.CAD.Archive.Redesign_Legacy.xcarriage_v2 import END as RACK_END
from Hardware.CAD.Production.Frame import assembly_params as p

X, Y, Z = p.BELT_X, 284.0, p.X_AXIS_Z
BOOM_END, BOOM_Z = 270.0, p.BOOM_TOP - 10
STROKE = 10.0
LO, HI = Y - STROKE / 2, Y + STROKE / 2
OD, PITCH, HUB, BORE = 18.0, 12.73, 8.5, 5.0
BOSS, SPAN, BOSS_R = 0.6, 9.7, 4.1
GAP = SPAN / 2 + BOSS
AXLE, M5_AF, NUT_DEPTH = 5.2, 8.25, 4.8
M4, M4_AF, HEAD = 4.2, 7.25, 8.2
RAD, BREAK, LEAD = 4.0, 0.8, 0.5
FIT = p.FIT
SOCKET, SOCKET_R = X - GAP - 2.2, 4.6
LEFT, RIGHT = SOCKET - 2.0, X + GAP + 2.1 + NUT_DEPTH
HEIGHT, NOSE = 7.4, 8.7
THROAT, SEAT, HEEL = 19.5, 23.1, 28.3
CAP, END = HI + HEEL + 0.5, 322.4
GUIDE_L, GUIDE_R, GUIDE_H = LEFT - FIT, RIGHT + FIT, HEIGHT + FIT
SIDE, FLANK, SHELL = 68.5, GUIDE_R + 5.0, 12.0
LANE, ACCESS = GAP, 4.85
RAIL_RELIEF = 4 * p.LAYER  # leave three nozzle widths ahead of the access-slot apex
TRACK_X, TRACK_Z = 1.5, 0.5
BELT_HALF = BELT_W / 2 + TRACK_X
BELT_INNER = PITCH / 2 - BACKING / 2 - TOOTH_H - TRACK_Z
BELT_OUTER = PITCH / 2 + BACKING / 2 + TRACK_Z
CLAMPS, TOE, COUNTER = (251.4, 264.2), 241.5, SIDE + 4.3
WING, KEY = p.BOOM_X[0], p.BOOM_X[0] + 1.25
TENSION_LENGTH, AXLE_LENGTH, CLAMP_LENGTH = 25, 20, 8
FLANGE = 0.9


def _near(a: float, b: float) -> bool:
    return isclose(a, b, abs_tol=1e-5)


def _yz(start: float, stop: float, *points: tuple[float, float]) -> Solid:
    face = Face(Wire.make_polygon([(start, y, z) for y, z in points]))
    return Solid.extrude(face, (stop - start, 0, 0))


def _drop(start: float, stop: float, y: float, z: float, radius: float, run: float = 0) -> Solid:
    # Circular bottom and 45-degree tangent roof in the -Y build direction.
    t = radius / sqrt(2)
    a, b, tip = (start, y - t, z - t), (start, y - t, z + t), (start, y - 2*t, z)
    edges = [Edge.make_line(a, tip), Edge.make_line(tip, b)]
    if run:
        c, d = (start, y, z + radius), (start, y, z - radius)
        e, f = (start, y + run, z + radius), (start, y + run, z - radius)
        edges += [Edge.make_tangent_arc(b, (0, 1, 1), c), Edge.make_line(c, e),
                  Edge.make_three_point_arc(e, (start, y + run + radius, z), f),
                  Edge.make_line(f, d), Edge.make_tangent_arc(d, (0, -1, 0), a)]
    else:
        edges.append(Edge.make_three_point_arc(b, (start, y + radius, z), a))
    return Solid.extrude(Face(Wire(edges)), (stop - start, 0, 0))


def _slider_blank() -> Solid:
    # Two long bearing lands separated by a gently relieved waist, with the
    # rear land directly over the full-width nut reaction plate.
    profile = [(-NOSE, 2.4), (-NOSE + 5, HEIGHT), (9, HEIGHT), (14, 6.1),
               (17, 6.1), (22, HEIGHT), (HEEL, HEIGHT)]
    outline = [(Y + y, Z + h) for y, h in profile] + [(Y + y, Z - h) for y, h in reversed(profile)]
    body = _yz(LEFT, RIGHT, *outline)
    body = body.fillet(RAD, [e for e in body.edges().filter_by(Axis.X) if e.center().Y < Y + HEEL - FIT])
    rims = [e for e in body.edges().filter_by(Axis.Z) if _near(e.center().Y, Y - NOSE)]
    body = body.chamfer(BREAK, None, rims)
    bed = body.faces().filter_by(Axis.Y).sort_by(Axis.Y)[-1]
    body, = body.chamfer(BREAK, None, bed.edges()).solids()
    return body


def _hex_tools() -> tuple[Solid, Solid]:
    # End-load the M4 before fitting the idler. Its far flat bears on the
    # solid heel, not on a printed snap lip. The axle nut loads from +X.
    h = M4_AF / 2
    t = h / sqrt(3)
    rear = xz(Y + THROAT - 1, Y + SEAT, (X - 2*t, Z), (X - t, Z - h), (X + t, Z - h),
              (X + 2*t, Z), (X + t, Z + h), (X - t, Z + h))
    h = M5_AF / 2
    t = h / sqrt(3)
    flank = _yz(RIGHT - NUT_DEPTH, RIGHT + 1, (Y + 2*t, Z), (Y + t, Z - h),
                (Y - t, Z - h), (Y - t - h, Z), (Y - t, Z + h), (Y + t, Z + h))
    return rear, flank


def _tension_bore(start: float, stop: float) -> Solid:
    return Solid.make_cylinder(M4 / 2, stop - start, Plane(origin=(X, start, Z), z_dir=(0, 1, 0)))


def idler_slider() -> Solid:
    slot = box(X - GAP, X + GAP, Y - NOSE - 1, Y + THROAT, Z - HEIGHT - 1, Z + HEIGHT + 1)
    body, = _slider_blank().cut(slot).solids()
    # Conical integral washers grow by 0.6 mm over three layers and clear
    # the flanges. The cylindrical axle gauge continues through both pads.
    pads = [Solid.make_cone(BOSS_R + BOSS, BOSS_R, BOSS,
                            Plane(origin=(X + s*GAP, Y, Z), z_dir=(-s, 0, 0))) for s in p.SIGNS]
    body, = body.fuse(*pads).cut(_drop(LEFT - 1, RIGHT + 1, Y, Z, AXLE/2),
                                   _drop(LEFT - 1, SOCKET, Y, Z, SOCKET_R),
                                   _tension_bore(Y + THROAT, Y + HEEL + 1), *_hex_tools()).clean().solids()
    entries = [e for e in body.edges().filter_by(GeomType.CIRCLE)
               if (_near(e.radius, AXLE / 2) and _near(e.center().X, SOCKET)) or
               (_near(e.radius, M4 / 2) and _near(e.center().Y, Y + HEEL))]
    assert len(entries) == 2
    body, = body.chamfer(LEAD, None, entries).solids()
    body.label, body.color = 'X-Idler-Slider', Color(0.98, 0.56, 0.16)
    return body


def _shell() -> Solid:
    profile = [(TOE, 5.0), (TOE + 3, 8.0), (268, 8.5), (273, SHELL),
               (294, SHELL), (303, SHELL - 1.4), (310, SHELL - 1.4), (END, SHELL)]
    outline = [(y, Z + h) for y, h in profile] + [(y, Z - h) for y, h in reversed(profile)]
    base = _yz(SIDE, FLANK, *outline)
    base = base.fillet(RAD, [e for e in base.edges().filter_by(Axis.X) if e.center().Y < END - FIT])
    # Leave a proud clamping pad at the boom, but neck down to two nearly
    # equal rails beside the slider. Ramp out at 1:2 in the print.
    relief = xy(Z - SHELL - 1, Z + SHELL + 1, (SIDE - 1, 268.0), (SIDE + 1.5, 273.0),
                (SIDE + 1.5, END + 1), (SIDE - 1, END + 1))
    base, = base.cut(relief).solids()
    base = base.fillet(RAD, [e for e in base.edges().filter_by(Axis.Z)
                             if 269 < e.center().Y < 274])
    base = base.fillet(3.2, [e for e in base.edges().filter_by(Axis.Y)
                              if _near(e.center().Z, Z + SHELL) or _near(e.center().Z, Z - SHELL)])
    base = base.chamfer(BREAK, None, base.faces().filter_by(Axis.Y).sort_by(Axis.Y)[-1].edges())
    # Seat on the extrusion end, never the adjacent rail. Carry the full
    # fork opening through both shoulders so no lip reaches into either run.
    clear = box(WING, FLANK + 1, TOE - 1, BOOM_END, Z - SHELL - 1, Z + SHELL + 1)
    rail = box(p.BOOM_X[1] - FIT, FLANK + 1, BOOM_END - 1, BOOM_END + RAIL_RELIEF,
               Z - SHELL - 1, Z + SHELL + 1)
    duct = box(GUIDE_L, GUIDE_R, BOOM_END - 1, CAP, Z - GUIDE_H, Z + GUIDE_H)
    duct = duct.chamfer(0.75, None, duct.edges().filter_by(Axis.Y))
    window = box(X - LANE, X + LANE, BOOM_END - 1, CAP, Z - SHELL - 1, Z + SHELL + 1)
    base, = base.cut(clear, rail, duct, window).clean().solids()
    return base


def _keys() -> list[Solid]:
    # Segmented -X tongue indexes the wing around the two T-nut screws.
    keys: list[Solid] = []
    for start, stop in ((TOE + 1, CLAMPS[0] - 3.1), (CLAMPS[0] + 3.1, CLAMPS[1] - 3.1),
                        (CLAMPS[1] + 3.1, BOOM_END)):
        tongue = xy(BOOM_Z - 2.8, BOOM_Z + 2.8, (WING, start), (KEY, start),
                    (KEY, stop - KEY + WING), (WING, stop))
        tongue, = tongue.chamfer(0.45, None, [e for e in tongue.edges().filter_by(Axis.Y)
                                               if _near(e.center().X, KEY)]).solids()
        keys.append(tongue)
    return keys


def idler_housing() -> Solid:
    shell = _shell()
    holes = [_tension_bore(CAP - 1, END + 1), _drop(SIDE - 1, FLANK + 1, LO, Z, ACCESS, STROKE)]
    for y in CLAMPS:
        holes.extend((_drop(SIDE - 1, COUNTER, y, BOOM_Z, HEAD/2),
                      _drop(SIDE - 1, KEY + 1, y, BOOM_Z, M4/2)))
    shell, = shell.fuse(*_keys()).cut(*holes).clean().solids()
    entries = [e for e in shell.edges().filter_by(GeomType.CIRCLE)
               if (_near(e.radius, HEAD/2) and _near(e.center().X, SIDE)) or
               (_near(e.radius, M4/2) and _near(e.center().Y, END))]
    assert len(entries) == 3
    shell, = shell.chamfer(LEAD, None, entries).solids()
    shell.label, shell.color = 'X-Idler-Housing', Color(0.13, 0.51, 0.62)
    return shell


def _pulley() -> Solid:
    # Pitch cylinder and flange envelope, not a tooth or bearing model.
    a, b = X - HUB/2, X + HUB/2
    wheel, = xhole(a, b, Y, Z, PITCH).fuse(
        xhole(a, a + FLANGE, Y, Z, OD), xhole(b - FLANGE, b, Y, Z, OD)
    ).cut(xhole(a - 1, b + 1, Y, Z, BORE)).clean().solids()
    expected = pi/4 * ((PITCH**2 - BORE**2)*HUB + (OD**2 - PITCH**2)*2*FLANGE)
    assert wheel.is_valid and _near(wheel.volume, expected)
    wheel.label, wheel.color = 'GT2 20T envelope', Color(0.43, 0.49, 0.58)
    return wheel


def _fasteners() -> tuple[list[Shape], list[Shape]]:
    m4, m5 = 'M4-0.7', 'M5-0.8'

    def screw(size: str, length: int) -> Shape:
        return SocketHeadCapScrew(size=size, length=length, fastener_type='iso4762', simple=True)

    def nut(size: str) -> Shape:
        return HexNut(size=size, fastener_type='iso4032', simple=True)

    pull = screw(m4, TENSION_LENGTH).rotate(Axis.X, -90).translate((X, END, Z))
    rear = nut(m4).rotate(Axis.X, 90).translate((X, Y + SEAT, Z))
    bolt = screw(m5, AXLE_LENGTH).rotate(Axis.Y, -90).translate((SOCKET, Y, Z))
    lock = nut(m5).rotate(Axis.Y, 90).rotate(Axis.X, 90).translate((RIGHT - NUT_DEPTH, Y, Z))
    side = screw(m4, CLAMP_LENGTH).rotate(Axis.Y, -90)
    clamps = [side.translate((COUNTER, y, BOOM_Z)) for y in CLAMPS]
    for obj, name in zip([pull, rear, bolt, lock, *clamps],
                         ['M4 tensioner', 'M4 nut', 'M5 axle', 'M5 nut', 'M4 clamp A', 'M4 clamp B']):
        obj.label = name
        obj.color = Color(0.83, 0.64, 0.27) if 'nut' in name else Color(0.26, 0.31, 0.38)
    return [pull, *clamps], [rear, bolt, lock]


def _stock() -> tuple[list[Shape], list[Shape]]:
    fixed, moving = [], []
    for part in _mates():
        (moving if part.label.startswith('mgn12c') else fixed).append(part)
    assert len(fixed) == 2 and len(moving) == 1
    body, tab = [import_step(p.LEGACY / 'parts' / f'{name}.step') for name in ('X-Carriage', 'tabs')]
    other = tab.translate((0, p.TAB_Y[1] - p.TAB_Y[0], 0))
    other.label = 'tabs-2'
    moving.extend([body, tab, other])
    return fixed, [part.translate((0, max(p.X_TRAVEL_Y), 0)) for part in moving]


def _clear(a: Shape, b: Shape, margin: float = 0) -> float:
    aa, bb = a.bounding_box(), b.bounding_box()
    if any(hi < lo for hi, lo in zip(aa.max, bb.min)) or any(hi < lo for hi, lo in zip(bb.max, aa.min)):
        volume = 0
    else:
        common = a.intersect(b)
        volume = sum(s.volume for s in common.solids()) if common else 0
    assert volume <= p.INTERFERENCE_MM3, (a.label, b.label, volume)
    if margin:
        distance = a.distance_to(b)
        assert distance >= margin - 1e-6, (a.label, b.label, distance)
        return distance
    return volume


def _belt(position: float, sign: int, rise: float) -> Solid:
    """Straight tangent plus the corresponding arc to the back of the idler.

    Offset along the belt normal, not vertically: the cord sits halfway
    through the backing, with the full tooth height on the inside.
    """
    start = RACK_END + max(p.X_TRAVEL_Y)
    run, radius = position - start, PITCH / 2
    length_sq = run**2 + rise**2
    tangent = sqrt(length_sq - radius**2)
    ny = (rise*tangent - run*radius) / length_sq
    nz = sign * (rise*radius + run*tangent) / length_sq
    bisector = sqrt(2 + 2*ny)
    x = X - BELT_HALF

    def edge_points(r: float) -> list[tuple[float, float, float]]:
        return [(x, start + (r - radius)*ny, Z + sign*rise + (r - radius)*nz),
                (x, position + r*ny, Z + r*nz),
                (x, position + r*(1 + ny)/bisector, Z + r*nz/bisector),
                (x, position + r, Z)]

    a, b, c, d = edge_points(BELT_INNER)
    e, f, g, h = edge_points(BELT_OUTER)
    wire = Wire([Edge.make_line(a, b), Edge.make_three_point_arc(b, c, d),
                 Edge.make_line(d, h), Edge.make_three_point_arc(h, g, f),
                 Edge.make_line(f, e), Edge.make_line(e, a)])
    belt = Solid.extrude(Face(wire), (2*BELT_HALF, 0, 0))
    assert belt.is_valid and len(belt.solids()) == 1
    return belt


def _gauge(housing: Solid, slider: Solid, wheel: Solid, fixed: list[Shape],
           moving: list[Shape], stock: list[Shape], carriage: list[Shape]) -> None:
    assert HEEL - SEAT >= 4 and SEAT - THROAT >= 3.2 and NUT_DEPTH >= 4.7
    assert LO + SEAT - 3.2 > END - TENSION_LENGTH > HI + PITCH/2 + FIT
    assert AXLE_LENGTH >= RIGHT - SOCKET and _near(2*(GAP - BOSS), SPAN)
    assert min(WING - COUNTER, HEIGHT - M5_AF/2, RIGHT - NUT_DEPTH - X - GAP,
               X - GAP - SOCKET, END - CAP, SHELL - 1.4 - GUIDE_H) >= p.WALL
    assert _near(HI - LO, STROKE) and _near(GUIDE_H - HEIGHT, FIT)
    # Compare to rectangular stock before subtracting the channel and fork.
    for part, estimate in [(housing, (FLANK - SIDE)*(END - BOOM_END)*2*SHELL -
                            (GUIDE_R - GUIDE_L)*(CAP - BOOM_END)*2*GUIDE_H),
                           (slider, 2*HEIGHT*((RIGHT - LEFT)*(HEEL + NOSE) - 2*GAP*(THROAT + NOSE)))]:
        assert part.is_valid and len(part.solids()) == 1
        assert 0.7*estimate < part.volume < 1.2*estimate
    # Cover every intermediate stroke, carriage position and return slope.
    # In the axle frame no tangent or wrap can enter the tooth-tip cylinder.
    sweep = box(X - BELT_HALF, X + BELT_HALF, TOE - 1, HI + BELT_OUTER,
                Z - SHELL - 1, Z + SHELL + 1)
    housing_gap = _clear(housing, sweep, FIT)
    fork_sweep, = sweep.translate((0, Y - HI, 0)).cut(
        xhole(X - GAP, X + GAP, Y, Z, 2*BELT_INNER)).solids()
    slider_gap = _clear(slider, fork_sweep, FIT)
    print(f'Full stroke belt clearance: housing ≥{housing_gap:.6f}, slider ≥{slider_gap:.6f} mm')
    for a, b in product([housing, *fixed], stock):
        _clear(a, b)
    boom = next(obj for obj in stock if obj.label.startswith('20x20_'))
    rail = next(obj for obj in stock if obj.label.startswith('MGN12 '))
    stops = housing.intersect(boom, include_touched=True).faces()
    assert sum(face.area for face in stops) > 0
    assert LO - sqrt(2)*ACCESS - BOOM_END - RAIL_RELIEF >= 3*p.NOZZLE
    _clear(housing, rail, RAIL_RELIEF)
    for a, b in combinations([housing, *fixed], 2):
        _clear(a, b)
    for a, b in combinations([slider, wheel, *moving], 2):
        _clear(a, b)
    for position in (LO, HI):
        translated = [part.translate((0, position - Y, 0)) for part in [slider, wheel, *moving]]
        for a, b in product(translated, [housing, *fixed, *stock]):
            _clear(a, b)
        # Check both a below-boom limiting return mirrored from the rack
        # and the level return to a drive of equal pitch diameter. The
        # pulley intentionally meshes with the belt; it is not a guard.
        for name, sign, rise in (('upper', 1, PITCH_Z - Z), ('lower', -1, PITCH_Z - Z),
                                 ('level return', -1, PITCH/2)):
            belt = _belt(position, sign, rise)
            h = _clear(housing, belt, FIT)
            s = _clear(translated[0], belt, FIT)
            for item in [*fixed, *translated[2:]]:
                _clear(item, belt, FIT)
            print(f'Y={position:.2f} {name}: belt clearance housing {h:.6f}, slider {s:.6f} mm')
        gap = housing.distance_to(translated[0])
        assert _near(gap, FIT), gap
        closest = min(_clear(a, b, 2.0) for a, b in product([housing, *fixed, *translated], carriage))
        print(f'Y={position:.2f}: interference 0.000 mm³, slide gap {gap:.3f} mm, '
              f'X_max clearance {closest:.6f} mm', flush=True)


def _preview(parts: list[Shape], target: Path, crop: Solid | None = None) -> None:
    shapes = []
    for obj in parts:
        if crop is None:
            shapes.append(obj)
        else:
            section = obj.intersect(crop)
            if section:
                cut = Compound(section.solids())
                cut.color, cut.label = obj.color, obj.label
                shapes.append(cut)
    if not export_step(Compound(children=shapes, label='X idler take-up'), target):
        raise OSError(target)


def _render(source: Path, name: str, direction: str, zoom: float) -> None:
    target = p.ROOT / f'xidler_v2_{name}.png'
    renderer = which('f3d')
    if not renderer:
        raise FileNotFoundError('f3d not found on PATH')
    run([renderer, '--rendering-backend=osmesa', '--up=+Z', '--edges', '--line-width=0.4',
         '--grid=false', '--axis=false', '--filename=false', '--verbose=error',
         '--resolution=1400,1000', '--background-color=#edf0f3', '--anti-aliasing=fxaa',
         '--light-intensity=1.45', f'--camera-direction={direction}', f'--camera-zoom-factor={zoom}',
         f'--output={target.as_posix()}', source.as_posix()], check=True)


def main() -> None:
    housing, slider, wheel = idler_housing(), idler_slider(), _pulley()
    fixed, moving = _fasteners()
    stock, carriage = _stock()
    _gauge(housing, slider, wheel, fixed, moving, stock, carriage)
    for part in (housing, slider):
        export_part(part.label, part)
    unit = [housing, slider, wheel, *fixed, *moving]
    _preview([*unit, *stock, *carriage], p.ROOT / 'xidler_v2_mated.step')
    with TemporaryDirectory() as tmp:
        section, detail = Path(tmp) / 'section.step', Path(tmp) / 'detail.step'
        _preview(unit, section, box(SIDE - 1, FLANK + 1, 268, END + 6, Z - SHELL - 1, Z))
        _preview([*unit, *stock, *carriage], detail, box(60, 170, 194, END + 6, 0, 50))
        _render(section, 'section', '0.12,-0.008,-1', 0.92)
        _render(detail, 'mated', '1,-0.68,-0.88', 1.02)
    _render(p.PARTS / f'{housing.label}.step', 'housing_iso', '1,0.8,-0.92', 1.04)
    _render(p.PARTS / f'{slider.label}.step', 'slider_iso', '-0.27,1,-0.40', 1.03)


if __name__ == '__main__':
    main()
