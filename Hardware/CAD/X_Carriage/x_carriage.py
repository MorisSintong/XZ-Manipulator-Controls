"""Support-free PLA+ X saddle and continuous vacuum rotary stage. Run with freecadcmd.

Dimensions in mm. X is NX X; Y and Z are offsets from occurrence id7.
The STEP set uses the standalone part datum. STL files use individual bed frames.
"""

import math
import runpy
from importlib import import_module
from itertools import combinations, product
from pathlib import Path

App = import_module("FreeCAD")
Part = import_module("Part")
Mesh = import_module("Mesh")
MeshPart = import_module("MeshPart")
Polygon = import_module("shapely.geometry").Polygon
V = App.Vector
OUT = Path(__file__).resolve().parent
NX = runpy.run_path(str(OUT.parent / "Z_Limit" / "z_limit.py"))["nx_parts"]
TOL, LAYER, RELIEF = 0.001, 0.2, 0.3
FACE, BLOCK, PITCH, STROKE = 108.0, 45.4, 20.0, 224.0
HALF, NOSE, WEB, FLOOR, DECK = 35.0, 45.0, 8.4, -23.5, -18.5
RIB, RUN = 3.0, 25.0
M3, HEAD, INSERT, SHORT = 3.5, 5.5, 4.6, 4.5
LONG_PILOT, SHORT_PILOT = 4.0, 3.9
MGN = list(product((-PITCH / 2, PITCH / 2), repeat=2))
# GT2 belt teeth down. All insert dimensions are installed (displaced polymer) envelopes.
BELT, LAND, GRIP, WIDTH, TRACK = 85.0, 16.5, 1.3, 6.0, 6.5
BASE, LEDGE, CAP_GAP, CAP_H, FOOT = 14.2, 20.2, 0.3, 5.0, 6.1
TAB, JAW, LEFT, RIGHT, SIDE = 12.0, 16.0, 74.0, 96.0, 7.0
TOOTH_P, TOOTH_H, ROOT, CREST = 2.0, 0.6, 0.98, 0.46
REAR, POST_Y = FACE + WEB, 16.0
JAW_X = (BELT - SIDE, BELT + SIDE)
POST_X, HALF_BED = FACE + WEB / 2, TAB + JAW / 2
SEAT, BACK = LEDGE + CAP_GAP, LAND + GRIP
# Motor and involutes
AXIS, MOD, COUNT, ANGLE, LASH = 135.0, 1.5, 20, math.radians(20), 0.18
R = COUNT * MOD / 2
SP, MOT = -R, R
PATTERN, CASE, MOTOR_H, PILOT, PILOT_H = 23.0, 28.2, 32.0, 22.0, 3.0
MOTOR_CLEAR, SHAFT, SHAFT_LEN, FLAT = 2.9, 5.0, 16.0, 2.0
GEAR_Z, GEAR_H, HUB_D, HUB_H, PIN_HOLE = -36.5, 6.0, 18.0, 6.4, 5.1
HUB_Z = GEAR_Z + GEAR_H
SET_Z, SLOT_X, SLOT_W, SLOT_D = HUB_Z + HUB_H / 2, 4.5, 2.75, 5.8
MOTOR_BOLTS = [
    (AXIS + i, MOT + j) for i, j in product((-PATTERN / 2, PATTERN / 2), repeat=2)
]
# Cartridge: two outward-facing 608 cups tightened to the deck by common tie bolts.
OD, ID, B_W, CUP_H, REGISTER = 22.0, 8.0, 7.0, 10.0, 22.1
SHELL, LUG, RELIEVE, INNER, SPACER_ID = 28.0, 8.4, 18.5, 11.0, 8.2
DX, DY = 12.0, 10.8
TIES = [(AXIS + i, SP + j) for i, j in product((-DX, DX), (-DY, DY))]
TOP = DECK + 2 * CUP_H
SHIM, COLLAR_H, COLLAR_D, COVER_H = 1.0, 8.0, 16.0, 14.2
SEAL_BORE, GLAND_D, GLAND_H = 8.4, 11.6, 2.6
SEAL_Z = TOP + COVER_H
LID_Z, LID_H, THREAD_LEN = SEAL_Z + GLAND_H, 3.2, 8.0
BOSS_Z = LID_Z + LID_H
G_OD, G_PITCH, FLOW, NECK = 9.728, 25.4 / 28, 4.2, LID_Z + 0.8
FITTING_H, FIT_AF, TUBE_H = 23.0, 14.0, 28.0
# Metal union stack. Both captive locknuts seal directly to unthreaded PLA.
LOCK_AF, LOCK_H, HEX_CLEAR = 14.0, 4.0, 0.2
STATIC_ID, STATIC_CS, SQUASH, RECESS = 10.0, 1.5, 1.2, 13.9
CAGE_H = LOCK_H + SQUASH
NIPPLE_H, NIPPLE_IN, NIPPLE_AF = 6.0, 7.0, 14.0
CAP_Z, CAP_HGT, CAP_RECESS = BOSS_Z + CAGE_H, 4.8, 2.0
TIE_SEAT = CAP_Z + CAP_HGT
NIPPLE_Z = TIE_SEAT - CAP_RECESS
PCF_Z = NIPPLE_Z + NIPPLE_H
FLANGE_D, FLANGE_H, PIN_GAP = 33.4, 5.8, 0.6
SOCKET_Z = GEAR_Z - FLANGE_H
FACE_Z = SOCKET_Z - CAGE_H
KEY_H, KEY_D, KEY_R, KEY_SWING = 3.8, 32.4, 12.6, math.radians(31)
KEY_Z = FACE_Z - KEY_H
KEY_ANGLES = [math.radians(a) for a in (30, 150, 270)]
KEY_FIX = [(AXIS + KEY_R * math.cos(a), SP + KEY_R * math.sin(a)) for a in KEY_ANGLES]
HEAT_DEPTH, HEAT_ROOF = 3.4, 2.2
# Festo VASB-15-1/8-PUR-B, #1395671. Catalogue p18 L/L1/L2/L3.
CUP_L, PLUG_L, G_STUD, CUP_D, NOMINAL = 25.5, 12.0, 4.7, 15.0, 3.0
PLUG_AF, WASHER_H, WASHER_D = 13.0, 0.8, 13.0
LIP_Z = FACE_Z + G_STUD - CUP_L
PLUG_Z = FACE_Z + G_STUD - PLUG_L
# Axial section from lip to connector and back along the inner surface (height, OD).
BELLOWS = [
    (0, CUP_D),
    (0.55, CUP_D),
    (3.5, 8.5),
    (5.7, 14.2),
    (6.6, 14.2),
    (8.6, 8.4),
    (10.6, 11.4),
    (CUP_L - PLUG_L, 11.4),
    (CUP_L - PLUG_L, NOMINAL),
    (11.2, NOMINAL),
    (11.2, 7.6),
    (8.6, 5.5),
    (6.1, 11.2),
    (3.5, 5.9),
    (0, 13.6),
]


