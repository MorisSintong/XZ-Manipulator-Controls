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

BASE, COLUMN_FOOT, AXIS, SHAFT = 150.0, -300.0, 61.0, 8.0
PAD, NOSE, DECK = 25.5, AXIS + 17.0, BASE + 18.4
HEEL_CUT, NOSE_CUT, EDGE, SLOPE = 5.0, 8.0, 0.32, 1.1
RAIL_START, RAIL_END, RAIL_HALF, SPRING = 18.5, 36.5, 9.0, 154.4
APEX = SPRING + RAIL_HALF * SLOPE
RIB_START, RIB_KNEE, RIB_HALF, RIB_Y, RIB_END_Y, RAMP = -12.0, 23.0, 2.4, 5.5, 12.0, 14.0
BOSS_X, BOSS_Y, BOSS_CUT = 16.0, 25.0, 8.0
TOP, BORE, EAR, FLANGE = DECK + 13.0, 14.0, 18.0, 4.0
M6, M6_AF, M6_LENGTH, COUNTER, FLOOR = 6.5, 5.0, 10.0, 11.0, 4.8
HEAD_SEAT, WEB, HIP = BASE + FLOOR, 3.1, 1.05
M5, M5_AF, M5_LENGTH, M5_WASH, WASH_OD = 6.0, 4.0, 15.0, 0.2, 8.0
NUT_AF, TRAP_AF, NUT_T, TIP, TRAP_RISE = 8.0, 8.4, 4.0, 0.6, 1.9
NUT_Z = TOP + FLANGE + M5_WASH - M5_LENGTH + TIP + NUT_T
TRAP_START = NUT_Z - TRAP_RISE * (TRAP_AF - NUT_AF) / (TRAP_AF - math.sqrt(3) * M5 / 2)
TRAP_END = TRAP_START + TRAP_RISE
POST_HOLES = tuple(product((-15.0, 15.0), repeat=2))
EARS = ((AXIS, -EAR), (AXIS, EAR))
BODY = 'ZTopMount'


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
    # Match each hex flat to a 60-degree arc. No horizontal ledge, and the
    # circular upper drill clears the screw right down to the roof.
    bottom = hex_wire(x, y, TRAP_AF, TRAP_START)
    top = Part.Wire([Part.makeCircle(M5 / 2, V(x, y, TRAP_END), V(0, 0, 1), a, a + 60)
                     for a in range(0, 360, 60)])
    guide = Part.Face(bottom).extrude(V(0, 0, BASE - 1 - TRAP_START))
    roof = Part.makeLoft([bottom, top], True, True)
    return guide.fuse((roof, cyl(x, y, M5, TRAP_END, TOP + 1)))


def rib():
    # Parallel clear passage between both M6 rows, splaying to the flange pad.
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


def rail_vault():
    section = [(-RAIL_HALF, BASE - 1), (-RAIL_HALF, SPRING), (0, APEX),
               (RAIL_HALF, SPRING), (RAIL_HALF, BASE - 1)]
    vault = prism([(RAIL_START, y, z) for y, z in section], (RAIL_END - RAIL_START, 0, 0))
    # Hip the two corners facing the front screws. Each plane is normal in
    # plan to the line from the screw axis to the nearest rail corner.
    for x, y in POST_HOLES:
        if x < 0:
            continue
        normal = V(20 - x, math.copysign(7.5, y) - y, 0).normalize()
        tangent = V(0, 0, 1).cross(normal)
        span = 2 * PAD
        root = V(x, y, HEAD_SEAT) + normal * (COUNTER / 2 + WEB) - tangent * span
        rising = normal * span + V(0, 0, span * HIP)
        below = V(0, 0, -2 * span)
        points = [root - rising, root + rising, root + rising + below, root - rising + below]
        vault = vault.common(prism(points, tangent * (2 * span)))
    return vault


def body():
    outline = plan(-PAD, NOSE, PAD, HEEL_CUT, NOSE_CUT)
    boss = plan(AXIS - BOSS_X, AXIS + BOSS_X, BOSS_Y, BOSS_CUT, BOSS_CUT)
    spine = rib()
    stock = pad(outline, BASE, DECK).fuse((spine, spine.mirror(V(), V(0, 1, 0)),
                                          pad(boss, DECK, TOP))).removeSplitter()
    holes = [(x, y, M6) for x, y in POST_HOLES] + [(AXIS, 0, BORE)]
    tools = [rail_vault(), *(cyl(x, y, COUNTER, HEAD_SEAT, TOP + 1) for x, y in POST_HOLES)]
    tools.extend(cyl(x, y, d, BASE - 1, TOP + 1) for x, y, d in holes)
    for x, y in EARS:
        tools.append(nut_trap(x, y))
    return bed_edges(stock.cut(tuple(tools)).removeSplitter(), outline, BASE, 1, holes)


