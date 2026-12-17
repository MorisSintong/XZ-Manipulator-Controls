"""XZ Octopus Pro case, in mm. Run with FreeCAD's Python, not system Python.

Datum: PCB lower left in the BTT SIZE drawing, motors at +Y. Z=0 is the
mounting panel. Print files are reoriented; the document and STEP are not.
"""

from importlib import import_module
from itertools import product
from math import isclose
from pathlib import Path

# Binary workbenches are supplied by the running FreeCAD installation.
App = import_module("FreeCAD")
Part = import_module("Part")
Mesh = import_module("Mesh")
MeshPart = import_module("MeshPart")
V = App.Vector
OUT = Path(__file__).resolve().parent
BOARD_STEP = OUT.parents[1] / 'BIGTREETECH-OCTOPUS-Pro' / '3D' / 'Octopus_Pro - beta.stp'

PCB_W, PCB_D, PCB_T = 160.0, 100.0, 1.6
PITCH_X, PITCH_Y = 150.0, 90.0
FLOOR, STAND, WALL, ROOF = 3.2, 8.0, 2.8, 3.0
SEAM, HEIGHT = 30.0, 50.0
LEFT, RIGHT, FRONT, BACK = -20.0, PCB_W + 6.0, -15.0, PCB_D + 15.0
RADIUS = 7.5
WIDTH, DEPTH = RIGHT - LEFT, BACK - FRONT
BOARD_Z = FLOOR + STAND
TOP = BOARD_Z + PCB_T
CEILING = HEIGHT - ROOF
PILOT, INSERT_DEPTH = 4.0, 10.0  # M3, 4.6 OD x 5.7 heat-set, verify insert spec
PCB_INSERT_DEPTH, PCB_SCREW_BORE = 6.4, 3.6
J84_RELIEF_DEPTH = 3.4
LOCATOR_R, LOCATOR_H, SLIP = 3.8, 2.0, 0.4
LID_SCREW, WASHER = 25.0, 0.5
BOSSES = tuple(product((LEFT + 6.5, RIGHT - 6.5), (FRONT + 6.5, BACK - 6.5)))
MOUNTS = tuple(product((PCB_W / 2 - PITCH_X / 2, PCB_W / 2 + PITCH_X / 2),
                       (PCB_D / 2 - PITCH_Y / 2, PCB_D / 2 + PITCH_Y / 2)))
EARS = tuple(product((-7.0, 153.0), (FRONT - 10, BACK + 10)))
EAR_T, EAR_R, SLOT = 5.0, 9.0, 5.8

DRIVERS = (24.89, 41.15, 57.40)
DRIVER_Y, STACK = 79.9, 28.0  # installed height incl. heatsink, measured from PCB top
VENT_PITCH = 6.4
VENT_MARGIN = 2.5  # solid bands along both the seam and the inside of the roof

# Centre along wall, opening width. Three motor looms, X encoder/host;
# Ready/vacuum, Z encoder/SWD, STOP7/PLC. All drop in with the hood off.
REAR_GATES = ((27, 10), (41, 10), (55, 10), (135, 22))
FRONT_GATES = ((73, 18), (105, 22), (135, 18))
GATE_LOW, GATE_HIGH = 24.0, 36.0
# J67: bed out/bed in, then MAIN/motor. Keep a web between the two banks.
POWER_BANKS = ((6.5, 45.5), (48, 87.5))
POWER_Y, POWER_LOW = 56.4, 14.0  # MAIN tie saddle
HE_LEFT, HE_RIGHT, HE_LOW = 14.5, 61.0, 12.5
SERVICE_EDGE = 19.5  # X at the inside of the guard opening
SADDLE = 11.0
# Positive X wall: centre Y, height above PCB surface, width, height.
USB_A = (36.85, 3.5, 19.6, 14.0)
CARD = (57.2, 1.0, 17.6, 9.0)
USB_C = (77.2, 1.65, 17.6, 11.0)
RESET = (86.9, 0.75, 5.2, 5.2)
LED_X, LED_Y = 95.12, 19.66  # FAN5 D27, not D39/SWDIO


def box(x, y, z, w, d, h):
    return Part.makeBox(w, d, h, V(x, y, z))


def pin(x, y, z, radius, height):
    return Part.makeCylinder(radius, height, V(x, y, z))


def rounded(x, y, z, w, d, h, radius):
    body = box(x, y, z, w, d, h)
    return body.makeFillet(radius, [e for e in body.Edges if e.BoundBox.ZLength > h - 0.001])


