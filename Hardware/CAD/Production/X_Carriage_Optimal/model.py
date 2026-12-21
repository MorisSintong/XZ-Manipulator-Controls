"""Millimetres. X travel, Y forward from MGN face, Z up from wheel underside."""

from __future__ import annotations

from collections.abc import Iterable
from itertools import product
from math import atan2, cos, degrees, radians, sin, sqrt
from pathlib import Path

from bd_warehouse.fastener import (
    ButtonHeadScrew,
    HexNut,
    SocketHeadCapScrew,
)
from build123d import Axis, Color, Face, Plane, Solid, Wire
from build123d.topology.shape_core import Shape
from py_gearworks import SpurGear

ROOT = Path(__file__).resolve().parent
PARTS = ROOT / "parts"
ARCHIVE = ROOT.parents[1] / "Archive/X_Carriage_Optimal_Unused"
ASM = ROOT / "variants/ratio_1_to_1/optimal_xcarriage_asm.step"
PRINT = ("Bridge", "Keeper", "Wheel", "Pinion", "Collet", "Rack", "Yoke")


def part_stem(name: str) -> Path:
    """The parent reduction shares five masters but keeps its gears in Archive."""
    if PARTS == ROOT / "parts" and name in ("Wheel", "Pinion"):
        return ARCHIVE / "parts" / name
    return PARTS / name


INVERT = {"Pinion", "Collet", "Yoke"}
SEA, LIGHT, AMBER, COPPER = "#106679", "#2199A1", "#FFAC41", "#D96635"
DARK, STEEL, SILVER, GOLD, BLUE = "#293B50", "#708297", "#C7D2DB", "#DEA649", "#258AE5"

# Rotating stack. The gear web itself captures the fitting, not the hose.
MOD, WHEEL, PINION, THIN = 1.0, 46, 26, 0.09
PIN_ADD = 0.7  # clears all four M2.5 heads throughout a full rotation
CD = MOD * (WHEEL + PINION) / 2
Y, MOTOR_Y = 29.0, 22.8
MX = sqrt(CD**2 - (Y - MOTOR_Y) ** 2)
MESH_ANGLE = degrees(atan2(MOTOR_Y - Y, MX))
FACE, WEB, AF, SOCKET = 4.4, 1.6, 14.0, 14.18
ID, OD, WIDTH = 20.0, 32.0, 7.0
JOURNAL, SEAT, LAND, WINDOW = 19.98, 32.16, 23.4, 28.6
FLOOR, DECK, SHOULDER = FACE + 0.6, 4.0, 2.0
MOUNT, RACE = FLOOR + DECK, FLOOR + SHOULDER
TOP = RACE + 2 * WIDTH
CAP = TOP + 2.4
CLAMP_LOW, CLAMP_H = CAP + 4.2, 8.0
END = CLAMP_LOW + CLAMP_H
BODY_R, PAD_R, PCD = 18.6, 4.2, 43.0
HALF_GAP, EAR, PIN_EAR, GRIP = 0.6, 15.0, 6.25, 4.5
TUNNEL_R, NUT_FLAT, FENCE_DEPTH, FENCE_W = 1.65, 2.95, 2.6, 1.65
LUG_R = 1.5
SWING = (
    sqrt((EAR + NUT_FLAT + FENCE_W - LUG_R) ** 2 + (GRIP + FENCE_DEPTH - LUG_R) ** 2)
    + LUG_R
)
PIN_BASE, PIN_BORE = -7.6, 5.16
PIN_ROOT_R, PIN_SLOPE = 10.9, 0.9
# COTS and mounting interfaces
MOTOR_H, HALF_PITCH, RANGE = 34.0, 11.5, 0.5
MGN_Z, WEB_T = 21.46, 3.6
WORLD = (108.0, 96.73, 26.46 - MGN_Z)
MGN_HOLES = tuple(product((-10.0, 10.0), (MGN_Z - 10, MGN_Z + 10.01)))
UPPER_GRIP, YOKE_T, YOKE_DECK = 6.4, 8.2, 7.6
BLOCK_HALF_H = 13.5
MAST_TOP = MGN_Z + 13.9
PAD_HALF, PAD_CORNER, ROOT_R = 19.5, 4.0, 3.4
RAIL_T, RAIL_TOP = 2.0, MOUNT + 5.5


