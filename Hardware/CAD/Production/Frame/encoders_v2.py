"""AS5600 endbell clamps. Run as Hardware.CAD.Production.Frame.encoders_v2 from repo root.

Local +Z is the print direction, zero is the rear motor face, +X is the
connector and +Y is the pinch. The clamp never uses the recessed case screws.
"""

from __future__ import annotations

from math import isclose, sqrt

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

from Hardware.CAD.Archive.Redesign_Legacy.build_redesign import (
    box,
    export_part,
    xhole,
    xy,
    zhole,
)
from Hardware.CAD.Production.Frame import assembly_params as p
from Hardware.CAD.Production.Frame.audit_baseline import parse_stpx, transform_shape

# The bought-in endbells have 33.92 mm flats and 4.24 x 45° corners.
MOTOR, BEVEL, SLIP = 21.2, 4.24, 0.18
SKIRT, THICKNESS = 11.6, 2.3
OUTER = MOTOR + SLIP + THICKNESS
CORNER, BREAK, LEAD = 3.5, 0.8, 0.3
RIM_BREAK = p.LAYER
CHAMBER, DECK, BASE = 19.1, 2.0, -8.0
FLOOR = BASE + DECK
BOSS, BLEND = 6.6, 0.9
PIN_D, PIN_HEIGHT = 3.35, 1.4
PCB_BOSS, PCB_CLEARANCE, PCB_INSERT_LENGTH = 7.8, 3.4, 3.0
PCB_SCREW_LENGTH, WAFER_D, WAFER_HEIGHT = 6.0, 6.0, 0.8
SOCKET, SOCKET_RADIUS = 12.8, 2.0
EXIT, WINDOW, SPAN, EXIT_RADIUS = 17.7, 6.5, 18.0, 2.5
XHP_WIDTH, XHP_SPAN = 5.7, 12.3  # JST XHP-4 including the flange
SLIT, ROOT, RELIEF = 1.6, 14.4, 1.8
# Install the insert from the outside (-X), screw in from +X. The last
# 1.8 mm of the insert ear is a clearance bore, not an unsupported shoulder.
HEAD, INSERT = SLIT / 2 + 4.2, SLIT / 2 + 5.8
CLEARANCE, PILOT, DEPTH = 3.2, 4.0, 4.0
SCREW_Y, SCREW_Z = 29.5, 6.0
TOE, HEEL, ROOT_RADIUS = 34.6, -7.0, 1.6
INSERT_OD, FLOW_WIDTH = 4.5, 2 * p.NOZZLE


def _near(a: float, b: float) -> bool:
    return isclose(a, b, abs_tol=1e-5)


def _octagon(offset: float, bottom: float, top: float) -> Solid:
    # Offset the diagonal normal, not the intercept: same slip on all 8 faces.
    a = MOTOR + offset
    b = MOTOR - BEVEL + (sqrt(2) - 1) * offset
    return xy(bottom, top, (-b, -a), (b, -a), (a, -b), (a, b),
              (b, a), (-b, a), (-a, b), (-a, -b))


def _blank() -> Solid:
    shell = _octagon(SLIP + THICKNESS, BASE, SKIRT)
    shell = shell.fillet(CORNER, shell.edges().filter_by(Axis.Z))
    rim = [e for e in shell.edges() if _near(e.center().Z, BASE)]
    shell = shell.chamfer(BREAK, None, rim)
    # Preserve the full ear edge break. Limit the skirt chamfer to one
    # layer so even the rounded corners clear the sharp motor lead-in.
    top = [e for e in shell.edges() if _near(e.center().Z, SKIRT)]
    skirt = shell.chamfer(RIM_BREAK, None, top)
    # A tangent 45° buttress carries the ears out from the back cap. The
    # rounded nose is above the bed, leaving a broad flat for each tool.
    profile = [(OUTER - 1, HEEL - 1), (TOE, HEEL + TOE - OUTER),
               (TOE, SKIRT), (OUTER - 1, SKIRT)]
    ear = Solid.extrude(Face(Wire.make_polygon([(-INSERT, y, z) for y, z in profile])),
                        (INSERT + HEAD, 0, 0))
    ear = ear.fillet(CORNER, [e for e in ear.edges().filter_by(Axis.X) if _near(e.center().Y, TOE)])
    shell, = shell.fuse(ear).clean().solids()
    roots = [e for e in shell.edges().filter_by(Axis.Z) if _near(e.center().Y, OUTER)
             and (_near(e.center().X, -INSERT) or _near(e.center().X, HEAD))]
    shell = shell.fillet(ROOT_RADIUS, roots)
    rim = [e for e in shell.edges() if _near(e.center().Z, SKIRT) and e.center().Y < 0]
    shell, = shell.chamfer(BREAK, None, rim).solids()
    shell, = shell.fuse(skirt).clean().solids()
    return shell


