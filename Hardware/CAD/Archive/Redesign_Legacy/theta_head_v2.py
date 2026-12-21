"""Zero-lathe theta head. Run as Hardware.CAD.Archive.Redesign_Legacy.theta_head_v2.

Local +X points from the spindle to the motor. Z=0 is the deck underside,
not the top of the plate. The removable barrel slips over the split journal
before either bearing; stack both races face-to-face without a preload shim.
Insert the fitting from below and tighten the collar against the metal flats.
Keep the PU service loop free and unwind at +/-180 degrees.
"""

from __future__ import annotations

from itertools import combinations, product
from math import atan2, cos, degrees, dist, isclose, pi, radians, sin, sqrt
from pathlib import Path
from shutil import which
from subprocess import run
from tempfile import TemporaryDirectory

import trimesh
from bd_warehouse.fastener import HexNut, SocketHeadCapScrew
from build123d import (
    Axis,
    Color,
    Compound,
    Face,
    Plane,
    Solid,
    Wire,
    export_gltf,
    export_stl,
    import_step,
)
from build123d.topology.shape_core import Shape
from py_gearworks import SpurGear

from Hardware.CAD.Archive.Redesign_Legacy.build_redesign import (
    bed_down,
    box,
    checked_step,
    finish,
    xy,
    xz,
    zhole,
)
from Hardware.CAD.Archive.Redesign_Legacy.xcarriage_v2 import _mates
from Hardware.CAD.Production.Frame import assembly_params as p

DISTANCE = dist(p.NEMA11, p.SPINDLE)
ANGLE = degrees(atan2(p.NEMA11[1] - p.SPINDLE[1], p.NEMA11[0] - p.SPINDLE[0]))
DECK = p.DECK_TOP - p.PAYLOAD_Z
MOTOR_BODY, MOTOR_LENGTH, SHAFT_LENGTH, SHAFT = 28.0, 28.0, 15.0, 5.0
BEARING_ID, BEARING_OD, BEARING_H = 20.0, 32.0, 7.0
MPCF_H, MPCF_AF, MPCF_GRIP, RELEASE = 28.0, 14.0, 10.0, 12.0
LIP_DROP, HOSE = 20.8, 6.0
MODULE, TEETH, THINNING = 1.0, 30, 0.12
JOURNAL, SOCKET, SEAT, SHAFT_BORE = 20.0, 14.16, 32.16, 5.10
INSERT, PILOT, INSERT_H, CLEAR = 4.5, 4.1, 3.0, 3.2
PILOT_DEPTH, POST_DEPTH = 4.2, 6.0
POST_R, POST_PCD, ARM_R = 4.6, 43.0, 4.6
POST_ANGLES = (72, 180, 288)
CAP_R, BARREL_R, RACE_OPENING, LAND = 15.0, 19.0, 28.6, 23.4
CAP_BOTTOM, GEAR_TOP, FACE, HUB_TOP = -6.4, -7.0, 4.8, -0.4
GEAR_END = GEAR_TOP - FACE
BARREL_TOP, SEAT_THICK, ENDPLAY, RETAINER = GEAR_END - 0.6, 3.0, 0.2, 3.0
BEARING_TOP = BARREL_TOP - SEAT_THICK
BEARING_END = BEARING_TOP - 2 * BEARING_H
RING_TOP, RING_END = BEARING_END - ENDPLAY, BEARING_END - ENDPLAY - RETAINER
# The ears rotate past the M3x25 heads, not just the retainer's flat face.
COLLAR_TOP, COLLAR_H = RING_END - 3.6, 8.0
COLLAR_END = COLLAR_TOP - COLLAR_H
SOCKET_END, SEAL = COLLAR_END - 0.6, COLLAR_END - 1.0
FLANGE, RECESS = 1.6, DECK - p.CUP.grip
CAP_SCREW, BARREL_SCREW, CLAMP_SCREW = 10, 25, 12
PINCH_X, CLAMP_X, GRIP, SLIT = 7.0, 15.6, 4.5, 1.2
CLAMP_BORE, CLAMP_OD = 20.16, 25.6
BREAK = 0.5
TEAL, AQUA, ORANGE = '#217E92', '#389EAC', '#EF9038'
DARK, STEEL, SILVER, GOLD, BLUE = '#293C50', '#74889E', '#C0CFDB', '#CA903E', '#2172B9'


