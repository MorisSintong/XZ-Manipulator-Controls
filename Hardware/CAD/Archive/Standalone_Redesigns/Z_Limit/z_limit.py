"""LJ12A3 lower travel detector. FreeCAD Python, millimetres, Siemens NX axes.

Z is up, +X goes from the pillar through the rail, +Y along the boom.
Build the bracket at local Z=0. Only the assembled station moves up the slot.
"""

import math
import sys
import xml.etree.ElementTree as ET
from importlib import import_module
from itertools import combinations
from pathlib import Path

App = import_module('FreeCAD')
Part = import_module('Part')
Mesh = import_module('Mesh')
MeshPart = import_module('MeshPart')
V = App.Vector
OUT = Path(__file__).resolve().parent
sys.path.insert(0, str(OUT.parents[4]))
from Hardware.CAD.Production.Frame.assembly_params import BASELINE, source_step

# FullAsm.stpx, positive Y face of 6709K12 opposite the X motor.
LAND_Y, AXIS_X = 16.59, 33.5
GAP, GAP_RANGE = 2.0, (1.5, 2.5)
AXIS_Z, SLOT_RANGE = 16.0, (-55.0, 115.0)
# Installation view, not a machine set point. Covers the measured spans plus rounding.
POSE_Z, TRAVEL_Z, TRAVEL_Y = -14.0, (-20.0, 73.8), (-38.0, 186.5)
POST_Y, OUTER_Y, EAR_Y = 20.0, 43.4, 36.0
KEY_WIDTH, KEY_DEPTH = 7.6, 3.0
PAD_HALF, PAD_HEIGHT, EAR_R = 14.0, 52.0, 15.0
PITCH, BOLT_D, BOLT_LEN, WASHER = 32.0, 5.6, 35.0, 1.0
NUT_SEAT, NUT_DEPTH = 14.4, 5.0
SENSOR_R, BARREL_LEN, BORE = 6.0, 60.0, 12.6
JAM_AF, JAM_T = 19.0, 4.0


def box(x, y, z, w, d, h):
    return Part.makeBox(w, d, h, V(x, y, z))


def round_y(x, y, z, r, length):
    return Part.makeCylinder(r, length, V(x, y, z), V(0, 1, 0))


def prism(points, direction):
    wire = Part.makePolygon([V(*p) for p in [*points, points[0]]])
    return Part.Face(wire).extrude(V(*direction))


def hexagon(x, y, z, af, depth):
    r = af / math.sqrt(3)
    angles = [i * math.pi / 3 for i in range(6)]
    return prism([(x + r * math.cos(a), y, z + r * math.sin(a)) for a in angles], (0, depth, 0))


def holder_stock():
    # The entire outboard face lies flat on the print bed. The web tapers inwards.
    pad = box(-PAD_HALF, POST_Y, -PAD_HEIGHT / 2, 2 * PAD_HALF, OUTER_Y - POST_Y, PAD_HEIGHT)
    pad = pad.makeFillet(5, [e for e in pad.Edges if e.BoundBox.YLength > 1])
    arm = prism([(8, EAR_Y, -20), (AXIS_X, EAR_Y, -EAR_R), (AXIS_X, EAR_Y, EAR_R),
                 (8, EAR_Y, 20)], (0, OUTER_Y - EAR_Y, 0))
    eye = round_y(AXIS_X, EAR_Y, 0, EAR_R, OUTER_Y - EAR_Y)
    web = prism([(13, 26, -12), (19, EAR_Y, -12), (13, EAR_Y, -12)], (0, 0, 24))
    key = box(-KEY_WIDTH / 2, POST_Y - KEY_DEPTH, -23, KEY_WIDTH, KEY_DEPTH, 46)
    entry = [e for e in key.Edges if e.BoundBox.YMax < POST_Y - KEY_DEPTH + 0.01]
    key = key.makeChamfer(0.65, entry)
    return pad.fuse((arm, eye, web, key)).removeSplitter()