def unite(shapes):
    return shapes[0].fuse(tuple(shapes[1:])).removeSplitter()


def shell(upper):
    z, end = (SEAM, HEIGHT) if upper else (0, SEAM)
    outer = rounded(LEFT, FRONT, z, WIDTH, DEPTH, end - z, RADIUS)
    pocket = rounded(LEFT + WALL, FRONT + WALL, z - 1 if upper else FLOOR,
                     WIDTH - 2 * WALL, DEPTH - 2 * WALL,
                     end - z + 1 - (ROOF if upper else FLOOR), RADIUS - WALL)
    # A small shadow line at the split; larger bevel on the bed-facing lid.
    for level, size in ((SEAM, 0.6), (HEIGHT, 1.8)) if upper else ((SEAM, 0.6),):
        edges = [e for e in outer.Edges if abs(e.CenterOfMass.z - level) < 0.001]
        outer = outer.makeChamfer(size, edges)
    parts = [outer.cut(pocket)]
    for x, y in BOSSES:
        parts.append(pin(x, y, z, 5.7, end - z))
        if not upper:
            parts.append(pin(x, y, SEAM, LOCATOR_R, LOCATOR_H))
    return unite(parts)


def cable_features():
    """A tie passes UNDER each bundle across the projecting solid saddle."""
    seats, tunnels, gates = [], [], []
    for edge, entries, sign in ((FRONT, FRONT_GATES, -1), (BACK, REAR_GATES, 1)):
        for x, width in entries:
            y = edge + sign * SADDLE / 2
            seats.append(rounded(x - 5, y - SADDLE / 2 - 1, 0, 10, SADDLE + 2, GATE_LOW, 2))
            tunnels.append(box(x - 6, y - 2.5, GATE_LOW - 5.6, 12, 5, 2.6))
            gates.append(box(x - width / 2, edge - 4, GATE_LOW, width, 8, GATE_HIGH - GATE_LOW))
    seats.append(rounded(LEFT - SADDLE, POWER_Y - 7, 0, SADDLE + 2, 14, POWER_LOW, 2))
    tunnels.append(box(LEFT - SADDLE / 2 - 2.5, POWER_Y - 8, POWER_LOW - 5.6, 5, 16, 2.6))
    return seats, tunnels, gates


def side_port(dimensions):
    y, dz, width, height = dimensions
    cutter = box(RIGHT - WALL - 1, y - width / 2, TOP + dz - height / 2,
                 WALL + 2, width, height)
    across = [e for e in cutter.Edges if e.BoundBox.XLength > WALL]
    return cutter.makeFillet(min(2, height / 3), across)


def board_tool(x, y):
    # Insert from the panel side, keeping the hot brass below the solder tails.
    tools = [pin(x, y, -1, PILOT / 2, PCB_INSERT_DEPTH + 1),
             pin(x, y, 0, PCB_SCREW_BORE / 2, BOARD_Z + 1)]
    if x > PCB_W / 2 and y < PCB_D / 2:
        # M9: allow for both the jumper body and the long horizontal tails
        # in the beta STEP. Keep the opposite side seated on the PCB.
        z = BOARD_Z - J84_RELIEF_DEPTH
        tools.extend((box(x - 6, y - 6, z, 5.1, 6.5, J84_RELIEF_DEPTH + 1),
                      box(x - 5, y - 5, z, 10, 4.2, J84_RELIEF_DEPTH + 1)))
    return unite(tools)


def tray_features(seats, tunnels, gates):
    additions = [shell(False), *seats]
    for x, y in EARS:
        lo = y - EAR_R if y < FRONT else BACK - 2
        additions.append(rounded(x - 11, lo, 0, 22, EAR_R + 12, EAR_T, 4))
    for x, y in MOUNTS:
        additions.append(pin(x, y, FLOOR - 1, 4.0, STAND + 1))
    stock = unite(additions)
    tools = {
        'RailSlots': [rounded(x - SLOT / 2, y - 5.5, -1, SLOT, 11, EAR_T + 2, SLOT / 2 - 0.01)
                      for x, y in EARS],
        'BoardInserts': [board_tool(x, y) for x, y in MOUNTS],
        'LidInserts': [pin(x, y, SEAM + LOCATOR_H - INSERT_DEPTH, PILOT / 2, INSERT_DEPTH + 1)
                       for x, y in BOSSES],
        'TieTunnels': tunnels,
        'LoomSeats': gates,
        'PowerEntries': [box(LEFT - 1, lo, POWER_LOW, WALL + 2, hi - lo, SEAM - POWER_LOW + 1)
                         for lo, hi in POWER_BANKS],
        'HeaterEntry': [box(HE_LEFT, FRONT - 1, HE_LOW, HE_RIGHT - HE_LEFT, WALL + 2, SEAM - HE_LOW + 1)],
        'UsbA': [side_port(USB_A)],
        'MicroSD': [side_port(CARD)],
        'UsbCAndReset': [unite([side_port(USB_C), side_port(RESET)])],
    }
    return stock, tools