def polar(radius: float, angle: float) -> tuple[float, float]:
    return radius * cos(radians(angle)), radius * sin(radians(angle))


POSTS = tuple(polar(POST_PCD / 2, a) for a in POST_ANGLES)
BOLTS = tuple(
    polar(dist((x, y), p.SPINDLE), degrees(atan2(y - p.SPINDLE[1], x - p.SPINDLE[0])) - ANGLE)
    for x, y in p.CUP_HOLES
)


def cyl(d: float, low: float, high: float) -> Solid:
    return zhole(0, 0, low, high, d)


def hexagon(af: float, low: float, high: float) -> Solid:
    return xy(low, high, *(polar(af / sqrt(3), a) for a in range(0, 360, 60)))


def edges_at(body: Solid, z: float):
    return [
        e
        for e in body.edges()
        if isclose(e.bounding_box().min.Z, z, abs_tol=1e-5)
        and isclose(e.bounding_box().max.Z, z, abs_tol=1e-5)
    ]


def bevel(body: Solid, *heights: float) -> Solid:
    (result,) = body.chamfer(BREAK, None, [e for z in heights for e in edges_at(body, z)]).solids()
    return result


def lobes(radius: float, low: float, high: float) -> Solid:
    """The same three radiused bolting pads register every stationary layer."""
    arm = box(8, POST_PCD / 2, -ARM_R, ARM_R, low, high)
    (arm,) = arm.fuse(zhole(POST_PCD / 2, 0, low, high, ARM_R * 2)).clean().solids()
    (plate,) = (
        cyl(2 * radius, low, high).fuse(*(arm.rotate(Axis.Z, a) for a in POST_ANGLES)).clean().solids()
    )
    roots = [
        e
        for e in plate.edges().filter_by(Axis.Z)
        if isclose(dist((e.center().X, e.center().Y), (0, 0)), radius, abs_tol=1e-5)
    ]
    (plate,) = plate.fillet(3, roots).solids()
    return plate


def cartridge() -> Solid:
    top = bevel(lobes(CAP_R, CAP_BOTTOM, 0), 0)
    feet = [zhole(x, y, BARREL_TOP, CAP_BOTTOM, POST_R * 2) for x, y in POSTS]
    holes = [cyl(7.2, CAP_BOTTOM - 1, 1)]
    holes.extend(zhole(x, y, -PILOT_DEPTH, 1, PILOT) for x, y in BOLTS)
    holes.extend(zhole(x, y, BARREL_TOP - 1, BARREL_TOP + POST_DEPTH, PILOT) for x, y in POSTS)
    return finish(top, feet, holes)


def bearing_plate(retainer: bool) -> Solid:
    low, high = (RING_END, RING_TOP) if retainer else (RING_TOP, BARREL_TOP)
    blank = bevel(lobes(BARREL_R, low, high), low, high)
    holes = [zhole(x, y, low - 1, high + 1, CLEAR) for x, y in POSTS]
    holes.append(cyl(RACE_OPENING, low - 1, high + 1))
    if not retainer:
        holes.append(cyl(SEAT, low - 1, BEARING_TOP))
        holes.append(Solid.make_cone(SEAT / 2 + BREAK, SEAT / 2, BREAK, Plane(origin=(0, 0, low))))
    return finish(blank, [], holes)


def filler() -> Solid:
    # At R7.75 the Ø20 pilot would leave only a 0.65 web. Open its slots
    # outwards; the thicker, wider face carries the entire socket head.
    top = DECK + FLANGE
    flange = cyl(22.6, DECK, top).cut(box(10, 15, -15, 15, DECK - 1, top + 1))
    pilot = cyl(20, DECK - RECESS, DECK)
    slots = [
        box(7.7, 12, -CLEAR / 2, CLEAR / 2, DECK - RECESS - 1, DECK).rotate(Axis.Z, degrees(atan2(y, x)))
        for x, y in BOLTS
    ]
    holes = [zhole(x, y, DECK - RECESS - 1, top + 1, CLEAR) for x, y in BOLTS]
    return finish(flange.solids()[0], [pilot], [*slots, *holes, cyl(8.5, 0, top + 1)])