def hardware():
    parts = {}
    for group, stations, z, washer, length, d, head, af in (
            ('Post', POST_HOLES, HEAD_SEAT, 0, M6_LENGTH, 6, 10, M6_AF),
            ('Flange', EARS, TOP + FLANGE, M5_WASH, M5_LENGTH, 5, 8.5, M5_AF)):
        for i, (x, y) in enumerate(stations):
            face = z + washer
            tip = face - length
            if group == 'Post':
                # Only the thread root occupies the untapped NX pilot. Separately check
                # full major diameter above the tapped face and actual thread engagement.
                shank = cyl(x, y, d, BASE, face).fuse(cyl(x, y, 4.8, tip, BASE))
                assert BASE - tip >= 5 and FLOOR >= 4
            else:
                shank = cyl(x, y, d, tip, face)
                assert 0.5 <= NUT_Z - NUT_T - tip <= 1 and TOP - TRAP_END >= 4.5
                # A standard Ø10 washer fouls the R1 casting fillet. Use a narrow shim.
                parts[f'FlangeWasher{i}'] = ring(x, y, WASH_OD, 5.3, z, face)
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
            'id27': 'KFL08', 'id28': 'OldPlate', 'id29': 'Rail', 'id30': 'Tower'}
    refs = {tags[uid]: s for uid, _, s in LIMIT['nx_parts']() if uid in tags}
    plate, housing = refs.pop('OldPlate'), refs['KFL08']
    assert set(POST_HOLES) == drills(plate, 5.9) and (60.95, 0) in drills(housing, 8)
    housing.translate(V(AXIS - 60.95, 0, TOP - housing.BoundBox.ZMin))
    assert set(EARS) == drills(housing, 5) and (AXIS, 0) in drills(housing, 8)
    assert housing.isValid() and len(housing.Solids) == 1
    assert abs(plate.BoundBox.ZMin - BASE) < 1e-5 and abs(plate.BoundBox.ZLength - 6) < 1e-5
    post = refs['Tower']
    pilots = drills(post, 5.9)
    print('CHECK actual NX pilots:', sorted(pilots), flush=True)
    assert len(pilots) == 4
    for centre in POST_HOLES:
        delta = min(math.dist(centre, p) for p in pilots)
        assert delta + 3 < M6 / 2 and delta + 5 < COUNTER / 2
    end, = [f for f in post.Faces if abs(f.BoundBox.ZMin - BASE) < 1e-5]
    tower = end.extrude(V(0, 0, COLUMN_FOOT - BASE))
    assert tower.isValid() and len(tower.Solids) == 1 and abs(tower.Volume - end.Area * (BASE - COLUMN_FOOT)) < 0.001
    refs['Tower'] = tower
    for name in ('Carriage', 'Gantry', 'T8Nut'):
        refs[name].translate(V(0, 0, LIMIT['TRAVEL_Z'][1]))
    shaft = refs['Screw'].optimalBoundingBox()
    assert abs(shaft.Center.x - AXIS) < 1e-5 and abs(shaft.Center.y) < 1e-5 and abs(shaft.XLength - SHAFT) < 1e-5
    return refs


def volume_estimate():
    def area(d):
        return math.pi * d**2 / 4

    gross = ((NOSE + PAD) * 2 * PAD - HEEL_CUT**2 - NOSE_CUT**2 - 4 * area(M6)) * (DECK - BASE)
    gross -= 4 * (area(COUNTER) - area(M6)) * (DECK - HEAD_SEAT)
    gross += (4 * BOSS_X * BOSS_Y - 2 * BOSS_CUT**2) * (TOP - DECK)
    gross += 4 * RIB_HALF * (AXIS - BOSS_X - RIB_START - RAMP / 2) * (TOP - DECK)
    gross -= rail_vault().Volume - (RAIL_END - RAIL_START) * 2 * RAIL_HALF
    transition = NUT_Z + TRAP_RISE / 3
    gross -= area(BORE) * (TOP - BASE)
    return gross - 2 * (math.sqrt(3) / 2 * TRAP_AF**2 * (transition - BASE) + area(M5) * (TOP - transition))


