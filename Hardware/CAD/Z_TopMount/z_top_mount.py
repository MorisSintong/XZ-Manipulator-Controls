"""Run with FreeCADCmd. All dimensions are mm, in FullAsm coordinates until STL export."""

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
NAME = 'Z_TopMount'
LIMIT = runpy.run_path(str(OUT.parent / 'Z_Limit' / 'z_limit.py'))

BASE, COLUMN_FOOT, AXIS = 150.0, -300.0, 61.0
PAD, NOSE, DECK = 23.5, AXIS + 16.0, BASE + 18.4
HEEL_CUT, NOSE_CUT, EDGE, SLOPE = 5.0, 8.0, 0.32, 1.1
RAIL_START, RAIL_END, RAIL_HALF, SPRING = 18.5, 36.5, 9.0, 154.4
APEX = SPRING + RAIL_HALF * SLOPE
RIB_START, RIB_KNEE, RIB_HALF, RIB_Y, RIB_END_Y, RAMP = -12.0, 23.0, 2.4, 5.5, 12.0, 14.0
BOSS_X, BOSS_Y, BOSS_CUT = 15.0, 23.0, 8.0
SOCKET, BORE, OD, ID, WIDTH = 22.2, 12.0, 22.0, 8.0, 7.0
SEAT, DEPTH, PINCH = 173.9, 7.5, 0.1
TOP, CONTACT = SEAT + DEPTH, SEAT + WIDTH
LIP_ID, LIP_OD, RACE_ID, RELIEF = 17.0, 21.6, 19.6, 0.4
CAP_X, CAP_Y, CAP_CUT, CAP_T = 14.0, 22.5, 8.0, 5.0
CAP_BASE = TOP + PINCH  # Unflexed cap touching the ring; take-up at ears, not a solid clash.
CAP_TOP = CAP_BASE + CAP_T
M6, M6_AF, M6_LENGTH, M6_WASH, LAND = 6.5, 5.0, 30.0, 1.6, 13.0
M3, M3_AF, M3_LENGTH, M3_WASH, EAR = 3.5, 2.5, 20.0, 0.5, 17.5
NUT_AF, TRAP_AF, NUT_T, NUT_Z, TRAP_SLOPE = 5.5, 5.9, 2.4, 170.4, 1.2
POST_HOLES = tuple(product((-15.0, 15.0), repeat=2))
EARS = ((AXIS, -EAR), (AXIS, EAR))
BODY, CAP = 'ZTopBody', 'ZTopCap'


def cyl(x, y, d, z0, z1):
    return Part.makeCylinder(d / 2, z1 - z0, V(x, y, z0))


def ring(x, y, outer, inner, z0, z1):
    return cyl(x, y, outer, z0, z1).cut(cyl(x, y, inner, z0 - 1, z1 + 1))


def wire(points):
    return Part.makePolygon([V(*p) for p in [*points, points[0]]])


def prism(points, direction):
    return Part.Face(wire(points)).extrude(V(*direction))


def plan(left, right, half, a, b):
    return [(left, a - half), (left + a, -half), (right - b, -half), (right, b - half),
            (right, half - b), (right - b, half), (left + a, half), (left, half - a)]


def pad(points, z0, z1):
    return prism([(x, y, z0) for x, y in points], (0, 0, z1 - z0))


def hex_wire(x, y, af, z):
    r = af / math.sqrt(3)
    return wire([(x + r * math.cos(i * math.pi / 3), y + r * math.sin(i * math.pi / 3), z)
                 for i in range(6)])


def nut_trap(x, y):
    # Ruled shoulder closes into the drill. Flat nut contacts the six sides at NUT_Z.
    def level(af):
        return NUT_Z + (NUT_AF - af) * TRAP_SLOPE / 2

    # Continue through the body with the same hex section, 3.5 across flats.
    stations = [(TRAP_AF, BASE - 1), (TRAP_AF, level(TRAP_AF)), (M3, level(M3)), (M3, TOP + 1)]
    return Part.makeLoft([hex_wire(x, y, af, z) for af, z in stations], True, True)