def gear_blank() -> Solid:
    # Extrude the actual gearworks root trochoids and involutes. No helical
    # sections or loft approximation are needed on a straight spur gear.
    profile = SpurGear(TEETH, module=MODULE, backlash=THINNING, dedendum_coefficient=1.25)
    return Solid.extrude(Face(profile.build_boundary_wire()), (0, 0, FACE)).translate((0, 0, GEAR_END))


def spindle(blank: Solid) -> Solid:
    journal = cyl(JOURNAL, SOCKET_END, BEARING_TOP)
    thrust = cyl(LAND, BEARING_TOP, GEAR_END)
    slots = [
        box(5, 12, -SLIT / 2, SLIT / 2, SOCKET_END - 1, BEARING_END - 0.6).rotate(Axis.Z, a)
        for a in range(0, 360, 120)
    ]
    return finish(blank, [journal, thrust], [hexagon(SOCKET, SOCKET_END - 1, GEAR_TOP + 1), *slots])


def pinch(pin: bool, blank: Solid | None = None) -> Solid:
    """Tangential screw, open anti-rotation nut fence and printable octagonal tunnel."""
    x, low, high = (PINCH_X, GEAR_TOP, HUB_TOP) if pin else (CLAMP_X, COLLAR_END, COLLAR_TOP)
    z = (low + high) / 2
    rim = cyl(10.6 if pin else CLAMP_OD, low, high)
    lug = box(x - 5.5, x + 4.6, -GRIP, GRIP, low, high)
    stop = box(x + 2.9, x + 4.6, GRIP, GRIP + 2.6, low, high)
    (ear,) = lug.fuse(stop).clean().solids()
    outer = [e for e in ear.edges().filter_by(Axis.Z) if e.center().X > x + 4]
    (ear,) = ear.fillet(1.2, outer).solids()
    (body,) = rim.fuse(ear).clean().solids()
    body = bevel(body, high) if pin else bevel(body, low)
    if not pin:
        # Flat spring back opposite the gap: 1.92 mm flexure at its thinnest.
        (body,) = body.cut(box(-15, -12, -6, 6, low - 1, high + 1)).solids()
    extras: list[Solid] = []
    if pin:
        assert blank is not None
        extras.append(blank.rotate(Axis.Z, 180 / TEETH))
    else:
        extras.append(cyl(LAND, high, BEARING_END - ENDPLAY))
    r = 1.65
    k = r * (sqrt(2) - 1)
    tunnel = xz(
        -9,
        9,
        *(
            (x + u, z + v)
            for u, v in ((r, k), (k, r), (-k, r), (-r, k), (-r, -k), (-k, -r), (k, -r), (r, -k))
        ),
    )
    slit = box(0, x + 4.8, -SLIT / 2, SLIT / 2, low - 1.6, BEARING_END + 1 if not pin else high + 1)
    bore = cyl(SHAFT_BORE if pin else CLAMP_BORE, min(GEAR_END, low) - 1, 1)
    return finish(body, extras, [tunnel, slit, bore])


def coupon() -> Solid:
    pad = box(13, 31, -6, 6, 0, 2)
    boss = zhole(31, 0, 0, 2, 23)
    sample = zhole(31, 0, 2, 8, JOURNAL)
    tab = zhole(0, 21, 0, 5, 11)
    ring = cyl(38, 0, 5)
    return finish(
        ring,
        [pad, boss, sample, tab],
        [
            cyl(SEAT, -1, 6),
            hexagon(SOCKET, -1, 9).translate((31, 0, 0)),
            zhole(0, 21, -1, 6, SHAFT_BORE),
        ],
    )


def designs() -> dict[str, Solid]:
    blank = gear_blank()
    return {
        'Cartridge': cartridge(),
        'FillerPlate': filler(),
        'Barrel': bearing_plate(False),
        'Retainer': bearing_plate(True),
        'SpindleGear': spindle(blank),
        'HexClamp': pinch(False),
        'Pinion': pinch(True, blank).translate((DISTANCE, 0, 0)),
        'FitCoupon': coupon(),
    }


