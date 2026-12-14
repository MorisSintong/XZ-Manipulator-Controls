"""FreeCAD headless build. NX coordinates in mm; the STL alone is turned over."""

import math
import runpy
from importlib import import_module
from itertools import combinations, product
from pathlib import Path

App = import_module('FreeCAD')
Part = import_module('Part')
Mesh = import_module('Mesh')
MeshPart = import_module('MeshPart')
V = App.Vector
OUT = Path(__file__).resolve().parent
NAME = 'Z_StepperMount'
LIMIT = runpy.run_path(str(OUT.parent / 'Z_Limit' / 'z_limit.py'))

# NX id11 / id23: seat, not the top of the original sheet.
AXIS, SEAT, PITCH = 61.0, -90.564, 31.0
DECK, PILOT, ROOT_RELIEF, M3 = 8.0, 22.3, 0.70, 3.6
TOP = SEAT + DECK
BACK, THROAT, NOSE = -16.0, AXIS - 23.5, AXIS + 24.0
POST, OUTER, MOTOR_GAP = 20.0, 34.0, 22.5
COLUMN_END, COLUMN_TOP = -300.0, 150.0
SLOT, LIP, KEY_W, KEY_D, KEY_BEVEL = 8.30, 14.4, 7.8, 3.4, 0.6
SIDE_Z = (-96.0, -188.0)
NUT_W, NUT_H, NUT_T = 13.0, 15.0, 5.0
KEY_MARGIN = NUT_H / 2 + 3.5
FOOT, HEEL, V_START = SIDE_Z[1] - 13, 29.0, -151.0
KNEE_X, KNEE_Z, TOE_Z = 33.0, -144.0, SEAT - 7.0
ROOF = 1.10  # rise/run of all printed ceilings
M5, M5_WASHER, M5_LENGTH, HEEL_LENGTH = 5.6, 1.0, 25.0, 20.0
M3_WASHER, M3_LENGTH = 0.5, 12.0
EDGE, CORNER, WALL = 0.35, 3.0, 3.5
MOTOR_HOLES = tuple(product((AXIS - PITCH / 2, AXIS + PITCH / 2), (-PITCH / 2, PITCH / 2)))
STATIONS = [(side, z) for side in (-1, 1) for z in SIDE_Z] + [(0, SIDE_Z[1])]
BORES = [(AXIS, 0, PILOT), *((x, y, M3) for x, y in MOTOR_HOLES)]


def prism(points, direction):
    boundary = Part.makePolygon([V(*p) for p in [*points, points[0]]])
    return Part.Face(boundary).extrude(V(*direction))


def box(x0, x1, y0, y1, z0, z1):
    return Part.makeBox(x1 - x0, y1 - y0, z1 - z0, V(x0, y0, z0))


def clock(shape, side):
    # Local +X points outwards at all five clamp stations.
    if side:
        shape.rotate(V(), V(0, 0, 1), 90 * side)
    return shape


def key():
    half, depth, bevel = KEY_W / 2, KEY_D, KEY_BEVEL
    hi, lo = SIDE_Z[0] - KEY_MARGIN, SIDE_Z[1] + KEY_MARGIN
    section = [(-half, 0), (half, 0), (half, depth - bevel), (half - bevel, depth),
               (bevel - half, depth), (-half, depth - bevel)]
    bar = prism([(x, POST - d, lo) for x, d in section], (0, 0, hi - lo))
    ramp = [(0, hi), (depth, hi - ROOF * depth), (depth, lo + ROOF * depth), (0, lo)]
    return bar.common(prism([(-half - 1, POST - d, z) for d, z in ramp], (KEY_W + 2, 0, 0)))


def cheek():
    profile = [(BACK, TOP), (NOSE, TOP), (NOSE, TOE_Z), (KNEE_X, KNEE_Z),
               (HEEL, V_START), (HEEL, FOOT), (BACK, FOOT)]
    plate = prism([(x, POST, z) for x, z in profile], (0, OUTER - POST, 0))
    # Keep full section at both tower seats; relieve the motor side below the deck.
    clear = box(HEEL + 1, NOSE + 1, POST - 1, MOTOR_GAP, FOOT - 1, SEAT)
    return plate.cut(clear).fuse(key())


