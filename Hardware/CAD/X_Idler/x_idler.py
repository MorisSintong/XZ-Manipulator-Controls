"""Run with freecadcmd. Local origin = boom end on GT2 axis. All lengths in mm."""

import math
import runpy
from importlib import import_module
from itertools import combinations
from pathlib import Path

App = import_module("FreeCAD")
Part = import_module("Part")
MeshPart = import_module("MeshPart")
Mesh = import_module("Mesh")
V = App.Vector
OUT = Path(__file__).resolve().parent
V2 = OUT.parent / "X_Carriage"
REF = runpy.run_path(str(V2 / "x_carriage.py"))
X, END, Z = 85.0, 270.0, 26.619
DATUM = V(X, END, Z)
TOL, RELIEF = 0.001, 0.3
# -X shoe on occurrence id18. The MGN rail is on the opposite face.
BACK, SLOT_Z = 75.000011124848 - X, 26.460206282858 - Z
LAP, FIX_Y, KEY_Y, KEY_D, KEY_H = 44.0, (-34.0, -10.0), 12.0, 1.35, 5.8
STOP, TOE, SPINE, SILL = 4.0, -5.5, 10.5, -5.25
RAIL_X, SETBACK = 7.0, 3.0
# Carriageway: open loading bay, then two opposed 45 degree retaining ways.
PLAY, STROKE, CENTRE = 0.25, 12.0, 36.0
HALF, BOTTOM, KNEE, TOP = 15.8, -10.0, 11.0, 16.5
OUTER, BED, RIDGE, LIP = 20.3, -14.8, 21.5, 9.0
CLEAR_X, FLOOR = HALF + PLAY, BOTTOM - PLAY
SLOPE_Z = KNEE + (math.sqrt(2) - 1) * PLAY
GUIDE, WALL, REAR = 50.0, 78.0, 86.0
# Slider dimensions relative to the pin. Nose and tail are measured along +Y.
NOSE, THROAT, TAIL, FORK = -9.0, 10.0, 35.5, 10.0
PIN_SEAT, PIN_NUT, HEAD_HOLE = 10.55, -10.1, 9.2
DRAW_SEAT, POCKET, AF = 29.0, 4.4, 8.4
M5, CLEAR, HEAD, HEAD_H, SOCKET = 5.0, 5.6, 8.5, 5.0, 4.0
HEX, NUT_H, RING_OD, RING_ID = 8.0, 4.0, 10.0, 5.3
FIX_L, PIN_L, DRAW_L, FIX_W, DRAW_W = 16.0, 25.0, 35.0, 0.8, 1.0
# End-load M5 T-nut: flat shoulder bearing against V-slot lips, relieved nose.
BEARING, TAPER, DEPTH, WING, TIP, T_LEN = 1.7, 3.1, 5.2, 4.9, 2.8, 10.0
PITCH_R, FLANGE, PULLEY, TRACK = 20 / math.pi, 18.0, 8.5, 7.0
SHIM, SHIM_OD = 0.5, 7.0
TRIM = (FORK - PULLEY) / 2 - SHIM
WIDTH, BELT_IN, BELT_OUT = REF["WIDTH"], 0.9, 0.48
ROOT, BACK_R = PITCH_R - BELT_IN, PITCH_R + BELT_OUT
STRAND_START = -53.2 - END


def box(x0, x1, y0, y1, z0, z1):
    return Part.makeBox(x1 - x0, y1 - y0, z1 - z0, V(x0, y0, z0))


def move(shape, delta):
    other = shape.copy()
    other.translate(delta)
    return other


def prism(points, vector):
    return REF["prism"](points, vector)


def section(xz, y, length):
    return prism([(x, y, z) for x, z in xz], (0, length, 0))


def circle(x, y, z, diameter, length, along_y=False):
    axis = V(0, 1, 0) if along_y else V(1, 0, 0)
    return Part.makeCylinder(diameter / 2, length, V(x, y, z), axis)


def polygon(x, y, z, path, length, along_y=False):
    if along_y:
        return section([(x + a, z + b) for a, b in path], y, length)
    return prism([(x, y + a, z + b) for a, b in path], (length, 0, 0))