def world(item: Solid) -> Solid:
    return item.rotate(Axis.Z, ANGLE).translate((*p.SPINDLE, p.PAYLOAD_Z))


def export_parts(parts: dict[str, Solid]) -> dict[str, Solid]:
    layout: dict[str, Solid] = {}
    for name, part in parts.items():
        assert part.is_valid and len(part.solids()) == 1, name
        placed = part if name == 'FitCoupon' else world(part)
        bed = bed_down(
            part, '+Z' if name in ('Cartridge', 'FillerPlate', 'Barrel', 'SpindleGear') else '-Z'
        )
        stem = 'Theta-' + name
        checked_step(placed, p.LEGACY / 'parts' / f'{stem}.step')
        checked_step(bed, p.LEGACY / 'parts_print' / f'{stem}_print.step')
        path = p.LEGACY / 'parts' / f'{stem}.stl'
        if not export_stl(bed, path, tolerance=0.025, angular_tolerance=0.08):
            raise OSError(path)
        mesh = trimesh.load_mesh(path)
        assert mesh.is_watertight and mesh.is_winding_consistent and mesh.is_volume, name
        assert isclose(mesh.volume, part.volume, rel_tol=0.002), (name, mesh.volume, part.volume)
        print(
            f'{stem}: valid={part.is_valid} solids={len(part.solids())} watertight={mesh.is_watertight} '
            f'V={part.volume:.3f} mass={part.volume * p.PLA_G_CM3 / 1000:.3f} g '
            f'world={placed.bounding_box().size} bed={bed.bounding_box().size}',
            flush=True,
        )
        layout[name] = bed
    return layout


def ring(outer: float, inner: float, low: float, high: float) -> Solid:
    return finish(cyl(outer, low, high), [], [cyl(inner, low - 1, high + 1)])


def local(item: Shape) -> Shape:
    return item.translate((-p.SPINDLE[0], -p.SPINDLE[1], -p.PAYLOAD_Z)).rotate(Axis.Z, -ANGLE)