def bolt_cut(side, z):
    # Circular bearing arc, two planes tangent to the arc on its print-up (-Z) side.
    r, length = M5 / 2, OUTER - POST + 2
    h = r / math.hypot(1, ROOF)
    x = POST - 1
    drill = Part.makeCylinder(r, length, V(x, 0, z), V(1, 0, 0))
    crown = prism([(x, -h * ROOF, z - h), (x, 0, z - r * math.hypot(1, ROOF)),
                   (x, h * ROOF, z - h)], (length, 0, 0))
    return clock(drill.fuse(crown), side)


def mount():
    side = cheek()
    deck = box(THROAT, NOSE, -POST, POST, SEAT, TOP)
    # The fifth station is a compression stop below the rail. Its inverted V grows
    # inwards from the two cheeks; no flat bridge across the 40 mm opening.
    roof = [(POST, FOOT), (POST, V_START), (0, V_START - POST * ROOF),
            (-POST, V_START), (-POST, FOOT)]
    heel = prism([(POST, y, z) for y, z in roof], (HEEL - POST, 0, 0))
    body = side.fuse((side.mirror(V(), V(0, 1, 0)), deck, heel)).removeSplitter()
    holes = [bolt_cut(s, z) for s, z in STATIONS]
    for x, y, d in BORES:
        holes.append(Part.makeCylinder(d / 2, DECK + 2, V(x, y, SEAT - 1)))
    body = body.cut(tuple(holes)).removeSplitter()
    # Ease the front and rear print corners, then the pilot root and first layer.
    corners = [e for e in body.Edges if e.BoundBox.ZLength > DECK and
               e.BoundBox.XLength + e.BoundBox.YLength < 1e-5 and
               abs(abs(e.CenterOfMass.y) - OUTER) < 1e-5 and
               min(abs(e.CenterOfMass.x - x) for x in (BACK, NOSE)) < 1e-5]
    assert len(corners) == 4
    body = body.makeChamfer(CORNER, corners)
    root = [e for e in body.Edges if abs(e.CenterOfMass.z - SEAT) < 1e-5 and
            abs(e.Length - math.pi * PILOT) < 1e-5]
    assert len(root) == 1
    body = body.makeChamfer(ROOT_RELIEF, root)
    # Inset the actual perimeter rather than relying on OCCT's arbitrary first
    # face for unequal chamfer legs. Leave angular margin even on STL chords.
    perimeter, = [f.OuterWire for f in body.Faces if abs(f.BoundBox.ZMin - TOP) < 1e-5]
    inset = perimeter.makeOffset2D(-EDGE, 2)
    perimeter.translate(V(0, 0, -EDGE * ROOF))
    draft = Part.makeLoft([perimeter, inset], True, True)
    skin = box(BACK - 1, NOSE + 1, -OUTER - 1, OUTER + 1, TOP - EDGE * ROOF, TOP + 1)
    entries = [Part.makeCone(d / 2, d / 2 + EDGE, EDGE * ROOF, V(x, y, TOP - EDGE * ROOF))
               for x, y, d in BORES]
    return body.cut((skin.cut(draft), *entries)).removeSplitter()


def hardware():
    """Nominal shanks, flat washers and sliding T-nuts; no cosmetic threads."""
    parts = {}
    for i, (side, z) in enumerate(STATIONS):
        seat, length = (OUTER, M5_LENGTH) if side else (HEEL, HEEL_LENGTH)
        head = seat + M5_WASHER
        assert LIP - NUT_T <= head - length <= LIP - 4
        axis = V(1, 0, 0)
        bore = Part.makeCylinder(2.65, head, V(0, 0, z), axis)
        nut = box(LIP - NUT_T, LIP, -NUT_W / 2, NUT_W / 2, z - NUT_H / 2, z + NUT_H / 2)
        washer = Part.makeCylinder(5, M5_WASHER, V(seat, 0, z), axis)
        screw = Part.makeCylinder(2.5, length, V(head - length, 0, z), axis).fuse(
            Part.makeCylinder(4.25, 5, V(head, 0, z), axis))
        socket = [(head + 2, 4 / math.sqrt(3) * math.cos(a * math.pi / 3),
                   z + 4 / math.sqrt(3) * math.sin(a * math.pi / 3)) for a in range(6)]
        parts[f'Nut{i}'] = clock(nut.cut(bore), side)
        parts[f'Ring{i}'] = clock(washer.cut(bore), side)
        parts[f'Clamp{i}'] = clock(screw.cut(prism(socket, (4, 0, 0))), side)
    for i, (x, y) in enumerate(MOTOR_HOLES):
        base = V(x, y, TOP)
        head = TOP + M3_WASHER
        parts[f'Flat{i}'] = Part.makeCylinder(3.5, M3_WASHER, base).cut(Part.makeCylinder(1.6, 1, base))
        screw = Part.makeCylinder(1.5, M3_LENGTH, V(x, y, head - M3_LENGTH)).fuse(
            Part.makeCylinder(2.75, 3, V(x, y, head)))
        socket = [(x + 2.5 / math.sqrt(3) * math.cos(a * math.pi / 3),
                   y + 2.5 / math.sqrt(3) * math.sin(a * math.pi / 3), head + 1.5) for a in range(6)]
        parts[f'MotorBolt{i}'] = screw.cut(prism(socket, (0, 0, 2)))
    return parts