def roof_slots(x, y, count, length, *, pitch=VENT_PITCH, tilt=-18, step=0.0):
    """Start the driver bank upright beside J67, then fan out to the usual angle."""
    slots = []
    for i in range(count):
        cx = x + pitch * i
        slot = rounded(cx - 2, y - length / 2, CEILING - 1, 4, length, ROOF + 2, 1.95)
        slot.rotate(V(cx, y, 0), V(0, 0, 1), tilt + step * i)
        slots.append(slot)
    return slots


def roof_cut(points):
    path = [V(x, y, CEILING - 1) for x, y in points]
    return Part.Face(Part.makePolygon(path + path[:1])).extrude(V(0, 0, ROOF + 2))


def terminal_access():
    # One rounded return: room for the removable guard as well as the screws.
    # The wider outer edges include the offset of the banks in BTT's V1.1 photo.
    tool = roof_cut([(-9, 2), (62, 2), (62, 14.5), (SERVICE_EDGE, 14.5),
                     (SERVICE_EDGE, 90.5), (-9, 90.5)])
    return tool.makeFillet(3.5, [e for e in tool.Edges if e.BoundBox.ZLength > ROOF])


def axis_mark():
    # Slanted, open stencil: two through-cuts, no detached counters or fonts.
    x = [(0, 0), (5.5, 7), (1.5, 14), (5.8, 14), (8, 9.9), (11.2, 14),
         (15.9, 14), (10, 6.8), (14, 0), (9.7, 0), (7.4, 4), (4.5, 0)]
    z = [(16, 0), (16.4, 3), (26.5, 10.6), (18, 10.6), (18.6, 14), (33, 14),
         (32.5, 11), (22.6, 3.4), (31.7, 3.4), (31.1, 0)]
    return [roof_cut([(114 + a, 68 + b) for a, b in letter]) for letter in (x, z)]


def hood_features(gates):
    # Spread the shorter slots over all four walls, avoiding the loom cutouts.
    vent_h = CEILING - SEAM - 2 * VENT_MARGIN
    slot = box(-1, -1.9, SEAM + VENT_MARGIN, WALL + 2, 3.8, vent_h)
    slot = slot.makeChamfer(1.6, [e for e in slot.Edges if e.BoundBox.XLength > WALL + 1])
    vents = []
    for i in range(16):
        for x in (LEFT, RIGHT - WALL):
            cut = slot.copy()
            cut.translate(V(x, i * VENT_PITCH, 0))
            vents.append(cut)
    slot.rotate(V(0, 0, 0), V(0, 0, 1), 90)
    for i in range(8):
        for start, y in ((0, FRONT), (72, BACK - WALL)):
            cut = slot.copy()
            cut.translate(V(start + i * VENT_PITCH, y, 0))
            vents.append(cut)
    tools = {
        'LidFasteners': [unite([pin(x, y, SEAM - 1, 1.8, HEIGHT - SEAM + 2),
                                pin(x, y, SEAM - 1, LOCATOR_R + SLIP, LOCATOR_H + SLIP + 1)])
                         for x, y in BOSSES],
        'LoomCaps': gates,
        'SideVents': vents,
        'TerminalAccess': [terminal_access()],
        'DriverVents': roof_slots(SERVICE_EDGE + 4.25, 75, 13, 44, pitch=6.8, tilt=0, step=-1.5),
        'StatusVents': roof_slots(LED_X, LED_Y, 9, 26),
        'XZ': axis_mark(),
    }
    return shell(True), tools


def feature(doc, name, shape):
    obj = doc.addObject('Part::Feature', name)
    obj.Shape = shape
    return obj