def world(part: Shape) -> Shape:
    return part.rotate(Axis.Z, -90).translate(WORLD)


# Align one edge with the pitch tangent to keep both near-side screw heads
# outside the wheel's full addendum circle, including the slot allowance.
DRIVE_AXIS = Axis((MX, MOTOR_Y, 0), (0, 0, 1))
C, S = cos(radians(MESH_ANGLE)), sin(radians(MESH_ANGLE))
MOTOR_HOLES = tuple(
    (MX + C * x - S * y, MOTOR_Y + S * x + C * y)
    for x, y in product((-HALF_PITCH, HALF_PITCH), repeat=2)
)
BELT_Y, PITCH, BACK, TOOTH = 85 - WORLD[0], 2.0, 0.63, 0.75
# Lift the complete clamp stack at the Yoke, preserving the existing Rack print.
RACK_LOW = 38.50 - WORLD[2]
BELT_HALF, CHANNEL, SQUEEZE = 3.0, 3.2, 0.05
ROOT_CLEAR, BACKING = 0.07, 2.6
BACK_Z = RACK_LOW + BACKING + ROOT_CLEAR + TOOTH + BACK - SQUEEZE
RACK_TOP = BACK_Z + 0.8
YOKE_TOP = RACK_TOP + YOKE_DECK
POST, SPAN, LOCK_HALF, EAR_R = 9.0, 7.5, 16, 4.0
RACK_HOLES = tuple(product((-POST, POST), (BELT_Y - SPAN, BELT_Y + SPAN)))
INSERT, INSERT_OD, PILOT, CLEAR = 3.0, 4.5, 3.80, 3.4
INSERT_LEAD, KEEPER_DEPTH = 0.15, 6.4
MPCF_H, HEX_H, HOSE, LIP = 28.0, 10.0, 6.0, 20.8
RELEASE = WEB + MPCF_H
M3 = "M3-0.5"


def polar(r: float, a: float) -> tuple[float, float]:
    return r * cos(radians(a)), r * sin(radians(a))


TABS = tuple((x, Y + y) for x, y in (polar(PCD / 2, a) for a in (90, 224, 311)))


def one(s: Shape) -> Solid:
    (result,) = s.solids()
    return result


def box(x0: float, x1: float, y0: float, y1: float, z0: float, z1: float) -> Solid:
    return Solid.make_box(x1 - x0, y1 - y0, z1 - z0, Plane(origin=(x0, y0, z0)))


def tube(d: float, lo: float, hi: float, x: float = 0.0, y: float = Y) -> Solid:
    return Solid.make_cylinder(d / 2, hi - lo, Plane(origin=(x, y, lo)))


def lead(
    d: float, z: float, x: float = 0.0, y: float = Y, h: float = 0.35, up: bool = True
) -> Solid:
    s = 1 if up else -1
    return Solid.make_cone(
        d / 2, d / 2 + 0.9 * h, h, Plane(origin=(x, y, z - s * h), z_dir=(0, 0, s))
    )


def ring(d: float, b: float, lo: float, hi: float) -> Solid:
    return one(tube(d, lo, hi).cut(tube(b, lo - 1, hi + 1)))


def prism(
    points: Iterable[tuple[float, float, float]], vec: tuple[float, float, float]
) -> Solid:
    return Solid.extrude(Face(Wire.make_polygon(points)), vec)


def xy(points: Iterable[tuple[float, float]], lo: float, hi: float) -> Solid:
    return prism([(x, y, lo) for x, y in points], (0, 0, hi - lo))