def references():
    ids = {'id0': 'Magnet', 'id1': 'Housing', 'id2': 'AS5600', 'id21': 'Coupling',
           'id23': 'Motor', 'id24': 'Screw', 'id26': 'Carriage', 'id29': 'Rail', 'id30': 'Tower'}
    refs = {ids[uid]: s for uid, _, s in LIMIT['nx_parts']() if uid in ids}
    post = refs['Tower']
    end, = [f for f in post.Faces if abs(f.BoundBox.ZMax - post.BoundBox.ZMin) < 1e-5]
    refs['Tower'] = end.extrude(V(0, 0, COLUMN_TOP - COLUMN_END))
    refs['Tower'].translate(V(0, 0, COLUMN_END - end.BoundBox.ZMin))
    column = refs['Tower']
    assert column.isValid() and len(column.Solids) == 1
    assert math.isclose(column.Volume, end.Area * (COLUMN_TOP - COLUMN_END), abs_tol=1e-4)
    assert abs(column.BoundBox.ZMin - COLUMN_END) < 1e-5 and abs(column.BoundBox.ZMax - COLUMN_TOP) < 1e-5
    refs['Carriage'].translate(V(0, 0, LIMIT['TRAVEL_Z'][0]))
    tools, fasteners = LIMIT['station_parts']()
    holder = LIMIT['holder_stock']().cut(tuple(tools.values()))
    station = Part.makeCompound([holder, *fasteners.values(), *LIMIT['sensor_parts']().values()])
    station.translate(V(0, 0, LIMIT['SLOT_RANGE'][0]))
    refs['Limit'] = station
    return refs


def validate(label, shape):
    assert not shape.isNull() and shape.isValid() and len(shape.Solids) == 1, label
    shape.check(True)
    b = shape.BoundBox
    bounds = (b.XMin, b.XMax, b.YMin, b.YMax, b.ZMin, b.ZMax)
    expected = (BACK, NOSE, -OUTER, OUTER, FOOT, TOP)
    assert all(abs(a - e) < 0.001 for a, e in zip(bounds, expected)), bounds
    # Two trapezoidal webs + central deck and V-stop, before holes and edge breaks.
    area = ((NOSE - BACK) * (TOP - TOE_Z) + ((NOSE + KNEE_X) / 2 - BACK) * (TOE_Z - KNEE_Z)
            + ((KNEE_X + HEEL) / 2 - BACK) * (KNEE_Z - V_START) + (HEEL - BACK) * (V_START - FOOT))
    relieved = area - (HEEL + 1 - BACK) * (TOP - FOOT) - (NOSE - HEEL - 1) * DECK
    relieved += (V_START - FOOT) + (KNEE_Z - V_START) / (2 * (KNEE_X - HEEL))
    gross = 2 * (area * (OUTER - POST) - relieved * (MOTOR_GAP - POST))
    gross += 2 * POST * ((NOSE - THROAT) * DECK + (HEEL - POST) * (V_START - FOOT - POST * ROOF / 2))
    gross += 2 * KEY_W * KEY_D * (SIDE_Z[0] - SIDE_Z[1] - 2 * KEY_MARGIN)
    assert 0.95 * gross < shape.Volume < gross
    cylinders = [f.Surface for f in shape.Faces if isinstance(f.Surface, Part.Cylinder)]
    for x, y, d in BORES:
        assert any(abs(c.Axis.z) > 0.99999 and abs(c.Radius * 2 - d) < 1e-5 and
                   math.hypot(c.Center.x - x, c.Center.y - y) < 1e-5 for c in cylinders)
    print(f'CHECK {label}: valid, one solid, {b}, V={shape.Volume:.6f}, gross={gross:.3f}', flush=True)


def clear(label, a, b):
    volume = abs(a.common(b).Volume) if a.BoundBox.intersect(b.BoundBox) else 0.0
    assert volume <= 0.001, (label, volume)
    return volume