def rib():
    # Parallel clear passage between both M6 rows, splaying to the cartridge walls.
    path = [(RIB_START, RIB_Y), (RIB_KNEE, RIB_Y), (AXIS - BOSS_X, RIB_END_Y)]
    strip = [(x, y - RIB_HALF) for x, y in path] + [(x, y + RIB_HALF) for x, y in reversed(path)]
    web = pad(strip, DECK, TOP)
    ramp = [(RIB_START, DECK), (RIB_START + RAMP, TOP), (AXIS, TOP), (AXIS, DECK)]
    return web.common(prism([(x, 0, z) for x, z in ramp], (0, PAD, 0)))


def bed_edges(shape, points, bed, sign, holes):
    # Trim only the outer footprint and round drill mouths. Leave the nut guides straight.
    outline = wire([(x, y, bed + sign * SLOPE * EDGE) for x, y in points])
    inset = outline.makeOffset2D(-EDGE, 2)
    inset.translate(V(0, 0, -sign * SLOPE * EDGE))
    relief = Part.makeLoft([outline, inset], True, True)
    strip = Part.Face(outline).extrude(V(0, 0, -sign * (1 + SLOPE * EDGE)))
    entries = [Part.makeCone(d / 2 + EDGE, d / 2, SLOPE * EDGE, V(x, y, bed), V(0, 0, sign))
               for x, y, d in holes]
    return shape.cut((strip.cut(relief), *entries)).removeSplitter()


def body():
    outline = plan(-PAD, NOSE, PAD, HEEL_CUT, NOSE_CUT)
    boss = plan(AXIS - BOSS_X, AXIS + BOSS_X, BOSS_Y, BOSS_CUT, BOSS_CUT)
    spine = rib()
    stock = pad(outline, BASE, DECK).fuse((spine, spine.mirror(V(), V(0, 1, 0)),
                                          pad(boss, DECK, TOP))).removeSplitter()
    section = [(-RAIL_HALF, BASE - 1), (-RAIL_HALF, SPRING), (0, APEX),
               (RAIL_HALF, SPRING), (RAIL_HALF, BASE - 1)]
    vault = prism([(RAIL_START, y, z) for y, z in section], (RAIL_END - RAIL_START, 0, 0))
    holes = [(x, y, M6) for x, y in POST_HOLES] + [(AXIS, 0, BORE)]
    tools = [vault, cyl(AXIS, 0, SOCKET, SEAT, TOP + 1), cyl(AXIS, 0, RACE_ID, SEAT - RELIEF, SEAT + 1)]
    tools.extend(cyl(x, y, d, BASE - 1, TOP + 1) for x, y, d in holes)
    for x, y in EARS:
        tools.append(nut_trap(x, y))
    return bed_edges(stock.cut(tuple(tools)).removeSplitter(), outline, BASE, 1, holes)


def cap():
    outline = plan(AXIS - CAP_X, AXIS + CAP_X, CAP_Y, CAP_CUT, CAP_CUT)
    blank = pad(outline, CAP_BASE, CAP_TOP)
    lip = ring(AXIS, 0, LIP_OD, LIP_ID, CONTACT, CAP_BASE)
    lip = lip.cut(cyl(AXIS, 0, RACE_ID, CONTACT - 1, CONTACT + RELIEF))
    holes = [(AXIS, 0, BORE), *((x, y, M3) for x, y in EARS)]
    stock = blank.fuse(lip).cut(tuple(cyl(x, y, d, CONTACT - 1, CAP_TOP + 1) for x, y, d in holes))
    return bed_edges(stock, outline, CAP_TOP, -1, holes)