def station_parts():
    # Threaded joints use clearance envelopes. Relief at each bolt clears raised nut noses.
    holes, hardware = [], {}
    start = OUTER_Y + WASHER - BOLT_LEN
    assert NUT_SEAT - NUT_DEPTH - 0.01 <= start <= NUT_SEAT - 4.5
    for label, z in (('Lower', -PITCH / 2), ('Upper', PITCH / 2)):
        drill = round_y(0, POST_Y - KEY_DEPTH - 1, z, BOLT_D / 2, OUTER_Y - POST_Y + KEY_DEPTH + 2)
        holes.append(drill.fuse(round_y(0, POST_Y - KEY_DEPTH - 1, z, 5.2, KEY_DEPTH + 1.2)))
        nut = box(-6.5, NUT_SEAT - NUT_DEPTH, z - 7.5, 13, NUT_DEPTH, 15)
        hardware[label + 'Tnut'] = nut.cut(round_y(0, NUT_SEAT - NUT_DEPTH - 1, z, 2.55, NUT_DEPTH + 2))
        hardware[label + 'Washer'] = round_y(0, OUTER_Y, z, 5, WASHER).cut(
            round_y(0, OUTER_Y - 1, z, 2.7, WASHER + 2))
        head = OUTER_Y + WASHER
        hardware[label + 'Bolt'] = round_y(0, start, z, 2.5, BOLT_LEN).fuse(
            round_y(0, head, z, 4.25, 5)).cut(hexagon(0, head + 2, z, 4, 4))
    for label, seat, sign in (('Inner', EAR_Y, -1), ('Outer', OUTER_Y, 1)):
        y = min(seat, seat + sign * (JAM_T + WASHER))
        bore = round_y(AXIS_X, y - 1, 0, 6.15, JAM_T + WASHER + 2)
        hardware[label + 'M12'] = hexagon(AXIS_X, y + (WASHER if sign > 0 else 0), 0, JAM_AF, JAM_T).cut(bore)
        hardware[label + 'Ring'] = round_y(AXIS_X, min(seat, seat + sign * WASHER), 0, 10.5, WASHER).cut(bore)
    # V notch in the left edge transfers the sensor centre to a pencil line on the post.
    notch = prism([(-PAD_HALF - 1, POST_Y - 1, -2.5), (-PAD_HALF + 1.5, POST_Y - 1, 0),
                   (-PAD_HALF - 1, POST_Y - 1, 2.5)], (0, OUTER_Y - POST_Y + 2, 0))
    tools = {'MountHoles': Part.makeCompound(holes), 'HeightIndex': notch,
             'SensorBore': round_y(AXIS_X, EAR_Y - 1, 0, BORE / 2, OUTER_Y - EAR_Y + 2)}
    return tools, hardware


def sensor_parts():
    y = LAND_Y + GAP
    return {'BlueCap': round_y(AXIS_X, y, 0, SENSOR_R, 8),
            'LJ12Barrel': round_y(AXIS_X, y + 8, 0, SENSOR_R, BARREL_LEN - 14),
            'CableBoot': round_y(AXIS_X, y + BARREL_LEN - 6, 0, 5.5, 6),
            'Lead': round_y(AXIS_X, y + BARREL_LEN, 0, 2.5, 32)}


def gap_gauge():
    # Slide this flat, removable shim between the long land and the sensing face.
    shim = box(0, 0, 0, 14, 70, GAP)
    shim = shim.makeFillet(3, [e for e in shim.Edges if e.BoundBox.ZLength > 0.1])
    return shim.cut(Part.makeCylinder(3, GAP + 2, V(7, 61, -1)))


def nx_parts():
    """Resolve NX AP242 occurrences in mm, including both nested encoder assemblies.

    Same column order as build_cad_glbs.py, without mesh conversion or its dependencies.
    """
    xml = ET.parse(BASELINE / 'FullAsm.stpx')
    files = {f.attrib['uid']: ident.attrib['id'] for f in xml.findall('.//File') for ident in f.findall('Id')}
    views = {o.attrib['uid']: v for v in xml.findall('.//PartView') for o in v.findall('Occurrence')}
    assembly = next(p for p in xml.findall('.//Part') if p.find("Id[@id='FullAsm']") is not None)
    cache = {}

    def walk(parent, pose):
        for link in parent.findall('ViewOccurrenceRelationship'):
            uid = link.find('Related').attrib['uidRef']
            view = views[uid]
            rotation = [float(s) for s in link.findtext('.//RotationMatrix').split()]
            axes = [V(*rotation[i:i + 3]) for i in (0, 3, 6)]
            t = V(*map(float, link.findtext('.//TranslationVector').split()))
            placement = pose.multiply(App.Placement(t, App.Rotation(*axes, 'ZXY')))
            source = view.find('.//AssignedDocument')
            if source is None:
                yield from walk(view, placement)
                continue
            name = files[source.attrib['uidRef']]
            if name not in cache:
                cache[name] = Part.read(str(source_step(name)))
            shape = cache[name].copy()
            if not shape.Solids:
                # The companion MGN12 _2 STEP contains presentation data, not a second rail.
                assert name == 'MGN12 LINEAR GUIDE RAIL, CONFIGURABLE, 300 mm_2.stp', name
                continue
            shape.Placement = placement.multiply(shape.Placement)
            yield uid, name, shape

    yield from walk(assembly.find('.//PartView'), App.Placement())