def box(x, y, z, w, d, h):
    return Part.makeBox(w, d, h, V(x, y, z))


def prism(points, direction):
    return Part.Face(Part.makePolygon([V(*v) for v in [*points, points[0]]])).extrude(
        V(*direction)
    )


def cyl(x, y, z, d, h, axis=2):
    return Part.makeCylinder(
        d / 2, h, V(x, y, z), V(1, 0, 0) if axis == 0 else V(0, 0, 1)
    )


def turned(z, d, h):
    return cyl(AXIS, SP, z, d, h)


def annulus(z, d, bore, h):
    return turned(z, d, h).cut(turned(z - 1, bore, h + 2))


def cone(z, a, b, h):
    return Part.makeCone(a / 2, b / 2, h, V(AXIS, SP, z))


def moved(shape, x=0.0, y=0.0, z=0.0):
    copy = shape.copy()
    copy.translate(V(x, y, z))
    return copy


def inverted(shape, z):
    copy = shape.copy()
    copy.rotate(V(AXIS, SP, z), V(1, 0, 0), 180)
    return copy


def roof(x, y, z, d, h):
    r = d / 2**1.5
    triangle = [(x, y + u, z + v) for u, v in ((-r, r), (0, 2 * r), (r, r))]
    return cyl(x, y, z, d, h, 0).fuse(prism(triangle, (h, 0, 0))).removeSplitter()


def hexagon(x, y, z, af, h, axis=2):
    pts = []
    for i in range(6):
        a = i * math.pi / 3 + (math.pi / 6 if axis == 0 else 0)
        u, v = af / math.sqrt(3) * math.cos(a), af / math.sqrt(3) * math.sin(a)
        pts.append((x, y + u, z + v) if axis == 0 else (x + u, y + v, z))
    return prism(pts, (h, 0, 0) if axis == 0 else (0, 0, h))


def area(d):
    return math.pi * d * d / 4


def frustum(a, b, h):
    return math.pi * h * (a * a + a * b + b * b) / 12


def saddle():
    deck = box(FACE, -HALF, FLOOR, NOSE, 2 * HALF, DECK - FLOOR)
    wall = box(FACE, -HALF, DECK, WEB, 2 * HALF, BASE - DECK)
    webs = [
        prism(
            [(REAR, y, DECK), (REAR + RUN, y, DECK), (REAR, y, DECK + RUN)],
            (0, -sg * RIB, 0),
        )
        for sg in (-1, 1)
        for y in (sg * HALF,)
    ]
    stock = deck.fuse((wall, *webs)).removeSplitter()
    cuts = [roof(FACE - 1, y, z, M3, WEB + 2) for y, z in MGN]
    cuts += [cyl(POST_X, y, BASE - 6.2, LONG_PILOT, 7) for y in (-POST_Y, POST_Y)]
    cuts += [
        cyl(AXIS, MOT, DECK - PILOT_H, PILOT, PILOT_H + 1),
        cyl(AXIS, MOT, FLOOR - 1, 6, 7),
        turned(FLOOR - 1, RELIEVE, 7),
    ]
    for holes, d in ((MOTOR_BOLTS, MOTOR_CLEAR), (TIES, SHORT_PILOT)):
        cuts += [cyl(x, y, FLOOR - 1, d, 7) for x, y in holes]
    shape = stock.cut(tuple(cuts)).removeSplitter()
    bed = [
        e
        for e in shape.Edges
        if e.BoundBox.ZMax < FLOOR + TOL
        and e.Length > 30
        and isinstance(e.Curve, Part.Line)
    ]
    assert len(bed) == 4
    vol = 2 * HALF * (NOSE * (DECK - FLOOR) + WEB * (BASE - DECK)) + RIB * RUN**2
    vol -= 4 * WEB * (3 * math.pi / 4 + 1) * (M3 / 2) ** 2 + 2 * area(LONG_PILOT) * 6.2
    vol -= (DECK - FLOOR) * (
        4 * (area(SHORT_PILOT) + area(MOTOR_CLEAR)) + area(RELIEVE) + area(6)
    )
    vol -= (
        PILOT_H * (area(PILOT) - area(6))
        + (NOSE + 2 * HALF) * RELIEF**2
        - 4 * RELIEF**3 / 3
    )
    return shape.makeChamfer(RELIEF, bed), (NOSE, 2 * HALF, BASE - FLOOR), vol