def hexagon(af: float, lo: float, hi: float) -> Solid:
    return xy(
        [(x, Y + y) for x, y in (polar(af / sqrt(3), a) for a in range(0, 360, 60))],
        lo,
        hi,
    )


def drop(x: float, y: float, z: float, r: float, length: float, up: int = 1) -> Solid:
    """Tangent roof: leave a degree for faceting of the sloped surface."""
    angle = radians(44)
    a, b = r * cos(angle), r * sin(angle)
    bore = Solid.make_cylinder(r, length, Plane(origin=(x, y, z), z_dir=(0, 1, 0)))
    crown = prism(
        [(x + u, y, z + up * v) for u, v in ((-a, b), (a, b), (0, r / sin(angle)))],
        (0, length, 0),
    )
    return one(bore.fuse(crown).clean())


def port(x: float, y: float, z: float, r: float, length: float, up: int = 1) -> Solid:
    """Circumscribed flats where transverse ports meet a curved wall.

    The two roof planes rise at 46°; the lower facets clear the full head.
    Plane/cylinder intersections retain analytic edges after STEP transfer.
    """
    h = r * (sqrt(2) - 1)
    peak = r / sin(radians(44))
    spring = peak - r * cos(radians(44)) / sin(radians(44))
    section = [
        (-r, spring),
        (0, peak),
        (r, spring),
        (r, -h),
        (h, -r),
        (-h, -r),
        (-r, -h),
    ]
    return prism([(x + u, y, z + up * v) for u, v in section], (0, length, 0))


def stadium(x: float, y: float, d: float) -> Solid:
    a, b = x - RANGE, x + RANGE
    return one(
        tube(d, FLOOR - 1, MOUNT + 1, a, y)
        .fuse(
            tube(d, FLOOR - 1, MOUNT + 1, b, y),
            box(a, b, y - d / 2, y + d / 2, FLOOR - 1, MOUNT + 1),
        )
        .clean()
    )


def rounded(s: Solid, r: float) -> Solid:
    return one(s.fillet(r, s.edges().filter_by(Axis.Z)))


def housing(keeper: bool = False) -> Solid:
    lo, hi = (TOP, CAP) if keeper else (FLOOR, TOP)
    body = tube(2 * BODY_R, lo, hi)
    pads = [tube(2 * PAD_R, lo, hi, x, y) for x, y in TABS]
    blank = one(body.fuse(*pads).clean())
    if keeper:
        return one(
            blank.cut(
                tube(WINDOW, lo - 1, hi + 1),
                *[tube(CLEAR, lo - 1, hi + 1, x, y) for x, y in TABS],
                *[lead(CLEAR, lo, x, y, up=False) for x, y in TABS],
            ).clean()
        )
    return blank