def make_part(doc, name, stock, tools):
    # Keep the negative features independently movable in the native file.
    blank = feature(doc, name + 'Blank', stock)
    cutters = doc.addObject('Part::Compound', name + 'Tools')
    cutters.Links = [feature(doc, label, group[0] if len(group) == 1 else Part.makeCompound(group))
                     for label, group in tools.items()]
    part = doc.addObject('Part::Cut', name)
    part.Base, part.Tool, part.Refine = blank, cutters, True
    doc.recompute()
    for obj in (blank, cutters, *cutters.Links):
        obj.Visibility = False
    return part


def references(doc):
    """Embed the complete unmodified BTT compound. Seat its outline on the posts."""
    board = Part.read(str(BOARD_STEP))
    outline, components = board.childShapes()
    # M9–M12 are circular artwork in this export, not drilled PCB holes.
    pads = [c.BoundBox.Center for c in components.childShapes() if c.ShapeType == 'Shell'
            and isclose(c.BoundBox.XLength, 6, abs_tol=0.001)]
    assert len(pads) == len(MOUNTS), 'Missing BTT mounting datums'
    dx = MOUNTS[0][0] - round(min(p.x for p in pads), 3)
    dy = MOUNTS[0][1] - round(min(p.y for p in pads), 3)
    assert sorted((round(p.x + dx, 3), round(p.y + dy, 3)) for p in pads) == sorted(MOUNTS)
    board.translate(V(dx, dy, BOARD_Z - outline.BoundBox.ZMin))
    volume = board.Volume
    assert board.isValid() and volume > 0
    obj = feature(doc, 'OctopusPro', board)
    obj.Label = 'BTT Octopus Pro - beta STEP (reference only)'
    # Reuse bounds across all wire, tool and fastener clearance checks.
    parts = [(c, c.BoundBox) for c in board.childShapes()[1].childShapes()]
    print(f'BTT STEP: {len(parts)} components, {len(board.Solids)} solids, '
          f'{board.BoundBox}, {volume:.1f} mm^3; outline {outline.BoundBox.ZLength:.4f} mm')
    return parts


def terminal_axes(block):
    """Extract J67 head tops and J64 bore mouths. STEP splits some bores into halves."""
    axes = {}
    for face in block.Faces:
        surface = face.Surface
        if not isinstance(surface, Part.Cylinder) or abs(surface.Axis.z) < 0.999:
            continue
        if 2.1 < surface.Radius < 2.5:
            key = round(surface.Center.x, 3), round(surface.Center.y, 3)
            axes[key] = max(axes.get(key, 0), face.BoundBox.ZMax)
    assert len(axes) == 8, (block.BoundBox, axes)
    return axes


def check_terminals(tray, hood, parts):
    # Select by footprint, not the importer's component or face numbering.
    power, = [c for c, b in parts if b.YLength > 75]
    heater, = [c for c, b in parts if b.XLength > 39 and b.YLength < 11]
    for block, name, radius in ((power, 'J67', 3), (heater, 'J64', 2)):
        axes = terminal_axes(block)
        tools = [pin(x, y, z, radius, HEIGHT + 5 - z) for (x, y), z in axes.items()]
        if block is power:
            # Horizontal lug approach up to the leading edge of each clamp plate.
            wires = [Part.makeCylinder(3, 3.8 - LEFT + 15, V(LEFT - 15, y, z + 0.2), V(1, 0, 0))
                     for (_, y), z in axes.items()]
        else:
            # Use the eight actual front mouth centres, independent of screw pitch.
            front = block.BoundBox.YMin
            mouths = [w.BoundBox.Center for f in block.Faces for w in f.Wires
                      if isclose(w.BoundBox.YMin, front, abs_tol=0.001)
                      and w.BoundBox.YLength < 0.001 and 4 < w.BoundBox.XLength < 5]
            assert len(mouths) == 8, mouths
            wires = [Part.makeCylinder(1.75, p.y - FRONT + 10, p, V(0, -1, 0)) for p in mouths]
        for label, paths in (('drivers', tools), ('wires', wires)):
            gauge = Part.makeCompound(paths)
            clear(f'{name} {label} / tray', tray, gauge)
            clear(f'{name} {label} / hood', hood, gauge)
            bounds = gauge.BoundBox
            for component, b in parts:
                if bounds.intersect(b):
                    clear(f'{name} {label} / component {b}', component, gauge)
        print(f'{name}: 8 screwdriver paths (diameter {2 * radius} mm), 8 wire entries clear')
    # BTT omits the amber cover. Check a straight lift envelope, not a hinge sweep.
    clear('power guard removal', hood, box(-6, 6, SEAM - 1, 24.5, 82, HEIGHT))