def _teardrop(start: float, end: float, diameter: float) -> Solid:
    radius = diameter / 2
    t = radius / sqrt(2)
    left, right = [(start, SCREW_Y + sign * t, SCREW_Z + t) for sign in p.SIGNS]
    peak = (start, SCREW_Y, SCREW_Z + 2 * t)
    arc = Edge.make_three_point_arc(left, (start, SCREW_Y, SCREW_Z - radius), right)
    wire = Wire([arc, Edge.make_line(right, peak), Edge.make_line(peak, left)])
    return Solid.extrude(Face(wire), (end - start, 0, 0))


def _collar() -> Solid:
    cavity = box(-CHAMBER, CHAMBER, -CHAMBER, CHAMBER, FLOOR, SKIRT + 1)
    cavity = cavity.fillet(6, cavity.edges().filter_by(Axis.Z))
    bore = _octagon(SLIP, 0, SKIRT + 1)
    shell, = _blank().cut(cavity, bore).clean().solids()
    lead = [e for e in shell.edges() if _near(e.center().Z, SKIRT) and
            _near(max(abs(e.center().X), abs(e.center().Y)), MOTOR + SLIP)]
    diagonal = [e for e in shell.edges() if _near(e.center().Z, SKIRT) and
                _near(abs(e.center().X) + abs(e.center().Y), 2 * MOTOR - BEVEL + sqrt(2) * SLIP)]
    shell = shell.chamfer(LEAD, None, [*lead, *diagonal])
    # The 11.43 mm boss begins just 0.254 mm above the datum. Keep the
    # ledge below the socket; the open U lets the connector slide in axially.
    jst = box(MOTOR - 1, OUTER + 1, -SOCKET, SOCKET, 0, SKIRT + 1)
    jst = jst.fillet(SOCKET_RADIUS, [e for e in jst.edges().filter_by(Axis.X) if _near(e.center().Z, 0)])
    shell, = shell.cut(jst).clean().solids()
    mouth = [e for e in shell.edges().filter_by(Axis.X) if _near(e.center().Z, SKIRT)
             and _near(abs(e.center().Y), SOCKET)]
    shell = shell.fillet(SOCKET_RADIUS, mouth)
    # The slit continues through the cap to a circular strain relief rather
    # than ending in a sharp notch at the base of an otherwise rigid ring.
    slit = box(-SLIT / 2, SLIT / 2, ROOT, TOE + 1, BASE - 1, SKIRT + 1)
    relief = zhole(0, ROOT, BASE - 1, FLOOR + 1, 2 * RELIEF)
    drill = _teardrop(-INSERT - 1, HEAD + 1, CLEARANCE)
    pilot = _teardrop(-INSERT - 1, -INSERT + DEPTH, PILOT)
    # A narrow melt gutter opposite the roof takes displaced plastic as the
    # knurls are sunk. It stays inside the insert OD and stops at the shoulder.
    gutter = box(-INSERT - 1, -INSERT + DEPTH, SCREW_Y - FLOW_WIDTH / 2, SCREW_Y + FLOW_WIDTH / 2,
                 SCREW_Z - INSERT_OD / 2, SCREW_Z)
    shell, = shell.cut(slit, relief, drill, pilot, gutter).clean().solids()
    return shell