def bridge() -> Solid:
    # The block and race overlap in height. Three short struts, two tangent
    # to the barrel and one radial, leave the clamp and the two driver lanes free.
    land = box(-PAD_HALF, PAD_HALF, 0, WEB_T, FLOOR, MAST_TOP)
    ends = [e for e in land.edges().filter_by(Axis.Y) if e.center().Z > TOP]
    land = one(land.fillet(PAD_CORNER, ends))
    webs = [box(-2, 2, WEB_T, Y - 12, FLOOR, TOP)]
    for s in (-1, 1):
        webs.append(
            xy(
                [
                    (s * x, y)
                    for x, y in (
                        (12.8, WEB_T),
                        (PAD_HALF, WEB_T),
                        (17.5, Y - 6),
                        (13, Y - 6),
                    )
                ],
                FLOOR,
                TOP,
            )
        )

    # The two longitudinal chords turn continuously round the far pair of
    # motor screws. The rear chord rises diagonally into the MGN contact pad.
    side = 14.95
    outer = side + RAIL_T
    tray = rounded(
        box(MX - 16, MX + outer, MOTOR_Y - outer, MOTOR_Y + outer, FLOOR, RAIL_TOP), 4.5
    )
    pocket = rounded(
        box(MX - 18, MX + side, MOTOR_Y - side, MOTOR_Y + side, MOUNT, RAIL_TOP + 1),
        2.5,
    )
    tray = one(tray.cut(pocket)).rotate(DRIVE_AXIS, MESH_ANGLE)

    # At the rear, taper in both plan and elevation into the chord, not
    # into a parallel cantilever. The diagonal terminates inside the rail.
    def back(x: float, depth: float) -> float:
        return MOTOR_Y + ((x - MX) * S - depth) / C

    toe, heel = MX + 6, PAD_HALF - 0.7
    knee = xy(
        [
            (heel, 0),
            (PAD_HALF, 0),
            (toe, back(toe, outer)),
            (toe, back(toe, side)),
            (heel, back(heel, side)),
        ],
        FLOOR,
        MGN_Z + 4,
    )
    slope = prism(
        [
            (PAD_HALF, -1, MGN_Z + 4),
            (toe, -1, RAIL_TOP),
            (toe, -1, MAST_TOP),
            (PAD_HALF, -1, MAST_TOP),
        ],
        (0, 15, 0),
    )
    knee = one(knee.cut(slope))
    tie = box(MX - 25, MX - 10, MOTOR_Y - side, MOTOR_Y + side, FLOOR, MOUNT).rotate(
        DRIVE_AXIS, MESH_ANGLE
    )
    fore = box(
        MX - 28, MX - 10, MOTOR_Y + side, MOTOR_Y + outer, FLOOR, RAIL_TOP
    ).rotate(DRIVE_AXIS, MESH_ANGLE)
    core = one(land.fuse(*webs).clean())
    roots = [
        e
        for e in core.edges().filter_by(Axis.Z)
        if abs(e.center().Y - WEB_T) < 1e-5 and abs(e.center().X) < 14
    ]
    core = one(core.fillet(2.5, roots))
    blank = one(housing().fuse(core, tray, knee, tie, fore).clean())
    cuts = [
        tube(WINDOW, FLOOR - 1, TOP + 1),
        tube(SEAT, RACE, TOP + 1),
        lead(SEAT, TOP),
        stadium(MX, MOTOR_Y, 22.4),
        *[stadium(x, y, 2.9) for x, y in MOTOR_HOLES],
    ]
    for x, y in TABS:
        cuts.extend(
            [
                tube(PILOT, TOP - KEEPER_DEPTH, TOP + 1, x, y),
                lead(PILOT, TOP, x, y, h=INSERT_LEAD),
            ]
        )
    for x, z in MGN_HOLES:
        cuts.append(drop(x, -1, z, CLEAR / 2, WEB_T + 2))
        if z < MGN_Z:
            # Feed screws from inside the empty seat; drive from the front.
            cuts.extend(
                [port(x, WEB_T, z, 3.15, Y - WEB_T), port(x, Y, z, 1.8, BODY_R + 1)]
            )
    return one(blank.cut(*cuts).clean())


def gear(teeth: int) -> Solid:
    profile = SpurGear(
        teeth,
        module=MOD,
        backlash=THIN,
        dedendum_coefficient=1.25,
        addendum_coefficient=PIN_ADD if teeth == PINION else 1.0,
    )
    g = Solid.extrude(Face(profile.build_boundary_wire()), (0, 0, FACE))
    if teeth == PINION:
        g = g.rotate(Axis.Z, 180 / teeth)
    return g.rotate(Axis.Z, MESH_ANGLE).translate((0, Y, 0))