def check_solid(name, shape, expected):
    assert not shape.isNull() and shape.isValid(), name
    assert len(shape.Solids) == 1 and shape.Volume > 0, name
    b = shape.BoundBox
    dims = (b.XLength, b.YLength, b.ZLength)
    assert all(isclose(a, b, abs_tol=0.001) for a, b in zip(dims, expected)), (name, dims)
    print(f'{name}: {dims[0]:.2f} x {dims[1]:.2f} x {dims[2]:.2f} mm, {shape.Volume:.1f} mm^3')


def clear(name, a, b):
    overlap = a.common(b).Volume
    assert abs(overlap) < 0.001, (name, overlap)


def check_fit(tray, hood, board, parts):
    clear('split line and registration', tray, hood)
    # The entire STEP fits inside the straight wall span and below the seam.
    # Only the four standoffs intrude here; test their actual neighbouring parts.
    bounds = board.BoundBox
    assert LEFT + WALL < bounds.XMin and bounds.XMax < RIGHT - WALL
    assert FRONT + 12.2 < bounds.YMin and bounds.YMax < BACK - 12.2
    assert FLOOR < bounds.ZMin and bounds.ZMax < SEAM
    check_terminals(tray, hood, parts)
    # Plug and heatsink allowances are checks only, not replacement PCB geometry.
    drivers = Part.makeCompound([box(x - 7.62, DRIVER_Y - 10.16, TOP, 15.24, 20.32, STACK) for x in DRIVERS])
    gap = hood.distToShape(drivers)[0]
    assert gap >= 5, gap
    # Measure open roof area directly over each heatsink, not the entire bank.
    for driver in drivers.Solids:
        b = driver.BoundBox
        roof = box(b.XMin, b.YMin, CEILING, b.XLength, b.YLength, ROOF)
        open_fraction = 1 - hood.common(roof).Volume / roof.Volume
        assert open_fraction > 0.5, (b, open_fraction)
        print(f'Driver at X={b.Center.x:.2f}: {open_fraction:.1%} open roof area')
    # Independent insertion gauges extend past both wall faces.
    for y, z, w, h in ((36.85, 3.5, 18, 11), (57.2, 1, 15, 6), (77.2, 1.65, 15, 9), (86.9, 0.75, 3, 3)):
        clear(f'edge plug at {y}', tray, box(159, y - w / 2, TOP + z - h / 2, 15, w, h))
    clear('D27 sight line', hood, pin(LED_X, LED_Y, TOP, 1.5, HEIGHT))
    wires = []
    for edge, entries in ((FRONT, FRONT_GATES), (BACK, REAR_GATES)):
        wires.extend(box(x - width / 2 + 1, edge - 14, GATE_LOW + 1, width - 2, 28, GATE_HIGH - GATE_LOW - 2)
                     for x, width in entries)
    for body in (tray, hood):
        clear('cable routes', body, Part.makeCompound(wires))
        clear('M5 fastener access', body, Part.makeCompound([pin(x, y, EAR_T, 5.5, HEIGHT) for x, y in EARS]))
    tip_z = HEIGHT + WASHER - LID_SCREW
    penetration = SEAM + LOCATOR_H - tip_z
    assert 5.7 <= penetration < INSERT_DEPTH, 'Choose lid screws to suit the new hood height'
    for x, y in BOSSES:
        screw = pin(x, y, tip_z, 1.5, LID_SCREW)
        clear('lid screw / hood', hood, screw)
        clear('lid screw / insert pocket', tray, screw)
    surface_z = board.childShapes()[0].BoundBox.ZMax
    for x, y in MOUNTS:
        screw = pin(x, y, 0, 1.5, surface_z)
        clear('PCB screw', tray, screw)
        head = pin(x, y, surface_z, 3, 3)
        for component, b in parts:
            if not (b.XMin - 4 <= x <= b.XMax + 4 and b.YMin - 4 <= y <= b.YMax + 4):
                continue
            if component.ShapeType == 'Shell':  # mounting artwork
                continue
            clear('PCB screw shank', component, screw)
            if b.ZMin < BOARD_Z:
                clear('PCB standoff', component, tray)
                assert component.distToShape(tray)[0] >= 0.5
            if head.BoundBox.intersect(b):
                # Treat the optional washer/head as a fit report, not shell geometry.
                overlap = head.common(component).Volume
                if overlap > 0.001:
                    print(f'WARNING: 6 mm screw head at ({x}, {y}) overlaps beta component '
                          f'{b} by {overlap:.2f} mm^3; verify on the physical board.')
    print(f'Driver-to-roof gap {gap:.2f} mm, space above PCB {CEILING - TOP:.2f} mm.')