def roof(x, y, z, diameter, length, along_y=False):
    t = diameter / math.sqrt(8)
    cap = polygon(x, y, z, [(-t, t), (0, 2 * t), (t, t)], length, along_y)
    return circle(x, y, z, diameter, length, along_y).fuse(cap).removeSplitter()


def roof_area(d):
    return (1 + 3 * math.pi / 4) * (d / 2) ** 2


def bed_relief(shape, z, half):
    # Only long outside bed edges: do not break the aluminium datum or fork gap.
    edges = [
        e
        for e in shape.Edges
        if e.BoundBox.ZMax < z + TOL
        and e.BoundBox.YLength > TOL
        and abs(abs(e.CenterOfMass.x) - half) < TOL
    ]
    assert len(edges) == 2
    return shape.makeChamfer(RELIEF, edges), sum(
        e.Length for e in edges
    ) * RELIEF**2 / 2


def body():
    # Non-overlapping section areas provide an independent stock-volume calculation.
    base = box(-OUTER, OUTER, 0, REAR, BED, FLOOR)
    blocks = [
        box(-OUTER, BACK, -LAP, 0, BED, SPINE),
        box(-OUTER, TOE, 0, STOP, FLOOR, SPINE),
        box(-OUTER, -CLEAR_X, STOP, GUIDE, FLOOR, SPINE),
        box(CLEAR_X, OUTER, 0, GUIDE, FLOOR, SILL),
        box(-OUTER, OUTER, WALL, REAR, FLOOR, RIDGE),
    ]
    left = (OUTER + BACK) * LAP * (SPINE - BED)
    stop = (OUTER + TOE) * STOP * (SPINE - FLOOR)
    rail = OUTER - CLEAR_X
    low = rail * ((GUIDE - STOP) * (SPINE - FLOOR) + GUIDE * (SILL - FLOOR))
    vol = 2 * OUTER * (REAR * (FLOOR - BED) + (RIDGE - FLOOR) * (REAR - WALL))
    vol += left + stop + low
    over = CLEAR_X - LIP
    for sign in (-1, 1):
        profile = [
            (CLEAR_X, FLOOR),
            (OUTER, FLOOR),
            (OUTER, RIDGE),
            (LIP, RIDGE),
            (LIP, SLOPE_Z + over),
            (CLEAR_X, SLOPE_Z),
        ]
        blocks.append(section([(sign * x, z) for x, z in profile], GUIDE, WALL - GUIDE))
    vol += (
        2
        * (WALL - GUIDE)
        * (rail * (RIDGE - FLOOR) + over * (RIDGE - SLOPE_Z - over / 2))
    )
    key_base = SLOT_Z - KEY_H / 2
    key = [
        (BACK, key_base),
        (BACK + KEY_D, key_base + KEY_D),
        (BACK + KEY_D, key_base + KEY_H),
        (BACK, key_base + KEY_H),
    ]
    blocks.append(section(key, -(LAP + KEY_Y) / 2, KEY_Y))
    vol += KEY_D * (KEY_H - KEY_D / 2) * KEY_Y
    # Clear the very end of the MGN12H as well as the rail: coplanar faces
    # pass a volume-only check but would act as a hard stop on the carriage.
    vol -= SETBACK * ((OUTER - RAIL_X) * (FLOOR - BED) + rail * (SILL - FLOOR))
    cutters = [roof(-OUTER - 1, y, SLOT_Z, CLEAR, OUTER + BACK + 2) for y in FIX_Y]
    cutters.append(roof(0, WALL - 1, 0, CLEAR, REAR - WALL + 2, True))
    cutters.append(box(RAIL_X, OUTER + 1, -1, SETBACK, BED - 1, RIDGE + 1))
    vol -= roof_area(CLEAR) * (len(FIX_Y) * (OUTER + BACK) + REAR - WALL)
    stock = (
        base.fuse(tuple(blocks)).removeSplitter().cut(tuple(cutters)).removeSplitter()
    )
    result, delta = bed_relief(stock, BED, OUTER)
    return result, (2 * OUTER, REAR + LAP, RIDGE - BED), vol - delta