def wheel() -> Solid:
    g = gear(WHEEL)
    barrel = tube(JOURNAL, RACE, END)
    rim = [e for e in barrel.edges() if abs(e.center().Z - END) < 1e-5]
    barrel = one(barrel.chamfer(0.16, None, rim))
    body = one(g.fuse(tube(LAND, FACE, RACE), barrel).clean())
    ports = [
        tube(5.6, -1, FACE + 1, x, Y + y)
        for x, y in (polar(16.2, a) for a in range(0, 360, 30))
    ]
    return one(
        body.cut(
            *ports,
            hexagon(SOCKET, WEB, END + 1),
            tube(10.2, -1, WEB + 1),
            lead(10.2, 0, up=False),
        ).clean()
    )


def pin_envelope() -> Solid:
    # Keep the nut fence inside the 26T tooth roots at the web. Flare it
    # towards the free end with a printable slope on the inverted part.
    return Solid.make_cone(
        PIN_ROOT_R,
        PIN_ROOT_R - PIN_BASE * PIN_SLOPE,
        -PIN_BASE,
        Plane(origin=(0, Y, 0), z_dir=(0, 0, -1)),
    )


def clamp(pin: bool = False) -> Solid:
    """Both clamps print inverted. The pinion slit stops at the gear web."""
    lo, hi, x, d, bore = (
        (PIN_BASE, 0, PIN_EAR, 11.0, PIN_BORE)
        if pin
        else (CLAMP_LOW, END, EAR, 25.6, 20.16)
    )
    outer = x + NUT_FLAT + FENCE_W
    lug = box(x - 5.4, outer, Y - GRIP, Y + GRIP, lo, hi)
    fence = box(x + NUT_FLAT, outer, Y + GRIP, Y + GRIP + FENCE_DEPTH, lo, hi)
    hub = one(tube(d, lo, hi).fuse(lug, fence).clean())
    edges = [e for e in hub.edges().filter_by(Axis.Z) if e.center().X > x + 4]
    hub = one(hub.fillet(LUG_R, edges))
    if pin:
        (hub,) = hub.intersect(pin_envelope()).solids()
    blank = one(hub.fuse(gear(PINION) if pin else tube(LAND, TOP, lo)).clean())
    low, high = (lo, FACE) if pin else (TOP, hi)
    slit = box(0, x + 5, Y - HALF_GAP, Y + HALF_GAP, low - 1, hi if pin else high + 1)
    tunnel = drop(x, Y - 10, (lo + hi) / 2, TUNNEL_R, 20, -1)
    return one(
        blank.cut(
            tube(bore, low - 1, high + 1), lead(bore, high, h=0.25), slit, tunnel
        ).clean()
    )


def profile(first: int, last: int, half: float, cap: bool) -> Solid:
    """GT2 nominal backing and trapezoid fit envelope, not a pulley profile."""
    # Installed, compressed backing between the flat tongue and tooth lands.
    root = BACK_Z - BACK + SQUEEZE
    roof = root - TOOTH - (ROOT_CLEAR if cap else 0)
    base, tip = (0.7, 0.45) if cap else (0.6, 0.35)
    pts: list[tuple[float, float]] = [(first, root)]
    for i in range(first + 1, last, int(PITCH)):
        pts.extend(
            [(i - base, root), (i - tip, roof), (i + tip, roof), (i + base, root)]
        )
    pts.extend(
        [
            (last, root),
            (last, RACK_TOP + 1 if cap else BACK_Z),
            (first, RACK_TOP + 1 if cap else BACK_Z),
        ]
    )
    return prism([(x, BELT_Y - half, z) for x, z in pts], (0, 2 * half, 0))