def hardware() -> dict[str, Shape]:
    """Full external envelopes; seals, tube and vacuum path remain visible in section."""
    pieces: dict[str, Shape] = {}

    def add(label: str, part: Shape, color: str) -> None:
        part.label, part.color = label, Color(color)
        pieces[label] = part

    add('Carriage', local(import_step(p.LEGACY / 'parts' / 'X-Carriage.step')), TEAL)
    for index, top in enumerate((BEARING_TOP, BEARING_TOP - BEARING_H)):
        low = top - BEARING_H
        add(f'Inner {index}', ring(23.6, BEARING_ID, low, top), SILVER)
        add(f'Outer {index}', ring(BEARING_OD, 28.4, low, top), STEEL)
        add(f'Seals {index}', ring(28.4, 23.6, low + 0.25, top - 0.25), DARK)

    def motor(item: Shape) -> Shape:
        return item.rotate(Axis.Z, -ANGLE).translate((DISTANCE, 0, 0))

    half = MOTOR_BODY / 2
    top = DECK + MOTOR_LENGTH
    pattern = list(product((-p.NEMA11_R, p.NEMA11_R), repeat=2))
    # The pilot is inside the existing 3 mm recess. The shaft projection
    # is measured from the mounting face, not from the end of the pilot.
    for i, (z0, z1, color) in enumerate(
        ((DECK, DECK + 5, STEEL), (DECK + 5, top - 5, DARK), (top - 5, top, STEEL))
    ):
        block = box(-half, half, -half, half, z0, z1)
        (block,) = block.fillet(2.5, block.edges().filter_by(Axis.Z)).solids()
        if not i:
            # A sharp 28 mm casting would touch the diagonal rib by 0.039
            # mm in Z. Check this edge break on the actual motor before use.
            (block,) = block.chamfer(0.6, None, edges_at(block, DECK)).solids()
            block = finish(
                block,
                [cyl(22, DECK - 2, DECK)],
                [zhole(x, y, DECK - 1, DECK + 4.5, 2.5) for x, y in pattern],
            )
        add(f'Motor {i}', motor(block), color)
    add('Shaft', motor(cyl(SHAFT, DECK - SHAFT_LENGTH, DECK - 2)), SILVER)
    small = SocketHeadCapScrew('M2.5-0.45', 6).rotate(Axis.X, 180)
    for i, (x, y) in enumerate(pattern):
        add(f'Motor screw {i}', motor(small.translate((x, y, DECK - p.PAYLOAD.grip))), SILVER)

    top = SEAL + MPCF_H
    tube_end = top - 12
    ferrule = finish(
        hexagon(MPCF_AF, SEAL, SEAL + MPCF_GRIP),
        [cyl(13.6, SEAL + MPCF_GRIP, top - 3), cyl(9, top - 3, top - 1.6)],
        [cyl(9.728, SEAL - 1, SEAL + 8.5), cyl(3, SEAL, top), cyl(HOSE, tube_end, top)],
    )
    add('MPCF', ferrule, GOLD)
    add('Release', ring(RELEASE, HOSE, top - 1.6, top), BLUE)
    add('PU', ring(HOSE, 4, tube_end, DECK + 34), '#37BCCA')
    base = SEAL - 6.8
    connector = finish(
        hexagon(13, base, SEAL), [cyl(9.728, SEAL, SEAL + 4.7)], [cyl(3, base - 1, SEAL + 5)]
    )
    add('Festo', connector, GOLD)
    # VASB envelope, including the annular lip rather than a solid cone.
    lip = SEAL - LIP_DROP
    contour = [
        (1.5, base),
        (5.5, base),
        (5.5, base - 2),
        (7.5, lip + 8),
        (5.1, lip + 4),
        (7.5, lip),
        (6.7, lip),
        (4.1, lip + 4),
        (6.3, lip + 8),
        (4.5, base - 2),
        (1.5, base - 2),
    ]
    cup = Solid.revolve(Face(Wire.make_polygon([(r, 0, z) for r, z in contour])), 360, Axis.Z)
    add('Bellows', cup, BLUE)

    for group, points, length, z, insert_z in (
        ('Deck', BOLTS, CAP_SCREW, DECK + FLANGE, -INSERT_H),
        ('Case', POSTS, BARREL_SCREW, RING_END, BARREL_TOP),
    ):
        bolt = SocketHeadCapScrew('M3-0.5', length)
        if group == 'Case':
            bolt = bolt.rotate(Axis.X, 180)
        for i, (x, y) in enumerate(points):
            add(f'{group} screw {i}', bolt.translate((x, y, z)), SILVER)
            add(
                f'{group} insert {i}',
                ring(INSERT, 3, insert_z, insert_z + INSERT_H).translate((x, y, 0)),
                GOLD,
            )
    screw = SocketHeadCapScrew('M3-0.5', CLAMP_SCREW).rotate(Axis.X, 90)
    nut = HexNut('M3-0.5').rotate(Axis.Z, 90).rotate(Axis.X, -90)
    for label, x, z in (
        ('Pin', DISTANCE + PINCH_X, (HUB_TOP + GEAR_TOP) / 2),
        ('Hex', CLAMP_X, (COLLAR_TOP + COLLAR_END) / 2),
    ):
        add(label + ' screw', screw.translate((x, -GRIP, z)), SILVER)
        add(label + ' nut', nut.translate((x, GRIP, z)), STEEL)
    return pieces


def overlap(a: Shape, b: Shape) -> float:
    common = a.intersect(b)
    return sum(s.volume for s in common.solids()) if common else 0.0