def slider():
    slope = TOP - KNEE
    path = [
        (-HALF, BOTTOM),
        (HALF, BOTTOM),
        (HALF, KNEE),
        (HALF - slope, TOP),
        (slope - HALF, TOP),
        (-HALF, KNEE),
    ]
    stock = section(path, NOSE, TAIL - NOSE)
    vol = ((TOP - BOTTOM) * 2 * HALF - slope**2) * (TAIL - NOSE)
    vol -= FORK * (THROAT - NOSE) * (TOP - BOTTOM)
    # Vertical flats resist torque. The side nut gets a peaked ceiling; the
    # draw nut enters from above through the open centre between the ways.
    a = AF / 2
    h = a / math.sqrt(3)
    cradle = [(-a, -h), (0, -2 * h), (a, -h)]
    pin = [*cradle, (a, h), (0, h + a), (-a, h)]
    draw = [*cradle, (a, TOP + 1), (-a, TOP + 1)]
    cuts = [
        box(-FORK / 2, FORK / 2, NOSE - 1, THROAT, BOTTOM - 1, TOP + 1),
        roof(-HALF - 1, 0, 0, CLEAR, 2 * HALF + 2),
        roof(PIN_SEAT, 0, 0, HEAD_HOLE, HALF - PIN_SEAT + 1),
        polygon(-HALF - 1, 0, 0, pin, HALF + PIN_NUT + 1),
        roof(0, THROAT - 1, 0, CLEAR, TAIL - THROAT + 2, True),
        section(draw, DRAW_SEAT - POCKET, POCKET),
    ]
    vol -= roof_area(CLEAR) * (PIN_SEAT - PIN_NUT - FORK + TAIL - THROAT - POCKET)
    vol -= roof_area(HEAD_HOLE) * (HALF - PIN_SEAT)
    vol -= (5 * a * h + a * a) * (HALF + PIN_NUT) + (2 * TOP + 3 * h) * a * POCKET
    result, delta = bed_relief(stock.cut(tuple(cuts)).removeSplitter(), BOTTOM, HALF)
    return (
        move(result, V(0, CENTRE, 0)),
        (2 * HALF, TAIL - NOSE, TOP - BOTTOM),
        vol - delta,
    )


def ring(x, y, z, od, thickness, along_y=False, bore=RING_ID):
    outer = circle(x, y, z, od, thickness, along_y)
    return outer.cut(circle(x, y, z, bore, thickness, along_y))


def hexagon(x, y, z, af, length, along_y=False):
    a = af / 2
    h = a / math.sqrt(3)
    path = [(0, -2 * h), (a, -h), (a, h), (0, 2 * h), (-a, h), (-a, -h)]
    return polygon(x, y, z, path, length, along_y)


def nut(x, y, along_y=False):
    return hexagon(x, y, 0, HEX, NUT_H, along_y).cut(
        circle(x, y, 0, M5, NUT_H, along_y)
    )


def screw(x, y, z, length, along_y=False, reverse=False):
    # Anchor at the underside of the head. Positive end head unless reversed.
    def at(t):
        return (x, y + t, z) if along_y else (x + t, y, z)

    stem = circle(*at(0 if reverse else -length), M5, length, along_y)
    head = circle(*at(-HEAD_H if reverse else 0), HEAD, HEAD_H, along_y)
    tool = hexagon(*at(-HEAD_H if reverse else HEAD_H / 2), SOCKET, HEAD_H / 2, along_y)
    return stem.fuse(head).cut(tool)