def rack():
    span = 2 * HALF_BED
    block = box(LEFT, -HALF_BED, BASE, REAR - LEFT, span, LEDGE - BASE)
    channel = box(
        BELT - TRACK / 2, -HALF_BED - 1, LAND, TRACK, span + 2, LEDGE - LAND + 1
    )
    cuts = [channel] + [
        cyl(POST_X, y, BASE - 1, M3, LEDGE - BASE + 2) for y in (-POST_Y, POST_Y)
    ]
    teeth = []
    for y in (-TAB, TAB):
        cuts += [cyl(x, y, LEDGE - 3.4, SHORT_PILOT, 4) for x in JAW_X]
        for i in range(1, round(JAW / TOOTH_P)):
            tip = y - JAW / 2 + i * TOOTH_P
            teeth.append(
                prism(
                    [
                        (BELT - WIDTH / 2, tip + u, LAND + v)
                        for u, v in (
                            (-ROOT / 2, 0),
                            (ROOT / 2, 0),
                            (CREST / 2, TOOTH_H),
                            (-CREST / 2, TOOTH_H),
                        )
                    ],
                    (WIDTH, 0, 0),
                )
            )
    vol = (
        ((REAR - LEFT) * span - 2 * area(M3)) * (LEDGE - BASE)
        - TRACK * span * (LEDGE - LAND)
        - 4 * area(SHORT_PILOT) * 3.4
    )
    vol += len(teeth) * WIDTH * TOOTH_H * (ROOT + CREST) / 2
    return (
        block.cut(tuple(cuts)).fuse(tuple(teeth)).removeSplitter(),
        (REAR - LEFT, span, LEDGE - BASE),
        vol,
    )


def clamp():
    lid = box(LEFT, -TAB - JAW / 2, SEAT, RIGHT - LEFT, JAW, CAP_H)
    pad = box(BELT - FOOT / 2, -TAB - JAW / 2, BACK, FOOT, JAW, SEAT - BACK)
    holes = [cyl(x, -TAB, SEAT - 1, M3, CAP_H + 2) for x in JAW_X]
    vol = ((RIGHT - LEFT) * JAW - 2 * area(M3)) * CAP_H + FOOT * JAW * (SEAT - BACK)
    return (
        lid.fuse(pad).cut(tuple(holes)).removeSplitter(),
        (RIGHT - LEFT, JAW, SEAT + CAP_H - BACK),
        vol,
    )


def flange(z, h, hole=M3):
    body = turned(z, SHELL, h).fuse(tuple(cyl(x, y, z, LUG, h) for x, y in TIES))
    body = body.cut(
        tuple(cyl(x, y, z - 1, hole, h + 2) for x, y in TIES)
    ).removeSplitter()
    # Disk plus four ears, subtract each common lens once.
    a, b, c = SHELL / 2, LUG / 2, math.hypot(DX, DY)
    q = (c * c + a * a - b * b) / (2 * c)
    lens = (
        a * a * math.acos(q / a)
        + b * b * math.acos((c - q) / b)
        - c * math.sqrt(a * a - q * q)
    )
    vol = (area(SHELL) + 4 * (area(LUG) - lens - area(hole))) * h
    return body, (2 * DX + LUG, 2 * DY + LUG, h), vol


def cup():
    shape, dims, vol = flange(DECK + CUP_H, CUP_H)
    shape = shape.cut(
        (
            turned(TOP - B_W, REGISTER, B_W + 1),
            turned(TOP - CUP_H - 1, RELIEVE, CUP_H + 2),
        )
    )
    return shape, dims, vol - area(REGISTER) * B_W - area(RELIEVE) * (CUP_H - B_W)


def cover():
    shape, dims, vol = flange(TOP, COVER_H)
    rise = (RELIEVE - SEAL_BORE) / 2 + LAYER / 2
    h = SHIM + COLLAR_H
    assert COVER_H >= h + rise
    opening = turned(TOP, RELIEVE, h).fuse(
        (
            cone(TOP + h, RELIEVE, SEAL_BORE, rise),
            turned(TOP + h + rise, SEAL_BORE, COVER_H - h - rise),
        )
    )
    return (
        shape.cut(opening),
        dims,
        vol
        - area(RELIEVE) * h
        - frustum(RELIEVE, SEAL_BORE, rise)
        - area(SEAL_BORE) * (COVER_H - h - rise),
    )


def gland():
    shape, dims, vol = flange(SEAL_Z, GLAND_H)
    return (
        shape.cut(turned(SEAL_Z, GLAND_D, GLAND_H)),
        dims,
        vol - area(GLAND_D) * GLAND_H,
    )


def hex_area(af):
    return math.sqrt(3) * af**2 / 2


def nut_seat(z):
    # Printed small aperture down; turn over for the lower cartridge.
    return turned(z, RECESS, SQUASH).fuse(
        hexagon(AXIS, SP, z + SQUASH, LOCK_AF + HEX_CLEAR, LOCK_H)
    )


def seat_volume():
    return area(RECESS) * SQUASH + hex_area(LOCK_AF + HEX_CLEAR) * LOCK_H


def manifold():
    shape, dims, vol = flange(LID_Z, LID_H + CAGE_H)
    rise = (SEAL_BORE - FLOW + LAYER) / 2
    land = LID_H - rise
    bore = turned(LID_Z, SEAL_BORE, land).fuse(
        (cone(LID_Z + land, SEAL_BORE, FLOW, rise), nut_seat(BOSS_Z))
    )
    vol -= area(SEAL_BORE) * land + frustum(SEAL_BORE, FLOW, rise) + seat_volume()
    return shape.cut(bore), dims, vol