def feature(group, name, shape):
    obj = group.newObject('Part::Feature', name)
    obj.Shape = shape
    return obj


def control(params, name, initial, limits, tooltip):
    params.addProperty('App::PropertyFloatConstraint', name, 'Setup in mm', tooltip)
    setattr(params, name, (initial, *limits, 0.1))


def make_assembly(doc):
    params = doc.addObject('App::VarSet', 'Setup')
    control(params, 'SensorZ', AXIS_Z, SLOT_RANGE, 'Sensor centre from the NX pillar midpoint, not a trip setting')
    control(params, 'Gap', GAP, GAP_RANGE, 'Perpendicular clearance to the machined land')
    control(params, 'BoomDZ', POSE_Z, TRAVEL_Z, 'CAD vertical displacement from the NX pose; positive up')
    control(params, 'SaddleDY', 0.0, TRAVEL_Y, 'X saddle travel from NX pose along CAD Y')
    station = doc.addObject('App::Part', 'Station')
    station.setExpression('Placement.Base.z', 'Setup.SensorZ * 1 mm')
    hardware = station.newObject('App::Part', 'Fasteners')
    probe = station.newObject('App::Part', 'Probe')
    probe.setExpression('Placement.Base.y', f'(Setup.Gap - {GAP}) * 1 mm')
    tools, fasteners = station_parts()
    blank = feature(station, 'BracketStock', holder_stock())
    tool = station.newObject('Part::Compound', 'Drills')
    tool.Links = [feature(station, k, v) for k, v in tools.items()]
    bracket = station.newObject('Part::Cut', 'Holder')
    bracket.Base, bracket.Tool, bracket.Refine = blank, tool, True
    for obj in (blank, tool, *tool.Links):
        obj.Visibility = False
    for k, v in fasteners.items():
        feature(hardware, k, v)
    sensor = sensor_parts()
    for k, v in sensor.items():
        feature(probe, k, v)
    fixed = doc.addObject('App::Part', 'Pillar')
    boom = doc.addObject('App::Part', 'Boom')
    boom.setExpression('Placement.Base.z', 'Setup.BoomDZ * 1 mm')
    saddle = boom.newObject('App::Part', 'XSaddle')
    saddle.setExpression('Placement.Base.y', 'Setup.SaddleDY * 1 mm')
    machine = {}
    for uid, name, shape in nx_parts():
        if name.startswith(('tabs.', 'X-Carriage.', 'mgn12c.')):
            group = saddle
        elif name.startswith(('4040 ', '6709K302', 'Zaxis', 'Z-', '6627T92', '97783', '2764', 'Encoder-Housing-z')):
            group = fixed
        elif name.startswith(('magnet.', 'AS5600_')) and shape.BoundBox.ZMax < -50:
            group = fixed
        else:
            group = boom
        obj = feature(group, 'NX_' + uid, shape)
        obj.Label = Path(name).stem
        machine[uid] = (group.Name, shape)
    doc.recompute()
    assert len(machine) == 27 and all('Invalid' not in obj.State for obj in doc.Objects)
    assert math.isclose(station.Placement.Base.z, AXIS_Z) and math.isclose(boom.Placement.Base.z, POSE_Z)
    return {'Holder': bracket.Shape, **fasteners, **sensor}, machine


def valid(name, shape, size=None):
    assert not shape.isNull() and shape.isValid() and shape.Volume > 0, name
    b = shape.BoundBox
    dims = (b.XLength, b.YLength, b.ZLength)
    assert min(dims) > 0, name
    if size:
        assert len(shape.Solids) == 1, name
        assert all(math.isclose(a, c, abs_tol=0.001) for a, c in zip(dims, size)), (name, dims)
        print(name, b, round(shape.Volume, 2), 'mm^3', flush=True)