def hardware():
    fixed = {
        "DrawScrew": screw(0, REAR + DRAW_W, 0, DRAW_L, True),
        "ThrustWasher": ring(0, REAR, 0, RING_OD, DRAW_W, True),
    }
    for i, y in enumerate(FIX_Y, 1):
        profile = [
            (BEARING, -WING),
            (TAPER, -WING),
            (DEPTH, -TIP),
            (DEPTH, TIP),
            (TAPER, WING),
            (BEARING, WING),
        ]
        blank = section(
            [(BACK + x, SLOT_Z + z) for x, z in profile], y - T_LEN / 2, T_LEN
        )
        fixed[f"Tnut{i}"] = blank.cut(circle(BACK, y, SLOT_Z, M5, DEPTH + 1))
        fixed[f"MountWasher{i}"] = ring(-OUTER - FIX_W, y, SLOT_Z, RING_OD, FIX_W)
        fixed[f"MountScrew{i}"] = screw(-OUTER - FIX_W, y, SLOT_Z, FIX_L, reverse=True)
    # Tooth-root and belt-tip cylinders meet; not a manufacturing tooth profile.
    spool = circle(-TRACK / 2, CENTRE, 0, 2 * ROOT, TRACK)
    flange_t = (PULLEY - TRACK) / 2
    spool = spool.fuse(
        tuple(circle(x, CENTRE, 0, FLANGE, flange_t) for x in (-PULLEY / 2, TRACK / 2))
    )
    moving = {
        "GT20": spool.cut(circle(-FORK / 2, CENTRE, 0, M5, FORK)),
        "Axle": screw(PIN_SEAT, CENTRE, 0, PIN_L),
        "AxleNut": nut(PIN_NUT - NUT_H, CENTRE),
        "DrawNut": nut(0, CENTRE + DRAW_SEAT - NUT_H, True),
    }
    for side, sign in (("Back", -1), ("Front", 1)):
        x = sign * PULLEY / 2
        moving[side + "Shim"] = ring(min(x, x + sign * SHIM), CENTRE, 0, SHIM_OD, SHIM)
        if TRIM > 0:
            x += sign * SHIM
            moving[side + "Trim"] = ring(
                min(x, x + sign * TRIM), CENTRE, 0, SHIM_OD, TRIM
            )
    return fixed, moving


def references():
    """Use v2's AP242 resolver and its fitted (not print-stock) saddle solids."""
    wanted = {"id13", "id16", "id17", "id18"}
    nx = {}
    for uid, _, shape in REF["NX"]():
        if uid in wanted:
            nx["NX_" + uid] = shape
            wanted.remove(uid)
        if not wanted:
            break
    assert not wanted
    boom, rail = nx["NX_id18"].BoundBox, nx["NX_id13"].BoundBox
    assert abs(boom.XMin - X - BACK) < TOL and abs(boom.Center.z - Z - SLOT_Z) < TOL
    assert abs(boom.YMax - END) < TOL and abs(rail.YMax - END) < TOL
    shaft = max(nx["NX_id17"].Solids, key=lambda p: p.BoundBox.XLength).BoundBox
    assert (
        abs(shaft.Center.z - Z) < TOL and abs(shaft.Center.y - END - STRAND_START) < TOL
    )
    assert shaft.XMin < X - FORK / 2 and X + FORK / 2 < shaft.XMax
    doc = App.openDocument(str(V2 / "X_Carriage.FCStd"))
    at_limit = rail.YMax - REF["BLOCK"] / 2
    placement = V(0, at_limit, doc.Replacement.Placement.Base.z)
    carriage = {
        o.Name: move(o.Shape, placement)
        for o in doc.Objects
        if o.TypeId == "Part::Feature" and not o.Name.startswith("NX_")
    }
    App.closeDocument(doc.Name)
    assert (
        len(carriage) == 69 and abs(carriage["MGN12H_Gauge"].BoundBox.YMax - END) < TOL
    )
    print(
        "V2",
        at_limit,
        "rack root",
        placement.z + REF["LAND"],
        "upper pitch line",
        Z + PITCH_R,
        flush=True,
    )
    return nx, carriage


def validate(name, shape, dims=None, volume=None):
    assert not shape.isNull() and shape.isValid() and len(shape.Solids) == 1, name
    shape.check(True)
    b = shape.BoundBox
    size = b.XLength, b.YLength, b.ZLength
    assert min(size) > 0 and 0 < shape.Volume <= math.prod(size) + TOL, name
    if dims is not None and volume is not None:
        assert max(abs(a - b) for a, b in zip(dims, size)) < TOL, (name, size, dims)
        assert abs(shape.Volume - volume) < TOL, (name, shape.Volume, volume)
        print("VALID", name, size, round(shape.Volume, 6), flush=True)