def nipple_cap():
    shape, dims, vol = flange(CAP_Z, CAP_HGT)
    clear_d, well = 10.2, 17.0
    aperture = turned(CAP_Z, clear_d, CAP_HGT).fuse(turned(NIPPLE_Z, well, CAP_RECESS))
    vol -= area(clear_d) * (CAP_HGT - CAP_RECESS) + area(well) * CAP_RECESS
    return shape.cut(aperture), dims, vol


def cup_cage():
    # Flats bear torque; a separate clockable key bears on the smaller plug hex.
    seat = inverted(nut_seat(FACE_Z), FACE_Z + CAGE_H / 2)
    holes = tuple(cyl(x, y, FACE_Z, M3, CAGE_H) for x, y in KEY_FIX)
    shape = turned(FACE_Z, KEY_D, CAGE_H).cut((seat, *holes))
    vol = (area(KEY_D) - 3 * area(M3)) * CAGE_H - seat_volume()
    return shape, (KEY_D, KEY_D, CAGE_H), vol


def key_slot(angle):
    # True annular slots, rounded ends. ±31° covers any hex/thread clocking.
    centre = V(AXIS, SP, KEY_Z)
    a, b = angle - KEY_SWING, angle + KEY_SWING
    axis = V(0, 0, 1)
    p = KEY_R + M3 / 2
    q = KEY_R - M3 / 2

    def arc(r):
        return Part.makeCircle(r, centre, axis, math.degrees(a), math.degrees(b))

    def point(t, r):
        return centre + V(r * math.cos(t), r * math.sin(t), 0)

    edges = [
        arc(p),
        Part.makeLine(point(b, p), point(b, q)),
        arc(q),
        Part.makeLine(point(a, q), point(a, p)),
    ]
    band = Part.Face(Part.Wire(edges)).extrude(V(0, 0, KEY_H))
    ends = [Part.makeCylinder(M3 / 2, KEY_H, point(t, KEY_R)) for t in (a, b)]
    return band.fuse(tuple(ends)).removeSplitter()


def cup_key():
    opening = hexagon(AXIS, SP, KEY_Z, PLUG_AF + HEX_CLEAR, KEY_H)
    slots = [key_slot(a) for a in KEY_ANGLES]
    shape = turned(KEY_Z, KEY_D, KEY_H).cut((opening, *slots))
    slot = 2 * KEY_SWING * KEY_R * M3 + area(M3)
    vol = (area(KEY_D) - hex_area(PLUG_AF + HEX_CLEAR) - 3 * slot) * KEY_H
    return shape, (KEY_D, KEY_D, KEY_H), vol


def profile(phase):
    """20 degree involute; each gear gives up half the backlash at the pitch circle."""
    root, tip, base = R - 1.25 * MOD, R + MOD, R * math.cos(ANGLE)
    half = math.pi / (2 * COUNT) - LASH / (4 * R)
    step = 2 * math.pi / COUNT
    flank = []
    for i in range(10):
        a = i / 9 * math.acos(base / tip)
        flank.append(
            (base / math.cos(a), half + math.tan(ANGLE) - ANGLE - math.tan(a) + a)
        )
    a = flank[0][1]
    tooth = [
        (root, -a),
        *((r, -v) for r, v in flank),
        (tip, 0),
        *reversed(flank),
        (root, a),
        (root, step / 2),
    ]
    return [
        (r * math.cos(v + phase + i * step), r * math.sin(v + phase + i * step))
        for i in range(COUNT)
        for r, v in tooth
    ]


def gear(driver):
    y = MOT if driver else SP
    poly = profile(-math.pi / 2 if driver else math.pi / 2 + math.pi / COUNT)
    base = GEAR_Z + PIN_GAP if driver else GEAR_Z
    width = HUB_Z - base
    gear = prism([(AXIS + x, y + v, base) for x, v in poly], (0, 0, width))
    vol = Polygon(poly).area * width
    x0, y0, x1, y1 = Polygon(poly).bounds
    if driver:
        hub = cyl(AXIS, y, HUB_Z, HUB_D, HUB_H)
        bore = cyl(AXIS, y, GEAR_Z - 1, PIN_HOLE, GEAR_H + HUB_H + 2)
        # The nut's parallel flats bear against the sides. Its lower vertex
        # rests just above the gear web; the deck traps it once installed.
        slot = box(AXIS + SLOT_X, y - SLOT_D / 2, HUB_Z, SLOT_W, SLOT_D, HUB_H)
        # Flat sides keep the radial access and the two intersecting cylindrical
        # walls analytic through STEP. The roof remains tangent to a 3.4 gauge.
        w = 1.7
        t = w * (math.sqrt(2) - 1)
        window = [(-w, -w), (w, -w), (w, t), (0, w + t), (-w, t)]
        access = prism(
            [(AXIS, y + u, SET_Z + v) for u, v in window], (HUB_D / 2 + 1, 0, 0)
        )
        hub = hub.cut((bore, slot, access)).removeSplitter()
        vol += hub.Volume - area(PIN_HOLE) * width
        shape = gear.cut(bore).fuse(hub).removeSplitter()
        return shape, (x1 - x0, y1 - y0, width + HUB_H), vol
    # Flat flange supports the teeth and carries three blind, conical-roof
    # insert pilots. The shorter pinion clears the rotating disc at every phase.
    flange_stock = turned(SOCKET_Z, FLANGE_D, FLANGE_H)
    boss = turned(HUB_Z, INNER, DECK - HUB_Z)
    neck = turned(DECK, ID, NECK - DECK)
    h = NECK - SOCKET_Z
    cuts = [turned(SOCKET_Z, FLOW, h)]
    for x, y in KEY_FIX:
        roof = Part.makeCone(
            SHORT_PILOT / 2, 0, HEAT_ROOF, V(x, y, SOCKET_Z + HEAT_DEPTH)
        )
        cuts.append(cyl(x, y, SOCKET_Z, SHORT_PILOT, HEAT_DEPTH).fuse(roof))
    shape = gear.fuse((flange_stock, boss, neck)).cut(tuple(cuts))
    vol += (
        area(FLANGE_D) * FLANGE_H
        + area(INNER) * (DECK - HUB_Z)
        + area(ID) * (NECK - DECK)
    )
    vol -= area(FLOW) * h + 3 * area(SHORT_PILOT) * (HEAT_DEPTH + HEAT_ROOF / 3)
    return shape, (FLANGE_D, FLANGE_D, h), vol