def clearance(parts: dict[str, Solid], stock: dict[str, Shape]) -> None:
    # Keep the pilot as printed in the manufacturing STEP. In service the
    # knurl has displaced that annulus, but nothing else may overlap it.
    items: dict[str, Shape] = {k: v for k, v in parts.items() if k != 'FitCoupon'}
    items.update(stock)
    context = {other.label: local(other) for other in _mates()}
    items.update(context)
    boxes = {key: obj.bounding_box() for key, obj in items.items()}
    peak, tested, seats = 0.0, 0, 0
    for a, b in combinations(items, 2):
        box_a, box_b = boxes[a], boxes[b]
        if any(u <= v + 1e-6 for u, v in zip(box_a.max, box_b.min)) or any(
            u <= v + 1e-6 for u, v in zip(box_b.max, box_a.min)
        ):
            continue
        tested += 1
        volume = overlap(items[a], items[b])
        if a in context and b in context:
            print(f'Locked baseline only: {a} / {b}: {volume:.6f} mm³')
        elif a == 'Cartridge' and 'insert' in b:
            assert isclose(volume, pi * (INSERT**2 - PILOT**2) * INSERT_H / 4, abs_tol=1e-4)
            seats += 1
        else:
            if volume > 1e-7:
                print('Residual overlap', a, b, volume, flush=True)
            peak = max(peak, volume)
    print(f'{len(items)} occurrences, {tested} candidate pairs, {seats} heat sets, max {peak:.6f} mm³')
    assert peak <= p.INTERFERENCE_MM3 and seats == 6


def gauges(parts: dict[str, Solid]) -> None:
    wall = JOURNAL / 2 - SOCKET / sqrt(3)
    assert wall >= 1.8 and (SEAT - BEARING_OD) > 0 and SHAFT_BORE > SHAFT
    assert min(dist(c, (0, 0)) for c in BOLTS) - INSERT / 2 - 3.6 >= 1.8
    assert POST_R - INSERT / 2 >= 1.8 and POST_PCD / 2 - POST_R > (TEETH + 2) * MODULE / 2
    assert INSERT_H <= CAP_SCREW - DECK - FLANGE <= PILOT_DEPTH - 0.5
    assert INSERT_H <= BARREL_SCREW - (BARREL_TOP - RING_END) <= POST_DEPTH - 0.5
    assert COLLAR_TOP < RING_END - 3 and COLLAR_TOP <= SEAL + MPCF_GRIP
    assert SOCKET_END > SEAL and SEAL + MPCF_H < BEARING_TOP
    engagement = HUB_TOP - (DECK - SHAFT_LENGTH)
    assert engagement >= 9 and GEAR_END < DECK - SHAFT_LENGTH
    # Conservative circles for the full-turn hub + nut fence, and fixed
    # case: along the split the tooth roots stay outside the hub envelope.
    hub_r = dist((0, 0), (PINCH_X + 4.6, GRIP + 2.6))
    assert hub_r + CAP_R < DISTANCE and min(dist(c, (DISTANCE, 0)) for c in POSTS) > POST_R + 16
    # The true working-pitch flank is measured on the solid, not inferred
    # from a library-specific definition of the backlash parameter.
    gear = parts['SpindleGear']
    radius, half_step = DISTANCE / 2, 180 / TEETH
    inside, outside = 0.0, half_step
    for _ in range(20):
        test = (inside + outside) / 2
        if gear.is_inside((*polar(radius, test), GEAR_TOP - FACE / 2)):
            inside = test
        else:
            outside = test
    play = 2 * half_step - 4 * outside
    assert play > 0
    print(
        f'pitch={DISTANCE:.6f} backlash={play:.4f}° ({radians(play) * radius:.4f} mm) '
        f'journal wall={wall:.4f} engagement={engagement:.2f} seal={-SEAL:.2f} lip={LIP_DROP - SEAL:.2f}'
    )


def render(
    name: str,
    shapes: list[Shape],
    target: tuple[float, float, float],
    sight: tuple[float, float, float],
    height: float,
) -> None:
    # An explicit focal point keeps the head framed rather than centring
    # the camera on the large cantilever behind it.
    scale = 5
    distance = height * scale / sqrt(sum(x * x for x in sight))
    eye = tuple(t - distance * x for t, x in zip(target, sight))
    with TemporaryDirectory() as folder:
        # XCAF's GLB carries individual materials through F3D; STEP in
        # the OSMesa reader is monochrome. GLB coordinates are +Y-up metres.
        source = Path(folder) / 'preview.glb'
        if not export_gltf(Compound(children=shapes), source, binary=True, linear_deflection=0.03):
            raise OSError(source)
        destination = p.LEGACY / f'theta_v2_{name}.png'
        executable = which('f3d')
        if not executable:
            raise FileNotFoundError('F3D must be on PATH')

        def view(x: float, y: float, z: float) -> str:
            return f'{x / 1000},{z / 1000},{-y / 1000}'

        _ = run(
            [
                executable,
                '--no-config',
                '--rendering-backend=osmesa',
                '--resolution=1280,960',
                '--up=+Y',
                '--grid=false',
                '--axis=false',
                '--filename=false',
                '--anti-aliasing=ssaa',
                '--verbose=warning',
                '--ambient-occlusion',
                '--background-color=#F0F4F6',
                '--light-intensity=8',
                '--camera-position=' + view(*eye),
                '--camera-focal-point=' + view(*target),
                f'--camera-view-angle={2 * degrees(atan2(0.5, scale))}',
                '--output=' + destination.as_posix(),
                source.as_posix(),
            ],
            check=True,
        )