def rack() -> Solid:
    # Continuous seven-pitch seats with full-depth transverse ribs at each
    # end's load centroid. The four flush lands set the backing compression.
    seat = box(-LOCK_HALF, LOCK_HALF, BELT_Y - 5, BELT_Y + 5, RACK_LOW, RACK_TOP)
    ribs = [
        rounded(
            box(
                x - EAR_R,
                x + EAR_R,
                BELT_Y - SPAN - EAR_R,
                BELT_Y + SPAN + EAR_R,
                RACK_LOW,
                RACK_TOP,
            ),
            EAR_R - 0.1,
        )
        for x in (-POST, POST)
    ]
    base = one(seat.fuse(*ribs).clean())
    holes = [tube(PILOT, RACK_LOW - 1, RACK_TOP + 1, x, y) for x, y in RACK_HOLES]
    return one(
        base.cut(
            profile(-18, 18, CHANNEL, True),
            *holes,
            *[lead(PILOT, RACK_TOP, x, y, h=INSERT_LEAD) for x, y in RACK_HOLES],
        ).clean()
    )


def yoke() -> Solid:
    # Inverted on the bed. A tangent arch rises clear of the block and
    # blends into the inclined soffit; a circular scallop clears the collet.
    nose = WEB_T + YOKE_T
    # The inclined soffit pushes the fillet's vertical tangent below the
    # theoretical square corner. Keep its spring above the Bridge pad.
    crown = MAST_TOP + ROOT_R + 1.45
    edge = BELT_Y - SPAN - EAR_R
    outline = [
        (edge, RACK_TOP),
        (BELT_Y + SPAN + EAR_R, RACK_TOP),
        (WEB_T, crown),
        (WEB_T, MGN_Z + 5),
        (nose, MGN_Z + 5),
        (nose, YOKE_TOP),
        (edge, YOKE_TOP),
    ]
    saddle = prism([(-PAD_HALF, y, z) for y, z in outline], (2 * PAD_HALF, 0, 0))
    corner = [
        e for e in saddle.edges().filter_by(Axis.X) if abs(e.center().Z - crown) < 1e-5
    ]
    saddle = one(saddle.fillet(ROOT_R, corner))
    plan = rounded(
        xy(
            [
                (-13.0, edge),
                (13.0, edge),
                (16.0, -27.5),
                (16.0, -17.5),
                (PAD_HALF, -5.5),
                (PAD_HALF, nose),
                (-PAD_HALF, nose),
                (-PAD_HALF, -5.5),
                (-16.0, -17.5),
                (-16.0, -27.5),
            ],
            MGN_Z,
            YOKE_TOP + 1,
        ),
        3,
    )
    (saddle,) = saddle.intersect(plan).solids()
    tongue = box(
        -LOCK_HALF, LOCK_HALF, BELT_Y - BELT_HALF, BELT_Y + BELT_HALF, BACK_Z, RACK_TOP
    )
    holes = [tube(CLEAR, RACK_TOP - 1, YOKE_TOP + 1, x, y) for x, y in RACK_HOLES]
    for x, z in MGN_HOLES:
        if z > MGN_Z:
            holes.extend(
                [
                    drop(x, WEB_T - 1, z, CLEAR / 2, YOKE_T + 2, -1),
                    port(x, UPPER_GRIP, z, 3.1, YOKE_T, -1),
                ]
            )
    # Relieve the middle of the leg, retaining continuous screw lands and
    # the full arch spring. With the crown on the bed this notch opens up.
    notch = box(-5, 5, 0, nose + 1, MGN_Z, MAST_TOP + 0.65)
    lips = [e for e in notch.edges().filter_by(Axis.Y) if e.center().Z > MGN_Z + 1]
    holes.append(one(notch.fillet(2.5, lips)))
    # Window between the two diagonal load paths doubles as a loop tie slot.
    holes.extend(
        [
            rounded(box(-5.2, 5.2, edge - 3, BELT_Y - 5, MGN_Z, YOKE_TOP + 1), 2.2),
            rounded(
                xy(
                    [
                        (-5.5, -18),
                        (5.5, -18),
                        (7.2, -11),
                        (6.0, -1.5),
                        (-6.0, -1.5),
                        (-7.2, -11),
                    ],
                    MGN_Z,
                    YOKE_TOP + 1,
                ),
                2.8,
            ),
            *[tube(3.4, MGN_Z, YOKE_TOP + 1, x, -6) for x in (-10, 10)],
        ]
    )
    holes.append(tube(2 * (SWING + 1.35), MGN_Z, YOKE_TOP + 1))
    # Clearance for the straight Ø3 Keeper driver along the thickened heel.
    holes.extend(tube(4, MGN_Z, YOKE_TOP + 1, x, y) for x, y in TABS if y < nose + 2)
    return one(saddle.fuse(tongue).cut(*holes).clean())