def festo():
    # Separate brass, OL gasket and PUR envelopes make the section legible.
    head = hexagon(AXIS, SP, PLUG_Z, PLUG_AF, FACE_Z - WASHER_H - PLUG_Z)
    stud = turned(FACE_Z - WASHER_H, G_OD, G_STUD + WASHER_H)
    plug = head.fuse(stud).cut(turned(PLUG_Z, NOMINAL, PLUG_L))
    section = [V(AXIS + d / 2, SP, LIP_Z + z) for z, d in BELLOWS]
    face = Part.Face(Part.makePolygon([*section, section[0]]))
    return {
        "FestoPlug": plug,
        "FestoOL": annulus(FACE_Z - WASHER_H, WASHER_D, G_OD, WASHER_H),
        "FestoBellows": face.revolve(V(AXIS, SP, 0), V(0, 0, 1), 360),
    }


def bearing():
    block = box(FACE - 10, -BLOCK / 2, -13.5, 10, BLOCK, 27)
    holes = [cyl(FACE - 5, y, z, 3.1, 6, 0) for y, z in MGN]
    channel = box(FACE - 11, -BLOCK / 2 - 1, -6.25, 6.25, BLOCK + 2, 12.5)
    return block.cut((channel, *holes))


def socket(x, y, z, axis=2):
    return cyl(x, y, z, HEAD, 3, axis).cut(
        hexagon(
            x + 1.5 if axis == 0 else x, y, z if axis == 0 else z + 1.5, 2.5, 2, axis
        )
    )


def face_ring(z):
    # 10 x 1.5 ring in a 1.2 axial pocket. Preserve cross-sectional area.
    a = STATIC_CS**2 / (2 * SQUASH)
    centre = V(AXIS + (STATIC_ID + STATIC_CS) / 2 + 0.15, SP, z + SQUASH / 2)
    ellipse = Part.Ellipse(centre + V(a, 0, 0), centre + V(0, 0, SQUASH / 2), centre)
    return Part.Face(Part.Wire(ellipse.toShape())).revolve(
        V(AXIS, SP, 0), V(0, 0, 1), 360
    )


def union_parts():
    items = {}
    for side, z, seal in (
        ("Lower", FACE_Z, SOCKET_Z - SQUASH),
        ("Upper", BOSS_Z + SQUASH, BOSS_Z),
    ):
        items[side + "Locknut"] = hexagon(AXIS, SP, z, LOCK_AF, LOCK_H).cut(
            turned(z, G_OD, LOCK_H)
        )
        items[side + "FaceSeal"] = face_ring(seal)
    body = hexagon(AXIS, SP, NIPPLE_Z, NIPPLE_AF, NIPPLE_H)
    bottom = NIPPLE_Z - NIPPLE_IN
    body = body.fuse((turned(bottom, G_OD, NIPPLE_IN), turned(PCF_Z, G_OD, THREAD_LEN)))
    items["Nipple"] = body.cut(turned(bottom, FLOW, PCF_Z + THREAD_LEN - bottom))
    for i, (x, y) in enumerate(KEY_FIX):
        items[f"KeyInsert{i}"] = cyl(x, y, SOCKET_Z, SHORT, 3).cut(
            cyl(x, y, SOCKET_Z, 3.1, 3)
        )
        head = cyl(x, y, KEY_Z - 3, HEAD, 3).cut(hexagon(x, y, KEY_Z - 3, 2.5, 1.5))
        items[f"KeyBolt{i}"] = head.fuse(cyl(x, y, KEY_Z, 3, 12))
    return items