def hardware():
    parts = {}
    # Nominal race and shield envelopes, not an internal ball/raceway model.
    parts['OuterRace'] = ring(AXIS, 0, OD, RACE_ID, SEAT, CONTACT)
    parts['InnerRace'] = ring(AXIS, 0, BORE, ID, SEAT, CONTACT)
    parts['Shields'] = ring(AXIS, 0, RACE_ID, BORE, SEAT + 0.3, CONTACT - 0.3)
    for group, stations, z, washer, length, d, head, af in (
            ('Post', POST_HOLES, DECK, M6_WASH, M6_LENGTH, 6, 10, M6_AF),
            ('Cap', EARS, CAP_TOP, M3_WASH, M3_LENGTH, 3, 5.5, M3_AF)):
        for i, (x, y) in enumerate(stations):
            face = z + washer
            tip = face - length
            if group == 'Post':
                # Only the thread root occupies the untapped NX pilot. Separately check
                # full major diameter above the tapped face and actual thread engagement.
                shank = cyl(x, y, d, BASE, face).fuse(cyl(x, y, 4.8, tip, BASE))
                assert 9 <= BASE - tip <= 12
                parts[f'PostWasher{i}'] = ring(x, y, 12, 6.4, z, face)
            else:
                shank = cyl(x, y, d, tip, face)
                assert 0.5 <= NUT_Z - NUT_T - tip <= 2
                parts[f'CapWasher{i}'] = ring(x, y, 7, 3.2, z, face)
                nut = Part.Face(hex_wire(x, y, NUT_AF, NUT_Z)).extrude(V(0, 0, -NUT_T))
                parts[f'Nut{i}'] = nut.cut(cyl(x, y, d, tip - 1, NUT_Z + 1))
            recess = Part.Face(hex_wire(x, y, af, face + d / 2)).extrude(V(0, 0, d))
            parts[f'{group}Bolt{i}'] = shank.fuse(cyl(x, y, head, face, face + d)).cut(recess)
    return parts


def drills(shape, diameter):
    return {(round(c.Center.x, 6), round(c.Center.y, 6)) for f in shape.Faces
            if isinstance((c := f.Surface), Part.Cylinder) and abs(c.Axis.z) > 0.99999
            and abs(2 * c.Radius - diameter) < 1e-5}


def references():
    tags = {'id22': 'T8Nut', 'id24': 'Screw', 'id25': 'Gantry', 'id26': 'Carriage',
            'id27': 'OldBearing', 'id28': 'OldPlate', 'id29': 'Rail', 'id30': 'Tower'}
    refs = {tags[uid]: s for uid, _, s in LIMIT['nx_parts']() if uid in tags}
    plate, old = refs.pop('OldPlate'), refs.pop('OldBearing')
    assert set(POST_HOLES) == drills(plate, 5.9) and (60.95, 0) in drills(old, 8)
    assert abs(plate.BoundBox.ZMin - BASE) < 1e-5 and abs(plate.BoundBox.ZLength - 6) < 1e-5
    post = refs['Tower']
    pilots = drills(post, 5.9)
    print('CHECK actual NX pilots:', sorted(pilots), flush=True)
    assert len(pilots) == 4
    for centre in POST_HOLES:
        delta = min(math.dist(centre, p) for p in pilots)
        assert delta + 3 < M6 / 2 and delta + 6 < LAND / 2
    end, = [f for f in post.Faces if abs(f.BoundBox.ZMin - BASE) < 1e-5]
    tower = end.extrude(V(0, 0, COLUMN_FOOT - BASE))
    assert tower.isValid() and len(tower.Solids) == 1 and abs(tower.Volume - end.Area * (BASE - COLUMN_FOOT)) < 0.001
    refs['Tower'] = tower
    for name in ('Carriage', 'Gantry', 'T8Nut'):
        refs[name].translate(V(0, 0, LIMIT['TRAVEL_Z'][1]))
    shaft = refs['Screw'].optimalBoundingBox()
    assert abs(shaft.Center.x - AXIS) < 1e-5 and abs(shaft.Center.y) < 1e-5 and abs(shaft.XLength - ID) < 1e-5
    return refs


def expected(name):
    if name == BODY:
        return (-PAD, NOSE, -PAD, PAD, BASE, TOP)
    return (AXIS - CAP_X, AXIS + CAP_X, -CAP_Y, CAP_Y, CONTACT, CAP_TOP)