def verify(parts, machine):
    for name, shape in parts.items():
        valid(name, shape)
    for (a, first), (b, second) in combinations(parts.items(), 2):
        if first.BoundBox.intersect(second.BoundBox):
            assert abs(first.common(second).Volume) < 0.001, (a, b)
    pillar = machine['id30'][1]
    assert math.isclose(pillar.BoundBox.YMax, POST_Y, abs_tol=0.001)
    for name, part in parts.items():
        if part.BoundBox.intersect(pillar.BoundBox):
            assert abs(part.common(pillar).Volume) < 0.001, name
    carriage = machine['id26'][1]
    land, = [f for f in carriage.Faces if abs(f.CenterOfMass.y - LAND_Y) < 0.001 and f.Area > 600]
    b = land.BoundBox
    assert len(land.Wires) == 1 and min(AXIS_X - b.XMin, b.XMax - AXIS_X) >= 7.5
    assert b.ZMin + TRAVEL_Z[0] + SENSOR_R < AXIS_Z < b.ZMax + TRAVEL_Z[0] - SENSOR_R
    assert b.ZMin + TRAVEL_Z[1] > AXIS_Z + SENSOR_R
    cap = parts['BlueCap'].copy()
    cap.translate(V(0, 0, AXIS_Z - POSE_Z))
    assert math.isclose(cap.distToShape(land)[0], GAP, abs_tol=0.001)
    print('Target:', b, 'nominal gap', GAP, 'mm', flush=True)

    # Work in the station frame. Enclose all translations continuously, not just at
    # sample poses. The key and T-nuts engage the uniform post, checked separately.
    def envelope(shape, yrange=(0, 0), zrange=(0, 0)):
        b = shape.BoundBox
        return box(b.XMin, b.YMin + yrange[0], b.ZMin + zrange[0], b.XLength,
                   b.YLength + yrange[1] - yrange[0], b.ZLength + zrange[1] - zrange[0])

    stack = Part.makeCompound([p for k, p in parts.items() if k not in ('BlueCap', 'LJ12Barrel', 'CableBoot', 'Lead')])
    barrel = Part.makeCompound([parts[k] for k in ('BlueCap', 'LJ12Barrel', 'CableBoot', 'Lead')])
    station = Part.makeCompound([stack, envelope(barrel, (GAP_RANGE[0] - GAP, GAP_RANGE[1] - GAP))])
    minimum = math.inf
    for uid, (group, shape) in machine.items():
        valid(uid, shape)
        if uid == 'id30':
            continue
        zlo, zhi = (0, 0) if group == 'Pillar' else TRAVEL_Z
        swept = envelope(shape, TRAVEL_Y if group == 'XSaddle' else (0, 0),
                         (zlo - SLOT_RANGE[1], zhi - SLOT_RANGE[0]))
        distance = station.distToShape(swept)[0]
        assert abs(station.common(swept).Volume) < 0.001, uid
        assert distance > 1, (uid, distance)
        minimum = min(minimum, distance)
    print('Continuous swept-envelope minimum:', round(minimum, 3), 'mm', flush=True)


def export_part(name, shape, size):
    valid(name, shape, size)
    mesh = MeshPart.meshFromShape(Shape=shape, LinearDeflection=0.05, AngularDeflection=0.1, Relative=False)
    file = str(OUT / (name + '.stl'))
    mesh.write(file)
    loaded = Mesh.Mesh(file)
    assert loaded.isSolid() and loaded.countComponents() == 1 and abs(loaded.BoundBox.ZMin) < 0.001
    assert math.isclose(loaded.Volume, shape.Volume, rel_tol=0.001)
    print(name, loaded.CountFacets, 'triangles, one closed mesh', flush=True)


def build():
    doc = App.newDocument('Z_Limit')
    parts, machine = make_assembly(doc)
    verify(parts, machine)
    bracket = parts['Holder'].copy()
    w = PAD_HALF + AXIS_X + EAR_R
    d = OUTER_Y - POST_Y + KEY_DEPTH
    valid('Holder', bracket, (w, d, PAD_HEIGHT))
    # Standalone STEP in installed NX coordinates. STL on the flat outboard face.
    installed = bracket.copy()
    installed.translate(V(0, 0, AXIS_Z))
    step = str(OUT / 'Holder.step')
    installed.exportStep(step)
    imported = Part.read(step)
    valid('STEP readback', imported, (w, d, PAD_HEIGHT))
    assert math.isclose(imported.Volume, bracket.Volume, rel_tol=1e-5)
    bracket.rotate(V(), V(1, 0, 0), -90)
    bracket.translate(V(PAD_HALF, PAD_HEIGHT / 2, OUTER_Y))
    export_part('Holder', bracket, (w, PAD_HEIGHT, d))
    export_part('GapGauge', gap_gauge(), (14, 70, GAP))
    doc.saveAs(str(OUT / 'Z_Limit.FCStd'))
    print('Saved adjustable Z_Limit assembly', flush=True)


if __name__ == '__main__':
    build()