def hardware():
    items = {"MGN12H_Gauge": bearing()}
    for i, (y, z) in enumerate(MGN):
        items[f"RailBolt{i}"] = cyl(REAR - 12, y, z, 3, 12, 0).fuse(
            socket(REAR, y, z, 0)
        )
    for i, y in enumerate((-POST_Y, POST_Y)):
        items[f"RackBolt{i}"] = cyl(POST_X, y, LEDGE - 10, 3, 10).fuse(
            socket(POST_X, y, LEDGE)
        )
        items[f"RackInsert{i}"] = cyl(POST_X, y, BASE - 5.7, INSERT, 5.7).cut(
            cyl(POST_X, y, BASE - 6, 3.1, 7)
        )
    for i, (x, y) in enumerate(product(JAW_X, (-TAB, TAB))):
        z = SEAT + CAP_H
        items[f"ClampBolt{i}"] = cyl(x, y, z - 8, 3, 8).fuse(socket(x, y, z))
        items[f"ClampInsert{i}"] = cyl(x, y, LEDGE - 3, SHORT, 3).cut(
            cyl(x, y, LEDGE - 4, 3.1, 5)
        )
    for i, (x, y) in enumerate(TIES):
        items[f"TieBolt{i}"] = cyl(x, y, FLOOR, 3, 55).fuse(socket(x, y, TIE_SEAT))
        items[f"DeckInsert{i}"] = cyl(x, y, FLOOR, SHORT, 3).cut(
            cyl(x, y, FLOOR - 1, 3.1, 5)
        )
    motor = box(AXIS - CASE / 2, MOT - CASE / 2, DECK, CASE, CASE, MOTOR_H)
    motor = motor.fuse(cyl(AXIS, MOT, DECK - PILOT_H, PILOT, PILOT_H))
    for i, (x, y) in enumerate(MOTOR_BOLTS):
        motor = motor.cut(cyl(x, y, DECK - 1, 2.6, 5))
        items[f"MotorBolt{i}"] = cyl(x, y, FLOOR, 2.5, 8).fuse(
            cyl(x, y, FLOOR - 2.5, 4.5, 2.5)
        )
    items["NEMA11"] = motor
    shaft = cyl(AXIS, MOT, DECK - SHAFT_LEN, SHAFT, SHAFT_LEN - PILOT_H)
    items["MotorShaft"] = shaft.cut(
        box(AXIS + FLAT, MOT - 3, DECK - SHAFT_LEN - 1, 3, 6, SHAFT_LEN)
    )
    items["Grub"] = cyl(AXIS + FLAT, MOT, SET_Z, 3, 6, 0).cut(
        hexagon(AXIS + FLAT + 4, MOT, SET_Z, 1.5, 3, 0)
    )
    items["Nut"] = hexagon(AXIS + SLOT_X, MOT, SET_Z, 5.5, 2.4, 0).cut(
        cyl(AXIS, MOT, SET_Z, 3.1, 9, 0)
    )
    items["Lower608"] = annulus(DECK, OD, ID, B_W)
    items["Upper608"] = annulus(TOP - B_W, OD, ID, B_W)
    items["InnerSpacer"] = annulus(DECK + B_W, INNER, SPACER_ID, 2 * (CUP_H - B_W))
    items["ThrustShim"] = annulus(TOP, INNER, SPACER_ID, SHIM)
    items["StopCollar"] = annulus(TOP + SHIM, COLLAR_D, ID, COLLAR_H)
    # 8x2 ring represented at fitted squeeze, conserving cross-sectional area.
    r = (GLAND_D - ID) / 4
    centre = V(AXIS + ID / 2 + r, SP, SEAL_Z + GLAND_H / 2)
    ellipse = Part.Ellipse(centre + V(0, 0, 1 / r), centre + V(r, 0, 0), centre)
    items["Seal"] = Part.Face(Part.Wire(ellipse.toShape())).revolve(
        V(AXIS, SP, 0), V(0, 0, 1), 360
    )
    nut = hexagon(AXIS, SP, PCF_Z, FIT_AF, 11)
    pcf = nut.fuse(
        (turned(PCF_Z + 11, 12, FITTING_H - 11), turned(PCF_Z + FITTING_H, 13, 2))
    )
    items["PCF0601"] = pcf.cut(
        (
            turned(PCF_Z, G_OD, THREAD_LEN),
            turned(PCF_Z, FLOW, FITTING_H + 2),
            turned(PCF_Z + FITTING_H - 7, 6, 10),
        )
    )
    items["Tube"] = annulus(PCF_Z + FITTING_H - 7, 6, 4, TUBE_H)
    items.update(festo())
    items.update(union_parts())
    return items


def clear(a, b, names):
    if not a.BoundBox.intersect(b.BoundBox):
        return 0
    volume = abs(a.common(b).Volume)
    assert volume < TOL, (names, volume)
    return 1


def mesh_check():
    # Every boundary point moves at most (R+m)*delta. Cover gaps between samples,
    # not just the single phase drawn in the assembly. Both outlines repeat at 18 degrees.
    samples = 120
    step = 2 * math.pi / COUNT / samples
    low = math.inf
    for i in range(samples):
        a = Polygon([(x, y + MOT) for x, y in profile(-math.pi / 2 + i * step)])
        b = Polygon(
            [(x, y + SP) for x, y in profile(math.pi / 2 + math.pi / COUNT - i * step)]
        )
        low = min(low, a.distance(b))
    bound = low - (R + MOD) * step
    assert bound > 0 and 0.15 <= LASH <= 0.20
    print("MESH", samples, "closest", low, "continuous lower bound", bound, flush=True)