def verify(body, refs, bolts):
    assert DECK >= 8 and OUTER - MOTOR_GAP >= WALL and (SLOT - KEY_W) / 2 >= 0.2
    assert min(THROAT - 35, MOTOR_GAP - 21.2, 36 - HEEL, -147 - V_START) > 1
    assert min(TOP - SIDE_Z[0], SIDE_Z[1] - FOOT, V_START - POST * ROOF - SIDE_Z[1]) - M5 / 2 * math.hypot(1, ROOF) >= WALL
    for x, y in MOTOR_HOLES:
        ligament = min(x - THROAT, NOSE - x, OUTER - abs(y), math.hypot(x - AXIS, y) - PILOT / 2 - ROOT_RELIEF)
        assert ligament - M3 / 2 - EDGE >= WALL
        clear('M3 driver', Part.makeCylinder(3.5, 50, V(x, y, TOP)), body)
    for x, z in [(55.9, -80.382), (66.1, -60.774)]:
        driver = Part.makeCylinder(1.5, 60, V(x, -60, z), V(0, 1, 0))
        clear('coupler driver', driver, Part.makeCompound([body, *bolts.values()]))
    for name, ref in refs.items():
        volume = clear(name, body, ref)
        print(f'CHECK {name}: {volume:.6f} mm3; {ref.BoundBox}', flush=True)
    assert refs['Limit'].BoundBox.ZMin > TOP
    for a, b in combinations(bolts, 2):
        clear((a, b), bolts[a], bolts[b])
    for name, item in bolts.items():
        for other in (body, refs['Tower'], refs['Limit'], refs['Coupling']):
            clear(name, item, other)
    # Conservative swept solids, including vertical extraction below the encoder.
    b = refs['Carriage'].BoundBox
    travel = LIMIT['TRAVEL_Z']
    sweep = box(24.7, 48, -17, 17, b.ZMin, b.ZMax + travel[1] - travel[0])
    removal = box(36, 86, -29.5, 29.5, COLUMN_END, -147)
    installed = Part.makeCompound([body, *bolts.values()])
    for label, tool in [('carriage sweep', sweep), ('housing removal', removal)]:
        clear(label, installed, tool)
        print(f'CHECK {label}: gap {installed.distToShape(tool)[0]:.6f} mm', flush=True)


def print_mesh(body):
    part = body.copy()
    part.rotate(V(), V(1, 0, 0), 180)
    part.translate(V(-BACK, OUTER, TOP))
    mesh = MeshPart.meshFromShape(Shape=part, LinearDeflection=0.05, AngularDeflection=0.1, Relative=False)
    path = str(OUT / (NAME + '.stl'))
    mesh.write(path)
    loaded = Mesh.Mesh(path)
    assert loaded.isSolid() and loaded.countComponents() == 1
    assert math.isclose(loaded.Volume, body.Volume, rel_tol=0.001)
    b = loaded.BoundBox
    assert max(abs(b.XMin), abs(b.YMin), abs(b.ZMin)) < 1e-4
    assert max(abs(b.XMax - NOSE + BACK), abs(b.YMax - 2 * OUTER), abs(b.ZMax - TOP + FOOT)) < 1e-4
    angles = [math.degrees(math.asin(-f.Normal.z)) for f in loaded.Facets
              if f.Normal.z < 0 and max(p[2] for p in f.Points) > 1e-4]
    bad = sum(a > 45 for a in angles)
    print(f'CHECK STL: {b}, V={loaded.Volume:.6f}, triangles={loaded.CountFacets},',
          f'max overhang={max(angles):.6f}, violations={bad}', flush=True)
    assert not bad


def build():
    doc = App.newDocument(NAME)
    obj = doc.addObject('Part::Feature', 'Saddle')
    obj.Label = 'Z motor saddle | LE-8-4040W'
    obj.Shape = mount()
    doc.recompute()
    validate('Saddle', obj.Shape)
    path = str(OUT / (NAME + '.step'))
    Part.export([obj], path)
    readback = Part.read(path)
    validate('STEP', readback)
    assert math.isclose(obj.Shape.Volume, readback.Volume, abs_tol=0.001)
    print_mesh(obj.Shape)
    verify(obj.Shape, references(), hardware())
    doc.saveAs(str(OUT / (NAME + '.FCStd')))
    print('CHECK complete', flush=True)


if __name__ == '__main__':
    build()