def volume_estimate(name):
    def area(d):
        return math.pi * d**2 / 4

    if name == CAP:
        gross = (4 * CAP_X * CAP_Y - 2 * CAP_CUT**2 - area(BORE) - 2 * area(M3)) * CAP_T
        return gross + (area(LIP_OD) - area(LIP_ID)) * (CAP_BASE - CONTACT) - (area(RACE_ID) - area(LIP_ID)) * RELIEF
    gross = ((NOSE + PAD) * 2 * PAD - HEEL_CUT**2 - NOSE_CUT**2 - 4 * area(M6)) * (DECK - BASE)
    gross += (4 * BOSS_X * BOSS_Y - 2 * BOSS_CUT**2) * (TOP - DECK)
    gross += 4 * RIB_HALF * (AXIS - BOSS_X - RIB_START - RAMP / 2) * (TOP - DECK)
    gross -= (RAIL_END - RAIL_START) * RAIL_HALF * (APEX + SPRING - 2 * BASE)
    gross -= area(BORE) * (SEAT - BASE - RELIEF) + area(RACE_ID) * RELIEF + area(SOCKET) * DEPTH
    return gross - 2 * (math.sqrt(3) / 2 * TRAP_AF**2 * (NUT_Z - BASE) + area(M3) * (TOP - NUT_Z))


def validate(name, shape, source):
    assert not shape.isNull() and shape.isValid() and len(shape.Solids) == 1, (name, source)
    shape.check(True)
    b = shape.BoundBox
    actual = (b.XMin, b.XMax, b.YMin, b.YMax, b.ZMin, b.ZMax)
    assert max(abs(a - e) for a, e in zip(actual, expected(name))) < 1e-4, actual
    assert math.isclose(shape.Volume, volume_estimate(name), rel_tol=0.003), (shape.Volume, volume_estimate(name))
    assert (AXIS, 0) in drills(shape, BORE)
    if name == BODY:
        assert set(POST_HOLES) == drills(shape, M6) and (AXIS, 0) in drills(shape, SOCKET)
        for x, y in EARS:
            interference('M3 pass gauge', shape, cyl(x, y, M3, BASE, TOP))
    else:
        assert set(EARS) == drills(shape, M3)
        assert (AXIS, 0) in drills(shape, RACE_ID) and (AXIS, 0) in drills(shape, LIP_OD)
    print(f'CHECK {source} {name}: valid, one solid, {b}, V={shape.Volume:.6f}', flush=True)


def interference(label, first, second):
    volume = abs(first.common(second).Volume) if first.BoundBox.intersect(second.BoundBox) else 0.0
    assert volume < 0.0000005, (label, volume)
    return volume


def verify(parts, refs):
    for key, item in parts.items():
        assert item.isValid() and len(item.Solids) == 1 and item.Volume > 0, key
    for a, b in combinations(parts, 2):
        interference((a, b), parts[a], parts[b])
    print(f'CHECK {math.comb(len(parts), 2)} installed part pairs: 0.000000 mm3', flush=True)
    for name, ref in refs.items():
        total = sum(interference((name, k), ref, s) for k, s in parts.items())
        print(f'CHECK {name}: {total:.6f} mm3; {ref.optimalBoundingBox()}', flush=True)
    b = refs['Rail'].BoundBox
    margins = (b.XMin - RAIL_START, RAIL_END - b.XMax, RAIL_HALF - max(abs(b.YMin), b.YMax), SPRING - b.ZMax)
    assert min(margins) >= 1 and DECK - APEX >= 4
    print('CHECK rail margins:', margins, flush=True)
    for name in ('Carriage', 'Gantry', 'T8Nut'):
        gap = BASE - refs[name].optimalBoundingBox().ZMax
        assert gap > 1
        print(f'CHECK {name} upper swept vertical gap >= {gap:.6f} mm', flush=True)
    for x, y in POST_HOLES:
        land = ring(x, y, LAND, M6, DECK - 0.5, DECK)
        assert abs(land.common(parts[BODY]).Volume - land.Volume) < 1e-5
        interference('washer and driver', cyl(x, y, LAND, DECK, TOP + 50), parts[BODY])
    for x, y in EARS:
        interference('cap driver', cyl(x, y, 7, CAP_TOP, CAP_TOP + 50), parts[CAP])
    assert min(EAR - TRAP_AF / 2 - SOCKET / 2, BOSS_Y - EAR - TRAP_AF / 2,
               BOSS_X - SOCKET / 2, RIB_HALF * 2, CAP_Y - EAR - M3 / 2) >= 1.6
    assert abs(WIDTH + (CAP_BASE - CONTACT) - DEPTH - PINCH) < 1e-6
    assert RACE_ID < LIP_OD < OD < SOCKET and TRAP_AF < 2 * NUT_AF / math.sqrt(3)
    for name in (BODY, CAP):
        assert abs(parts[name].distToShape(parts['OuterRace'])[0]) < 1e-5
        assert parts[name].distToShape(parts['InnerRace'])[0] >= RELIEF - 1e-5
        assert parts[name].distToShape(parts['Shields'])[0] >= 0.3 - 1e-5