def explode(label: str) -> tuple[float, float, float]:
    """Four parallel columns: spindle, housing, drive and machine."""
    if label.startswith('Motor') or label == 'Shaft':
        return (57, 0, -17 if 'screw' in label else 5)
    if label.startswith('Deck'):
        return (0, 0, 66 if 'screw' in label else 39)
    if label.startswith('Case'):
        return (0, 0, -35 if 'screw' in label else 16)
    if label.startswith(('Inner', 'Outer', 'Seals')):
        return (-62, 0, 10 if label.endswith('0') else 5)
    if label.startswith('Pin'):
        return (57, -12 if 'screw' in label else 9 if 'nut' in label else 0, -38)
    if label.startswith('Hex'):
        return (-62, -20 if 'screw' in label else 16 if 'nut' in label else 0, -9)
    return {
        'Carriage': (30, 0, 7),
        'PU': (-62, 0, 42),
        'FillerPlate': (0, 0, 48),
        'Cartridge': (0, 0, 25),
        'Barrel': (0, 0, 1),
        'Retainer': (0, 0, -6),
        'SpindleGear': (-62, 0, 51),
        'MPCF': (44, 0, -13),
        'Release': (44, 0, -9),
        'Festo': (44, 0, -22),
        'Bellows': (44, 0, -22),
    }[label]


def previews(parts: dict[str, Solid], stock: dict[str, Shape], layout: dict[str, Solid]) -> None:
    colors = {
        'Cartridge': TEAL,
        'Barrel': AQUA,
        'Retainer': DARK,
        'HexClamp': ORANGE,
        'FillerPlate': SILVER,
        'SpindleGear': '#F3AB43',
        'Pinion': '#E66638',
        'FitCoupon': AQUA,
    }
    scene = stock.copy()
    for name, part in parts.items():
        part.color, part.label = Color(colors[name]), name
        if name != 'FitCoupon':
            scene[name] = part
    render('mated', list(scene.values()), (19, 12, -10), (-0.55, 1, 0.28), 125)
    section: list[Shape] = []
    mask = box(-40, 65, 0, 75, -80, 60)
    for item in scene.values():
        cut = item.intersect(mask)
        if cut:
            for body in cut.solids():
                body.color = item.color
                section.append(body)
    render('section', section, (14, 0, -13), (-0.04, 1, -0.03), 117)
    exploded: list[Shape] = []
    for name, part in scene.items():
        shifted = part.translate(explode(name))
        shifted.color = part.color
        exploded.append(shifted)
    render('exploded', exploded, (14, 0, -4), (0.13, 1, -0.32), 198)
    positions = {
        'Cartridge': (0, 51),
        'Barrel': (48, 51),
        'Retainer': (100, 51),
        'HexClamp': (70, 10),
        'SpindleGear': (107, -2),
        'Pinion': (146, 3),
        'FitCoupon': (0, -5),
        'FillerPlate': (153, 59),
    }
    bed: list[Shape] = []
    for name, piece in layout.items():
        part = piece.translate((*positions[name], 0))
        part.color = Color(colors[name])
        bed.append(part)
    render('parts', bed, (89, 44, 7), (-0.17, 0.65, -1), 156)


def main() -> None:
    parts = designs()
    gauges(parts)
    stock = hardware()
    clearance(parts, stock)
    layout = export_parts(parts)
    previews(parts, stock, layout)


if __name__ == '__main__':
    main()