def _sites(x_axis: bool, *, locating: bool) -> list[tuple[float, float]]:
    # Opposite pins constrain the IC midpoint; screw shanks are not datums.
    return [(-v, u) if x_axis else (u, v) for u, v in p.PCB_PADS if (u * v > 0) == locating]


def _exit_box(x_axis: bool, width: float, span: float) -> Solid:
    # Continue through the chamber shoulder up to the motor bore. A blind
    # cut here would leave a roof across the outboard part of the plug path.
    path = box(-EXIT - width / 2, -EXIT + width / 2, -span / 2, span / 2, BASE - 1, SKIRT + 1)
    return path.rotate(Axis.Z, 90) if x_axis else path


def _board(x_axis: bool) -> Solid:
    cfg = p.ENC_X if x_axis else p.ENC_Z
    seat = cfg.seat - cfg.end
    locators = _sites(x_axis, locating=True)
    screws = _sites(x_axis, locating=False)
    bosses = [zhole(u, v, FLOOR, seat, BOSS) for u, v in locators]
    bosses.extend(zhole(u, v, FLOOR, seat, PCB_BOSS) for u, v in screws)
    shell, = _collar().fuse(*bosses).clean().solids()
    roots = [e for e in shell.edges().filter_by(GeomType.CIRCLE)
             if _near(e.center().Z, FLOOR) and any(_near(e.radius, d / 2) for d in (BOSS, PCB_BOSS))]
    shell = shell.fillet(BLEND, roots)
    # The four actual 2.54-pitch SDA/SCL/power vias are on the -X side of
    # the board. Exit axially just outside this edge, clear of all four pads.
    path = _exit_box(x_axis, WINDOW, SPAN)
    exit_slot = path.fillet(EXIT_RADIUS, path.edges().filter_by(Axis.Z))
    for sites, diameter in ((locators, BOSS), (screws, PCB_BOSS)):
        for u, v in sites:
            assert exit_slot.distance_to((u, v, FLOOR)) >= diameter / 2 + BLEND + p.WALL
    assert exit_slot.distance_to((0, ROOT, FLOOR)) >= RELIEF + LEAD + p.WALL
    # Sink M3×3×4.5 inserts flush from the seat. A smaller through bore
    # clears the screw tip and gives displaced plastic somewhere to go.
    drills = [zhole(u, v, BASE - 1, seat + 1, PCB_CLEARANCE) for u, v in screws]
    drills.extend(zhole(u, v, FLOOR, seat + 1, PILOT) for u, v in screws)
    shell, = shell.cut(exit_slot, *drills).clean().solids()
    shoulders = [e for e in shell.edges().filter_by(Axis.Z)
                 if _near(e.center().Y if x_axis else e.center().X, -CHAMBER)
                 and abs(e.center().X if x_axis else e.center().Y) < SPAN / 2]
    assert len(shoulders) == 2
    shell = shell.fillet(ROOT_RADIUS, shoulders)
    edges = [e for e in shell.edges().filter_by(GeomType.CIRCLE)
             if _near(e.center().Z, BASE) and (_near(e.radius, EXIT_RADIUS) or _near(e.radius, PCB_CLEARANCE / 2))]
    shell, = shell.chamfer(LEAD, None, edges).solids()
    pins = [zhole(u, v, seat, seat + PIN_HEIGHT, PIN_D) for u, v in locators]
    shell, = shell.fuse(*pins).clean().solids()
    tips = [e for e in shell.edges().filter_by(GeomType.CIRCLE)
            if _near(e.center().Z, seat + PIN_HEIGHT) and _near(e.radius, PIN_D / 2)]
    shell, = shell.chamfer(LEAD, None, tips).solids()
    return shell


def _mount(part: Solid, x_axis: bool) -> Solid:
    if x_axis:
        return part.rotate(Axis.Z, 180).rotate(Axis.Y, 90).translate((p.X_END, p.X_AXIS_Y, p.X_AXIS_Z))
    return part.translate((p.SCREW_X, 0, p.Z_END))


def _housing(x_axis: bool) -> Solid:
    part = _mount(_board(x_axis), x_axis)
    part.label = 'Encoder-Housing-x' if x_axis else 'Encoder-Housing-z'
    part.color = Color(0.13, 0.51, 0.62)
    return part