def export_mesh(name, shape):
    part = shape.copy()
    if name == CAP:
        part.rotate(V(), V(1, 0, 0), 180)
    b = part.BoundBox
    part.translate(V(-b.XMin, -b.YMin, -b.ZMin))
    mesh = MeshPart.meshFromShape(Shape=part, LinearDeflection=0.05, AngularDeflection=0.1, Relative=False)
    path = str(OUT / (name + '.stl'))
    mesh.write(path)
    loaded = Mesh.Mesh(path)
    assert loaded.isSolid() and loaded.countComponents() == 1 and math.isclose(loaded.Volume, shape.Volume, rel_tol=0.001)
    z = loaded.BoundBox
    assert max(abs(z.XMin), abs(z.YMin), abs(z.ZMin), abs(z.XMax - b.XLength),
               abs(z.YMax - b.YLength), abs(z.ZMax - b.ZLength)) < 1e-4
    angles = [math.degrees(math.asin(-f.Normal.z)) for f in loaded.Facets
              if f.Normal.z < 0 and max(p[2] for p in f.Points) > 1e-5]
    bad = sum(a > 45 for a in angles)
    print(f'CHECK STL {name}: {z}, V={loaded.Volume:.6f}, triangles={loaded.CountFacets}, '
          f'max overhang={max(angles):.6f}, violations={bad}', flush=True)
    assert not bad


def build():
    doc = App.newDocument(NAME)
    parts = {BODY: body(), CAP: cap()}
    for key, shape in parts.items():
        obj = doc.addObject('Part::Feature', key)
        obj.Shape = shape
        doc.recompute()
        validate(key, obj.Shape, 'FreeCAD')
        path = str(OUT / (key + '.step'))
        Part.export([obj], path)
        loaded = Part.read(path)
        validate(key, loaded, 'STEP')
        assert abs(loaded.Volume - shape.Volume) < 0.001
        export_mesh(key, shape)
    bolts, refs = hardware(), references()
    verify({**parts, **bolts}, refs)
    for name, group in [('Hardware', bolts), ('UpperTravel', refs)]:
        folder = doc.addObject('App::DocumentObjectGroup', name)
        for label, shape in group.items():
            obj = folder.newObject('Part::Feature', label)
            obj.Shape = shape
            obj.Visibility = False
        folder.Visibility = False
    doc.recompute()
    path = str(OUT / (NAME + '.FCStd'))
    doc.saveAs(path)
    App.closeDocument(doc.Name)
    doc = App.openDocument(path)
    doc.recompute()
    for key, shape in parts.items():
        loaded = doc.getObject(key).Shape
        validate(key, loaded, 'FCStd')
        assert abs(loaded.Volume - shape.Volume) < 0.001
    print('CHECK complete', flush=True)


if __name__ == '__main__':
    build()