def audit(parts, refs, origin):
    stationary = {
        u: s for u, s in refs.items() if u not in ("id5", "id6", "id7", "id12")
    }
    rail = stationary["id13"].BoundBox
    lo, hi = rail.YMin + BLOCK / 2, rail.YMax - BLOCK / 2
    gap = parts["Rack"].BoundBox.ZMin - stationary["id18"].BoundBox.ZMax
    assert gap >= 2.8 and hi - lo >= STROKE and BASE > 13.5
    assert abs(origin.x - FACE) < TOL and abs(origin.z + LAND - 42.964577) < TOL
    assert WEB >= 4 and LEDGE - 3.4 > BASE and SEAT + CAP_H - 8 > LEDGE - 3
    assert 0.2 <= (TRACK - FOOT) / 2 + 1e-8 <= 0.4 and (WEB - INSERT) / 2 >= 1.6
    assert 0.15 <= LASH <= 0.20 and abs(SP - MOT) == MOD * COUNT
    assert math.hypot(DX, DY) - HEAD / 2 > FIT_AF / math.sqrt(3)
    assert 5.5 < SLOT_D < 11 / math.sqrt(3) < HUB_H and SLOT_W > 2.4
    # Minimum web at the flats and OD. Bolt stations are normal to nut flats.
    web = min(
        KEY_R - M3 / 2 - (LOCK_AF + HEX_CLEAR) / 2,
        KEY_D / 2 - (LOCK_AF + HEX_CLEAR) / math.sqrt(3),
    )
    assert web >= 3 and KEY_R - M3 / 2 - (PLUG_AF + HEX_CLEAR) / math.sqrt(3) >= 3
    assert HEAT_DEPTH + HEAT_ROOF < FLANGE_H and HEAT_ROOF > SHORT_PILOT / 2
    assert abs(KEY_H + CAGE_H + 3 - 12) < TOL and PIN_GAP > 0
    assert G_STUD >= LOCK_H >= 3.5 and G_STUD - LOCK_H < SQUASH
    assert BOSS_Z < NIPPLE_Z - NIPPLE_IN <= BOSS_Z + SQUASH
    assert abs(parts["FestoBellows"].BoundBox.ZMin - LIP_Z) < TOL
    print(
        "FESTO",
        "min wall",
        web,
        "seat",
        FACE_Z + origin.z,
        "lip",
        LIP_Z + origin.z,
        flush=True,
    )
    assert (
        abs(TIE_SEAT - FLOOR - 55) < TOL
        and NECK < BOSS_Z - (SEAL_BORE - FLOW + LAYER) / 2
    )
    print(
        "SWEEP",
        lo + origin.y,
        hi + origin.y,
        "GAPS extrusion",
        gap,
        "block",
        BASE - 13.5,
        flush=True,
    )
    checks = 0
    for (name, a), (other, b) in combinations(parts.items(), 2):
        checks += clear(a, b, (name, other))
    for name, part in parts.items():
        b = part.BoundBox
        if name in (
            "Pinion",
            "Spindle",
            "CupCage",
            "CupKey",
            "LowerLocknut",
            "LowerFaceSeal",
        ) or name.startswith(("Festo", "KeyBolt", "KeyInsert")):
            y = MOT if name == "Pinion" else SP
            radius = R + MOD if name == "Pinion" else FLANGE_D / 2
            swept = box(
                AXIS - radius,
                y + lo - radius,
                b.ZMin,
                2 * radius,
                hi - lo + 2 * radius,
                b.ZLength,
            )
        elif name == "MGN12H_Gauge":
            # Sweep a solid channel section without screw holes.
            swept = box(FACE - 10, lo - BLOCK / 2, -13.5, 10, rail.YLength, 27).cut(
                box(FACE - 11, rail.YMin - 1, -6.25, 6.25, rail.YLength + 2, 12.5)
            )
        else:
            swept = box(
                b.XMin, b.YMin + lo, b.ZMin, b.XLength, b.YLength + hi - lo, b.ZLength
            )
        for uid, s in stationary.items():
            checks += clear(swept, s, (name, uid, "full stroke"))
    # MGN and motor screws precede the payload. All four tie sockets and both
    # clamp pairs must remain accessible with the motor and spindle installed.
    for i, (y, z) in enumerate(MGN):
        key = cyl(REAR + 3, y, z, 4, 50, 0)
        for name in ("Carriage", "Rack", "Clamp", "OtherClamp"):
            checks += clear(key, parts[name], ("H key", i, name))
    for name, s in parts.items():
        if name.startswith(("RackBolt", "ClampBolt", "TieBolt")):
            p = s.BoundBox.Center
            shank = cyl(p.x, p.y, s.BoundBox.ZMax, 4, 60)
            for other, solid in parts.items():
                checks += clear(shank, solid, (name, "driver", other))
    gauges = {
        "Key": cyl(AXIS + HUB_D / 2, MOT, SET_Z, 3, 35, 0),
        "Vacuum": turned(LIP_Z, 2.9, parts["Tube"].BoundBox.ZMax - LIP_Z),
    }
    for y in (-HALF_BED, TAB - JAW / 2):
        gauges[f"Belt{y}"] = box(
            BELT - WIDTH / 2, y, LAND + TOOTH_H, WIDTH, JAW, GRIP - TOOTH_H
        )
    # The assembly fixture holds the locknut before the key is fastened.
    for i, (x, y) in enumerate(KEY_FIX):
        key = cyl(x, y, LIP_Z, 4, KEY_Z - 3 - LIP_Z)
        for name, part in parts.items():
            checks += clear(key, part, ("cup key", i, name))
    for key, gauge in gauges.items():
        for name, part in parts.items():
            checks += clear(gauge, part, (name, key))
    print(
        "CLEAR",
        len(parts),
        "components",
        checks,
        "exact broad-phase survivors",
        flush=True,
    )
    mesh_check()


def validate(name, shape, dims=None, volume=None):
    assert not shape.isNull() and shape.isValid() and len(shape.Solids) == 1, name
    shape.check(True)
    b = shape.BoundBox
    size = (b.XLength, b.YLength, b.ZLength)
    assert min(size) > 0 and 0 < shape.Volume <= math.prod(size) + TOL, name
    if dims is not None and volume is not None:
        assert max(abs(u - v) for u, v in zip(size, dims)) < TOL, (name, b, dims)
        assert abs(shape.Volume - volume) < TOL, (name, shape.Volume, volume)
        print("VALID", name, size, round(shape.Volume, 6), flush=True)