def printed() -> dict[str, Shape]:
    items = (
        bridge(),
        housing(True),
        wheel(),
        clamp(True).translate((MX, MOTOR_Y - Y, 0)),
        clamp(),
        rack(),
        yoke(),
    )
    return dict(zip(PRINT, items, strict=True))


def bed(name: str, part: Shape) -> Shape:
    p = part.rotate(Axis.X, 180) if name in INVERT else part
    return p.translate(-p.bounding_box().min)


def hardware() -> dict[str, Shape]:
    parts: dict[str, Shape] = {}

    def add(name: str, item: Shape, color: str) -> None:
        item.label, item.color = name, Color(color)
        parts[name] = item

    # 13 mm installed stack: the 10 mm carriage wraps the rail by 5 mm.
    rail = box(-62, 75, -13, -5, MGN_Z - 6, MGN_Z + 6)
    boom = box(-62, 75, -33, -13, MGN_Z - 10, MGN_Z + 10)
    add("2020", one(boom.cut(box(-63, 76, -30, -16, MGN_Z - 7, MGN_Z + 7))), STEEL)
    add("MGN12", rail, SILVER)
    block = box(-22.7, 22.7, -10, 0, MGN_Z - BLOCK_HALF_H, MGN_Z + BLOCK_HALF_H)
    block = one(block.cut(box(-23, 23, -11, -5, MGN_Z - 6.1, MGN_Z + 6.1)))
    mount_screws = [
        SocketHeadCapScrew(M3, 8).rotate(Axis.X, -90),
        ButtonHeadScrew(M3, 10).rotate(Axis.X, -90),
    ]
    for i, (x, z) in enumerate(MGN_HOLES):
        block = one(
            block.cut(
                Solid.make_cylinder(1.5, 5, Plane(origin=(x, 0, z), z_dir=(0, -1, 0)))
            )
        )
        upper = z > MGN_Z
        add(
            f"MGN screw {i}",
            mount_screws[int(upper)].translate((x, UPPER_GRIP if upper else WEB_T, z)),
            SILVER,
        )
    add("MGN12H", block, DARK)
    add("GT2 left", profile(-62, -2, BELT_HALF, False), DARK)
    add("GT2 right", profile(2, 76, BELT_HALF, False), DARK)

    for i, z in enumerate((RACE, RACE + WIDTH)):
        add(f"Inner {i}", ring(23.6, ID, z, z + WIDTH), SILVER)
        add(f"Outer {i}", ring(OD, 28.4, z, z + WIDTH), STEEL)
        add(f"Seal {i}", ring(28.4, 23.6, z + 0.25, z + WIDTH - 0.25), DARK)

    for i, (low, high) in enumerate(
        (
            (MOUNT, MOUNT + 5),
            (MOUNT + 5, MOUNT + MOTOR_H - 5),
            (MOUNT + MOTOR_H - 5, MOUNT + MOTOR_H),
        )
    ):
        block = rounded(
            box(MX - 14, MX + 14, MOTOR_Y - 14, MOTOR_Y + 14, low, high), 2.5
        ).rotate(DRIVE_AXIS, MESH_ANGLE)
        if i == 0:
            block = one(
                block.fuse(tube(22, MOUNT - 2, MOUNT, MX, MOTOR_Y)).cut(
                    *[tube(2.5, MOUNT - 1, MOUNT + 4.5, x, y) for x, y in MOTOR_HOLES]
                )
            )
        add(f"NEMA {i}", block, DARK if i == 1 else STEEL)
    add("Shaft", tube(5, MOUNT - 15, MOUNT - 2, MX, MOTOR_Y), SILVER)
    small = SocketHeadCapScrew("M2.5-0.45", 8).rotate(Axis.X, 180)
    for i, (x, y) in enumerate(MOTOR_HOLES):
        add(f"Drive screw {i}", small.translate((x, y, FLOOR)), SILVER)

    inlet = RELEASE - 12
    fitting = hexagon(AF, WEB, WEB + HEX_H).fuse(
        tube(13.6, WEB + HEX_H, RELEASE - 3), tube(9, RELEASE - 3, RELEASE - 1.6)
    )
    add(
        "MPCF",
        one(
            fitting.cut(
                tube(9.728, 0, WEB + 8.5),
                tube(3, 0, RELEASE),
                tube(HOSE, inlet, RELEASE),
            )
        ),
        GOLD,
    )
    add("Release", ring(12, HOSE, RELEASE - 1.6, RELEASE), BLUE)
    add("PU", ring(HOSE, 4, inlet, MGN_Z + 24), "#24C0C7")
    # Bare G1/8 major-diameter envelopes; no helical thread solids.
    add(
        "Festo",
        one(hexagon(13, -6.8, 0).fuse(tube(9.728, 0, 4.7)).cut(tube(3, -7, 5))),
        GOLD,
    )
    contour = [
        (1.5, -6.8),
        (5.5, -6.8),
        (5.5, -8.8),
        (7.5, 8 - LIP),
        (5.1, 4 - LIP),
        (7.5, -LIP),
        (6.7, -LIP),
        (4.1, 4 - LIP),
        (6.3, 8 - LIP),
        (4.5, -8.8),
        (1.5, -8.8),
    ]
    cup = Solid.revolve(
        Face(Wire.make_polygon([(r, 0, z) for r, z in contour])), 360, Axis.Z
    )
    add("Bellows", cup.translate((0, Y, 0)), BLUE)

    # Maximum knurl envelope with an M3 major-diameter bore, flush with each seat.
    insert = ring(INSERT_OD, 3.0, 0, INSERT)
    for label, holes, length, head, seat in (
        ("Keeper", TABS, 8, CAP, TOP),
        ("Rack", RACK_HOLES, 12, YOKE_TOP, RACK_TOP),
    ):
        bolt = SocketHeadCapScrew(M3, length)
        for i, (x, y) in enumerate(holes):
            add(f"{label} screw {i}", bolt.translate((x, y, head)), SILVER)
            add(
                f"{label} insert {i}",
                insert.translate((x, y - Y, seat - INSERT)),
                GOLD,
            )
    bolt = SocketHeadCapScrew(M3, 12).rotate(Axis.X, 90)
    nut = HexNut(M3).rotate(Axis.Z, 90).rotate(Axis.X, -90)
    for label, x, y, z in (
        ("Pin", MX + PIN_EAR, MOTOR_Y, PIN_BASE / 2),
        ("Clamp", EAR, Y, (CLAMP_LOW + END) / 2),
    ):
        add(label + " bolt", bolt.translate((x, y - GRIP, z)), SILVER)
        add(label + " nut", nut.translate((x, y + GRIP, z)), STEEL)
    return parts


def assembly() -> dict[str, Shape]:
    parts = printed()
    for (name, part), color in zip(
        parts.items(), (SEA, LIGHT, AMBER, COPPER, LIGHT, AMBER, LIGHT), strict=True
    ):
        part.label, part.color = name, Color(color)
    parts.update(hardware())
    spindle = Axis((0, Y, 0), (0, 0, 1))
    for key in ("Collet", "Clamp bolt", "Clamp nut"):
        parts[key] = parts[key].rotate(spindle, 180)
    return parts