def encoder_z() -> Solid:
    return _housing(False)


def encoder_x() -> Solid:
    return _housing(True)


def _stock() -> dict[str, Shape]:
    colors = {'6627T91': (0.2, 0.24, 0.3), '6627T92': (0.2, 0.24, 0.3),
              'AS5600': (0.09, 0.48, 0.3), 'magnet': (0.75, 0.77, 0.82),
              '6709K302': (0.47, 0.55, 0.62), '6709K12': (0.4, 0.45, 0.5), '4040': (0.4, 0.45, 0.5)}
    stock: dict[str, Shape] = {}
    raw: dict[str, Shape] = {}
    for item in parse_stpx(p.BASELINE / 'FullAsm.stpx'):
        file = item['file']
        key = next((k for k in colors if file.startswith(k)), None)
        if key is None:
            continue
        if file not in raw:
            raw[file] = import_step(p.source_step(file))
        mate = transform_shape(raw[file], item['matrix'])
        mate.color = Color(*colors[key])
        if key in ('AS5600', 'magnet'):
            key += '-z' if mate.bounding_box().min.Z < 0 else '-x'
        mate.label = key
        stock[key] = mate
    for name in ('X-StepperMount', 'Z-StepperMount', 'ZGantry'):
        mate = import_step(p.PARTS / f'{name}.step')
        mate.label = name
        mate.color = Color(0.37, 0.52, 0.62)
        stock[name] = mate
    return stock


def _check_features(part: Solid, x_axis: bool) -> None:
    cfg = p.ENC_X if x_axis else p.ENC_Z
    local = (part.translate((-p.X_END, -p.X_AXIS_Y, -p.X_AXIS_Z)).rotate(Axis.Y, -90).rotate(Axis.Z, 180)
             if x_axis else part.translate((-p.SCREW_X, 0, -p.Z_END)))
    assert _near(local.bounding_box().size.Z, SKIRT - BASE)
    plug = _exit_box(x_axis, XHP_WIDTH, XHP_SPAN)
    assert local.distance_to(plug) >= p.FIT
    assert OUTER - BREAK - (EXIT + WINDOW / 2 + LEAD) >= p.WALL
    rim = [e for e in local.edges().filter_by(Axis.Y) if _near(e.center().Z, SKIRT)]
    lands = [e for e in rim if _near(e.center().X, OUTER - RIM_BREAK)]
    inside = [e for e in rim if _near(e.center().X, MOTOR + SLIP + LEAD)]
    corners = [e for e in local.edges().filter_by(GeomType.CIRCLE)
               if _near(e.center().Z, SKIRT) and _near(e.radius, CORNER - RIM_BREAK)]
    assert len(lands) == len(inside) == 2 and min(e.length for e in lands) >= p.WALL
    assert min(arc.distance_to(edge) for arc in corners for edge in inside) >= p.WALL
    cylinders = local.faces().filter_by(GeomType.CYLINDER)
    seat = cfg.seat - cfg.end
    for locating, diameter, bottom, top in (
        (True, PIN_D, seat, seat + PIN_HEIGHT - LEAD),
        (False, PILOT, FLOOR, seat),
        (False, PCB_CLEARANCE, BASE + LEAD, FLOOR),
    ):
        features = [f.bounding_box() for f in cylinders if f.radius is not None
                    and _near(f.radius, diameter / 2) and _near(f.bounding_box().min.Z, bottom)]
        assert len(features) == 2
        for x, y in _sites(x_axis, locating=locating):
            feature, = [b for b in features if _near(b.center().X, x) and _near(b.center().Y, y)]
            assert _near(feature.max.Z, top)
    assert PIN_HEIGHT < p.PCB_THICKNESS
    assert seat - FLOOR >= PCB_INSERT_LENGTH + 0.4
    assert PCB_INSERT_LENGTH <= PCB_SCREW_LENGTH - p.PCB_THICKNESS < seat - BASE
    # Measure the actual bearing land after the ear perimeter breaks, both
    # at the teardrop peak and around the OD of the seated brass insert.
    land, = [f for f in local.faces().filter_by(GeomType.PLANE) if _near(f.center().X, -INSERT)]
    pilot, = land.inner_wires()
    assert land.outer_wire().distance_to(pilot) >= 1.8
    assert land.outer_wire().distance_to((-INSERT, SCREW_Y, SCREW_Z)) >= INSERT_OD / 2 + 1.8
    assert min(THICKNESS, DECK, (BOSS - PIN_D) / 2, (PCB_BOSS - INSERT_OD) / 2,
               INSERT - DEPTH - SLIT / 2) >= p.WALL
    assert DECK >= 2 and HEAD + INSERT <= 12