def export(doc, models):
    for name, (shape, dims, volume) in models.items():
        obj = doc.addObject("Part::Feature", "Export" + name)
        obj.Shape = move(shape, DATUM)
        doc.recompute()
        path = str(OUT / (name + ".step"))
        Part.export([obj], path)
        doc.removeObject(obj.Name)
        check = Part.read(path)
        validate(name + " STEP", check, dims, volume)
        assert (check.BoundBox.Center - shape.BoundBox.Center - DATUM).Length < TOL
        b = shape.BoundBox
        bed = move(shape, V(-b.XMin, -b.YMin, -b.ZMin))
        mesh = MeshPart.meshFromShape(
            Shape=bed, LinearDeflection=0.05, AngularDeflection=0.1, Relative=False
        )
        path = str(OUT / (name + ".stl"))
        mesh.write(path)
        readback = Mesh.Mesh(path)
        assert readback.isSolid() and readback.countComponents() == 1, name
        assert math.isclose(readback.Volume, volume, rel_tol=0.001), name
        b = readback.BoundBox
        assert abs(b.ZMin) < TOL
        assert (
            max(abs(a - b) for a, b in zip(dims, (b.XLength, b.YLength, b.ZLength)))
            < TOL
        )
        worst = min(
            f.Normal.z for f in readback.Facets if max(p[2] for p in f.Points) > TOL
        )
        assert worst >= -math.cos(math.radians(44.95)), (name, worst)
        print(
            "STL",
            name,
            readback.CountFacets,
            readback.Volume,
            b.ZMin,
            "steepest",
            math.degrees(math.asin(-worst)),
            flush=True,
        )


def assembly(doc, fixed, moving, nx, carriage):
    params = doc.addObject("App::VarSet", "Setup")
    params.addProperty(
        "App::PropertyFloatConstraint",
        "Tension",
        "Setup in mm",
        "Idler offset in mm; positive takes up slack",
    )
    params.Tension = (0.0, -STROKE / 2, STROKE / 2, 0.1)
    slide = doc.addObject("App::Part", "TakeUp")
    slide.setExpression("Placement.Base.y", "Setup.Tension * 1 mm")
    base = doc.addObject("App::Part", "Mount")
    context = doc.addObject("App::Part", "NXBoom")
    saddle = doc.addObject("App::Part", "CarriageAtLimit")
    for group, items, offset in (
        (base, fixed, DATUM),
        (slide, moving, DATUM),
        (context, nx, V()),
        (saddle, carriage, V()),
    ):
        for name, shape in items.items():
            group.newObject("Part::Feature", name).Shape = move(shape, offset)
    gauges = doc.addObject("App::Part", "StraightWitnesses")
    for name, height in (("TopRun", ROOT), ("BottomRun", -BACK_R)):
        strand = gauges.newObject("Part::Box", name)
        strand.Length, strand.Height = WIDTH, BACK_R - ROOT
        strand.Placement = App.Placement(
            DATUM + V(-WIDTH / 2, STRAND_START, height), App.Rotation()
        )
        strand.setExpression(
            "Width", f"({CENTRE - STRAND_START} + Setup.Tension) * 1 mm"
        )
    wrap = ring(-WIDTH / 2, CENTRE, 0, 2 * BACK_R, WIDTH, bore=2 * ROOT)
    wrap = wrap.common(box(-WIDTH, WIDTH, CENTRE, CENTRE + FLANGE, -FLANGE, FLANGE))
    slide.newObject("Part::Feature", "Wrap").Shape = move(wrap, DATUM)
    doc.recompute()
    assert all("Invalid" not in obj.State for obj in doc.Objects)
    return slide, base, gauges


def interference(items, refs):
    # Reject disjoint AABBs; boundaries (including coincident planes) still go to BOP.
    tests, exact, peak = 0, 0, 0.0

    def check(name, a, other, b):
        nonlocal tests, exact, peak
        tests += 1
        if a.BoundBox.intersect(b.BoundBox):
            exact += 1
            volume = abs(a.common(b).Volume)
            assert volume < TOL, (name, other, volume)
            peak = max(volume, peak)

    for (name, a), (other, b) in combinations(items.items(), 2):
        check(name, a, other, b)
    for name, a in items.items():
        for other, b in refs.items():
            check(name, a, other, b)
    return tests, exact, peak