def print_file(name, shape):
    mesh = MeshPart.meshFromShape(Shape=shape, LinearDeflection=0.05, AngularDeflection=0.1, Relative=False)
    file = OUT / (name + '.stl')
    mesh.write(str(file))
    readback = Mesh.Mesh(str(file))
    assert readback.isSolid() and readback.countComponents() == 1, name
    assert abs(readback.BoundBox.ZMin) < 0.001, name
    assert isclose(readback.Volume, shape.Volume, rel_tol=0.001), (name, readback.Volume)
    print(f'{name}: STL round trip, {readback.CountFacets} triangles, one closed mesh')


def build():
    doc = App.newDocument('XZ_Octopus')
    seats, tunnels, gates = cable_features()
    tray = make_part(doc, 'Tray', *tray_features(seats, tunnels, gates))
    hood = make_part(doc, 'Hood', *hood_features(gates))
    parts = references(doc)
    doc.recompute()
    tray_size = (WIDTH + SADDLE, DEPTH + 2 * (10 + EAR_R), SEAM + LOCATOR_H)
    hood_size = (WIDTH, DEPTH, HEIGHT - SEAM)
    check_solid('Tray', tray.Shape, tray_size)
    check_solid('Hood', hood.Shape, hood_size)
    check_fit(tray.Shape, hood.Shape, doc.OctopusPro.Shape, parts)
    assert doc.TerminalAccess.Shape.distToShape(doc.DriverVents.Shape)[0] >= 2
    assert doc.HeaterEntry.Shape.distToShape(doc.LoomSeats.Shape)[0] >= 2
    side = doc.SideVents.Shape
    # The slots and gates share Z levels but must not merge along a wall.
    gate_web = side.distToShape(doc.LoomCaps.Shape)[0]
    assert gate_web >= 2, f'Only {gate_web:.2f} mm between side vents and cable gates'
    bounds = side.BoundBox
    assert bounds.ZMin - SEAM >= 2 and CEILING - bounds.ZMax >= 2, 'Side vents too close to seam or roof'
    assert bounds.ZMax < min(doc.DriverVents.Shape.BoundBox.ZMin, doc.StatusVents.Shape.BoundBox.ZMin)
    print(f'Side openings: {side.Volume / (WALL + 2):.1f} mm^2, Z={bounds.ZMin:.1f}–{bounds.ZMax:.1f} mm; '
          f'gate web: {gate_web:.2f} mm; clearance above 22 mm plugs: {CEILING - TOP - 22:.2f} mm')
    # A lightweight cut-down tray to try the screw pattern and edge plugs first.
    rail = box(-2, -1, 0, RIGHT + 2, PCB_D + 2, 2).cut(box(10, 10, -1, PCB_W - 20, PCB_D - 20, 4))
    jig = unite([rail, box(PCB_W + 2.6, 22, 0, RIGHT - PCB_W - 2.6, 72, 26),
                 *(pin(x, y, 0, 4.5, BOARD_Z + 1) for x, y in MOUNTS)])
    gauge = tray.Shape.common(jig).removeSplitter()
    check_solid('FitGauge', gauge, (RIGHT + 2, PCB_D + 2, 26))
    print_file('FitGauge', gauge)
    print_file('Tray', tray.Shape)
    inverted = hood.Shape.copy()
    inverted.rotate(V(0, 0, 0), V(1, 0, 0), 180)
    inverted.translate(V(-LEFT, BACK, HEIGHT))
    print_file('Hood', inverted)
    target = str(OUT / 'XZ_Octopus.step')
    Part.export([tray, hood], target)
    imported = Part.read(target)
    assert imported.isValid() and len(imported.Solids) == 2
    assert isclose(imported.Volume, tray.Shape.Volume + hood.Shape.Volume, rel_tol=1e-5)
    doc.saveAs(str(OUT / 'XZ_Octopus.FCStd'))
    print('STEP round trip passed; saved XZ_Octopus.FCStd')


if __name__ == '__main__':
    build()