def _check(part: Solid, stock: dict[str, Shape], x_axis: bool) -> None:
    assert part.is_valid and len(part.solids()) == 1
    assert 12 <= part.volume * p.PLA_G_CM3 / 1000 <= 18
    _check_features(part, x_axis)
    bounds = part.bounding_box()
    if x_axis:
        # Z travel leaves these XY separations invariant. Other X motor
        # components and the saddle share the housing's Z translation.
        assert bounds.max.Y < min(stock[k].bounding_box().min.Y for k in ('4040', '6709K302', '6709K12'))
    else:
        assert bounds.min.X >= p.RAIL_X[1] + 1.8
    cfg = p.ENC_X if x_axis else p.ENC_Z
    face = cfg.pcb_face - cfg.end
    board = stock['AS5600-x' if x_axis else 'AS5600-z']
    lifted = board.translate((p.LAYER, 0, 0) if x_axis else (0, 0, p.LAYER))
    # Check the wafer and thread envelopes separately from the printed part.
    # The Z endbell is flat: a 0.8 mm head does NOT fit its 0.6 mm gap.
    for u, v in _sites(x_axis, locating=False):
        head = _mount(zhole(u, v, face, face + WAFER_HEIGHT, WAFER_D), x_axis)
        shaft = _mount(zhole(u, v, face - PCB_SCREW_LENGTH, face, 3.0), x_axis)
        for envelope in (head, shaft):
            for mate in (part, board):
                common = envelope.intersect(mate)
                assert not common or sum(s.volume for s in common.solids()) <= p.INTERFERENCE_MM3
        stop = head.intersect(lifted)
        assert stop and sum(s.volume for s in stop.solids()) > p.INTERFERENCE_MM3
    margin = -face - WAFER_HEIGHT
    print(f'{part.label}: wafer allowance {-face:.3f} mm, nominal margin {margin:+.3f} mm'
          + (' — NOT CLEAR of motor; measure hardware before assembly' if margin <= 0 else ''))
    paths = [_mount(xhole(start, end, SCREW_Y, SCREW_Z, 7.0), x_axis)
             for start, end in ((-70, -INSERT), (HEAD, 70))]
    tools = Compound(children=paths)
    common = tools.intersect(part)
    assert not common or sum(s.volume for s in common.solids()) <= p.INTERFERENCE_MM3
    for name, mate in stock.items():
        for shape in (part, tools):
            common = shape.intersect(mate)
            volume = sum(s.volume for s in common.solids()) if common else 0.0
            assert volume <= p.INTERFERENCE_MM3, (part.label, name, volume)
            if shape is part:
                print(f'{part.label} / {name}: {volume:.6f} mm³')


def main() -> None:
    stock = _stock()
    for axis, part, motor, neighbor in [('z', encoder_z(), '6627T92', '6709K302'),
                                        ('x', encoder_x(), '6627T91', 'X-StepperMount')]:
        _check(part, stock, axis == 'x')
        export_part(part.label, part)
        mates = [stock[k] for k in (motor, f'AS5600-{axis}', f'magnet-{axis}', neighbor)]
        preview = Compound(children=[part, *mates], label=f'{axis.upper()} endbell clamp')
        target = p.ROOT / f'encoders_v2_mated_{axis}.step'
        if not export_step(preview, target):
            raise OSError(target)


if __name__ == '__main__':
    main()