def design_rules():
    first, last = CENTRE - STROKE / 2, CENTRE + STROKE / 2
    end = REAR + DRAW_W - DRAW_L
    assert STROKE >= 10 and PLAY == 0.25 and TRIM >= 0
    assert first + DRAW_SEAT - NUT_H > end >= last + THROAT
    assert last + TAIL < WALL and first + TAIL - GUIDE > STROKE
    assert HALF - PIN_SEAT >= HEAD_H and -HALF < PIN_SEAT - PIN_L < PIN_NUT - NUT_H
    assert BACK + DEPTH >= -OUTER - FIX_W + FIX_L >= BACK + BEARING + 3
    assert FORK == PULLEY + 2 * (SHIM + TRIM) and THROAT > FLANGE / 2 and TRACK > WIDTH
    assert SLOPE_Z + CLEAR_X - LIP < RIDGE and HALF - (TOP - KNEE) > LIP
    structural = {
        "axle head land": PIN_SEAT - FORK / 2,
        "axle nut land": -PIN_NUT - FORK / 2,
        "head edge": -NOSE - HEAD_HOLE / 2,
        "nut edge": -NOSE - AF / 2,
        "head roof": (KNEE - HEAD_HOLE / math.sqrt(2)) / math.sqrt(2),
        "nut roof": (KNEE - AF / 2 * (1 + 1 / math.sqrt(3))) / math.sqrt(2),
        "draw cheek": HALF - (TOP - KNEE) - AF / 2,
        "draw heel": TAIL - DRAW_SEAT,
        "draw floor": -BOTTOM - AF / math.sqrt(3),
        "wall": REAR - WALL,
        "shoe": OUTER + BACK,
        "mount edge": min(-max(FIX_Y), LAP + min(FIX_Y)) - CLEAR / 2,
        "ways": OUTER - CLEAR_X,
        "base": FLOOR - BED,
    }
    assert min(structural.values()) >= 3, structural
    print("WALLS", structural, flush=True)


def audit(doc, slide, base, gauges, nx, carriage):
    fixed = {o.Name: o.Shape for o in base.Group}
    for obj in [*slide.Group, *base.Group, *gauges.Group]:
        validate(obj.Name, obj.Shape)
    # Check the detached loading bay before the end screw is inserted.
    load = STOP + 1 - NOSE
    assert load + TAIL < GUIDE and load + NOSE > STOP
    loaded = {
        o.Name: move(o.Shape, V(0, load - CENTRE, 0))
        for o in slide.Group
        if o.Name != "Wrap"
    }
    print(
        "LOAD",
        load,
        interference(loaded, {"IdlerBody": fixed["IdlerBody"]}),
        flush=True,
    )
    neighbours = [
        nx["NX_id13"],
        carriage["MGN12H_Gauge"],
        carriage["Rack"],
        carriage["Carriage"],
    ]
    gaps = [fixed["IdlerBody"].distToShape(s)[0] for s in neighbours]
    assert min(gaps) > 2.5, gaps
    print("GAPS rail / H / rack / saddle", gaps, flush=True)
    for travel in (-STROKE / 2, 0.0, STROKE / 2):
        doc.Setup.Tension = travel
        doc.recompute()
        assert all("Invalid" not in o.State for o in doc.Objects)
        moving = {o.Name: move(o.Shape, slide.Placement.Base) for o in slide.Group}
        strands = {o.Name: o.Shape for o in gauges.Group}
        items = fixed | moving | strands
        y = END + CENTRE + travel
        assert (moving["GT20"].BoundBox.Center - V(X, y, Z)).Length < TOL
        assert all(abs(s.BoundBox.YMax - y) < TOL for s in strands.values())
        assert (
            fixed["DrawScrew"].BoundBox.Center.sub(V(X, 0, Z)).cross(V(0, 1, 0))
        ).Length < TOL
        gap = fixed["IdlerBody"].distToShape(moving["IdlerSlider"])[0]
        assert abs(gap - PLAY) < TOL
        print(
            "STROKE",
            travel,
            "centre",
            y,
            "gap",
            gap,
            "pairs/exact/peak",
            interference(items, nx | carriage),
            flush=True,
        )
    doc.Setup.Tension = 0
    doc.recompute()


def build():
    design_rules()
    models = {"IdlerBody": body(), "IdlerSlider": slider()}
    fixed, moving = hardware()
    fixed["IdlerBody"], moving["IdlerSlider"] = (m[0] for m in models.values())
    doc = App.newDocument("X_Idler")
    for name, model in models.items():
        validate(name, *model)
    export(doc, models)
    nx, carriage = references()
    slide, base, gauges = assembly(doc, fixed, moving, nx, carriage)
    audit(doc, slide, base, gauges, nx, carriage)
    doc.saveAs(str(OUT / "X_Idler.FCStd"))
    print("SAVED X_Idler", flush=True)


if __name__ == "__main__":
    build()