def validate(name, shape, source):
    assert not shape.isNull() and shape.isValid() and len(shape.Solids) == 1, (name, source)
    shape.check(True)
    b = shape.BoundBox
    actual = (b.XMin, b.XMax, b.YMin, b.YMax, b.ZMin, b.ZMax)
    bounds = (-PAD, NOSE, -PAD, PAD, BASE, TOP)
    assert max(abs(a - e) for a, e in zip(actual, bounds)) < 1e-4, actual
    assert math.isclose(shape.Volume, volume_estimate(), rel_tol=0.003), (shape.Volume, volume_estimate())
    assert (AXIS, 0) in drills(shape, BORE)
    assert set(POST_HOLES) == drills(shape, M6) == drills(shape, COUNTER)
    assert set(EARS) == drills(shape, M5)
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
    rail_gap = parts[BODY].distToShape(refs['Rail'])[0]
    assert rail_gap >= 1.4
    print('CHECK rail margins:', margins, 'minimum distance', rail_gap, flush=True)
    for name in ('Carriage', 'Gantry', 'T8Nut'):
        gap = BASE - refs[name].optimalBoundingBox().ZMax
        assert gap > 1
        print(f'CHECK {name} upper swept vertical gap >= {gap:.6f} mm', flush=True)
    for x, y in POST_HOLES:
        floor = ring(x, y, COUNTER, M6, BASE + EDGE * SLOPE, HEAD_SEAT)
        wall = ring(x, y, COUNTER + 2 * WEB, COUNTER, HEAD_SEAT, DECK)
        for gauge in (floor, wall):
            assert abs(gauge.common(parts[BODY]).Volume - gauge.Volume) < 1e-5, (x, y, gauge.Volume)
        for item in (parts[BODY], parts['KFL08']):
            interference('M6 head and driver', cyl(x, y, COUNTER, HEAD_SEAT, TOP + 50), item)
    print(f'CHECK M6: floor {FLOOR}, engagement {M6_LENGTH - FLOOR:.2f}, wall >= {WEB}', flush=True)
    print(f'CHECK M5: solid land {TOP - TRAP_END:.6f}, nut seat {TOP - NUT_Z:.6f}, '
          f'nut engagement {NUT_T}, protrusion {TIP}', flush=True)
    housing = parts['KFL08']
    for x, y in EARS:
        interference('M5 driver', cyl(x, y, 8.5, TOP + FLANGE + M5_WASH, TOP + 50), housing)
    base, = [f for f in housing.Faces if abs(f.BoundBox.ZMax - TOP) < 1e-5]
    # The entire flange bottom must be supported except for the three clearance holes.
    contact = base.common(parts[BODY]).Area
    allowance = math.pi / 4 * (BORE**2 - SHAFT**2 + 2 * (M5**2 - 5**2))
    assert abs(base.Area - allowance - contact) < 1e-4, (base.Area, contact, allowance)
    print(f'CHECK KFL08: {housing.optimalBoundingBox()}, V={housing.Volume:.6f}, '
          f'base={base.Area:.6f}, supported={contact:.6f} mm2', flush=True)
    assert min(BOSS_Y - EAR - TRAP_AF / 2, BOSS_X - BORE / 2, 2 * RIB_HALF,
               EAR - TRAP_AF / 2 - BORE / 2) >= 1.6
    assert NUT_AF < TRAP_AF < 2 * NUT_AF / math.sqrt(3)
    assert TRAP_RISE > TRAP_AF / math.sqrt(3) - M5 / 2


def export_mesh(name, shape):
    part = shape.copy()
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
    mount = doc.addObject('Part::Feature', BODY)
    mount.Shape = body()
    doc.recompute()
    validate(BODY, mount.Shape, 'FreeCAD')
    path = str(OUT / (BODY + '.step'))
    Part.export([mount], path)
    loaded = Part.read(path)
    validate(BODY, loaded, 'STEP')
    volume = mount.Shape.Volume
    assert abs(loaded.Volume - volume) < 0.001
    export_mesh(BODY, mount.Shape)
    bolts, refs = hardware(), references()
    bolts['KFL08'] = refs.pop('KFL08')
    verify({BODY: mount.Shape, **bolts}, refs)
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
    loaded = doc.getObject(BODY).Shape
    validate(BODY, loaded, 'FCStd')
    assert abs(loaded.Volume - volume) < 0.001
    assert doc.KFL08.Shape.isValid() and len(doc.KFL08.Shape.Solids) == 1
    interference('FCStd KFL08', doc.KFL08.Shape, loaded)
    print('CHECK complete', flush=True)


if __name__ == '__main__':
    build()