def export(doc, models):
    for name, (shape, dims, volume) in models.items():
        obj = doc.addObject("Part::Feature", "Export" + name)
        obj.Shape = moved(shape, x=-FACE)
        path = str(OUT / (name + ".step"))
        Part.export([obj], path)
        doc.removeObject(obj.Name)
        validate(name, Part.read(path), dims, volume)
        bed = inverted(shape, 0) if name in ("Clamp", "CupCage") else shape.copy()
        b = bed.BoundBox
        bed.translate(V(-b.XMin, -b.YMin, -b.ZMin))
        mesh = MeshPart.meshFromShape(
            Shape=bed, LinearDeflection=0.05, AngularDeflection=0.1, Relative=False
        )
        path = str(OUT / (name + ".stl"))
        mesh.write(path)
        check = Mesh.Mesh(path)
        assert (
            check.isSolid()
            and check.countComponents() == 1
            and abs(check.BoundBox.ZMin) < TOL
        ), name
        assert math.isclose(check.Volume, volume, rel_tol=0.001), (
            name,
            check.Volume,
            volume,
        )
        # Inspect the final file, not just the CAD conventions. Ignore only bed
        # contact; a 0.05 degree allowance covers single precision STL facets.
        steep = [
            f
            for f in check.Facets
            if f.Normal.z < -math.cos(math.radians(44.95))
            and max(p[2] for p in f.Points) > TOL
        ]
        assert not steep, (name, len(steep), steep[0].Points, steep[0].Normal)
        print("STL", name, check.CountFacets, round(check.Volume, 4), flush=True)


def build():
    doc = App.newDocument("X_Carriage")
    models = {
        "Carriage": saddle(),
        "Rack": rack(),
        "Clamp": clamp(),
        "BearingCup": cup(),
        "CollarCover": cover(),
        "Gland": gland(),
        "Manifold": manifold(),
        "NippleCap": nipple_cap(),
        "CupCage": cup_cage(),
        "CupKey": cup_key(),
        "Pinion": gear(True),
        "Spindle": gear(False),
    }
    parts = {k: v[0] for k, v in models.items()}
    # Installed solids include heat displacement and BSPP major-diameter envelopes.
    # STEP/STL are pre-finishing stock, with the smaller as-printed pilots.
    seats = [cyl(x, y, FLOOR, SHORT, 3) for x, y in TIES]
    seats += [cyl(POST_X, y, BASE - 5.7, INSERT, 5.7) for y in (-POST_Y, POST_Y)]
    parts["Carriage"] = parts["Carriage"].cut(tuple(seats))
    parts["Rack"] = parts["Rack"].cut(
        tuple(cyl(x, y, LEDGE - 3, SHORT, 3) for x, y in product(JAW_X, (-TAB, TAB)))
    )
    parts["Spindle"] = parts["Spindle"].cut(
        tuple(cyl(x, y, SOCKET_Z, SHORT, 3) for x, y in KEY_FIX)
    )
    parts["OtherClamp"] = moved(parts["Clamp"], y=2 * TAB)
    parts["LowerCup"] = inverted(parts["BearingCup"], DECK + CUP_H)
    purchased = hardware()
    source = list(NX())
    origin = next(s.Placement.Base for uid, _, s in source if uid == "id7")
    refs = {uid: moved(s, y=-origin.y, z=-origin.z) for uid, _, s in source}
    assert len(refs) == 27
    root = doc.addObject("App::Part", "Replacement")
    root.Placement = App.Placement(V(0, origin.y, origin.z), App.Rotation())
    bolts = root.newObject("App::Part", "Hardware")
    for group, items in ((root, parts), (bolts, purchased)):
        for name, s in items.items():
            group.newObject("Part::Feature", name).Shape = s
    # Only metal hardware carries pipe threads; envelopes are major diameters.
    for feature, thread, pitch, depth in (
        (doc.Nipple, "G 1/8 lower; match upper BSPP/BSPT to PCF", G_PITCH, NIPPLE_IN),
        (doc.UpperLocknut, "G 1/8 BSPP female", G_PITCH, LOCK_H),
        (doc.LowerLocknut, "G 1/8 BSPP female", G_PITCH, LOCK_H),
        (doc.FestoPlug, "G 1/8 BSPP male, 55 deg, 28 TPI", G_PITCH, G_STUD),
    ):
        feature.addProperty("App::PropertyString", "Thread", "Finishing")
        feature.addProperty("App::PropertyLength", "Pitch", "Finishing")
        feature.addProperty("App::PropertyLength", "ThreadLength", "Finishing")
        feature.Thread, feature.Pitch, feature.ThreadLength = thread, pitch, depth
    doc.FestoBellows.Label = "Festo VASB-15-1/8-PUR-B (1395671) · PUR"
    machine = doc.addObject("App::Part", "NXContext")
    for uid, name, s in source:
        if uid in ("id5", "id6", "id7"):
            continue
        obj = machine.newObject("Part::Feature", "NX_" + uid)
        obj.Label = Path(name).stem
        obj.Shape = s
        if uid == "id12":
            obj.Visibility = False
    doc.recompute()
    assert all("Invalid" not in o.State for o in doc.Objects)
    for name, (s, dims, vol) in models.items():
        validate(name, s, dims, vol)
    for name, s in purchased.items():
        validate(name, s)
    for name, delta in (
        (
            "Carriage",
            12 * (area(SHORT) - area(SHORT_PILOT))
            + 11.4 * (area(INSERT) - area(LONG_PILOT)),
        ),
        ("Rack", 12 * (area(SHORT) - area(SHORT_PILOT))),
        ("Spindle", 9 * (area(SHORT) - area(SHORT_PILOT))),
    ):
        validate(
            name + " fitted", parts[name], models[name][1], models[name][2] - delta
        )
    for name, base in (("OtherClamp", "Clamp"), ("LowerCup", "BearingCup")):
        validate(name, parts[name], *models[base][1:])
    audit({**parts, **purchased}, refs, origin)
    export(doc, models)
    doc.recompute()
    doc.saveAs(str(OUT / "X_Carriage.FCStd"))
    print("SAVED X_Carriage", flush=True)


if __name__ == "__main__":
    build()
