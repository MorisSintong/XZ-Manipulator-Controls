"""Sculpted Z saddle. Run with the build123d interpreter as a module from repo root."""

from __future__ import annotations

import json
from math import isclose, sqrt

import numpy as np
from build123d import (
    Axis,
    Color,
    Compound,
    Face,
    GeomType,
    Plane,
    Shape,
    Solid,
    Wire,
    export_step,
    import_step,
)

from Hardware.CAD.Production.Frame import assembly_params as p

BACK, FRONT = p.HGH_X, p.SADDLE_X
BASE, LAND = p.SHELF, p.ELBOW_Z
DECK = LAND + 1.0  # height of the casting's indexing feet
RIM, TIP = p.SADDLE_R, p.BOOM_X[0] - p.FIT
HEAD = max(z for _, z in p.HGH_HOLES) + 6.0
SHOULDER = max(p.TIE_Z) + 2.0
HEAD_R, CAMBER, CAP_R = 19.5, 1.15, 95.0
NOSE_R, RAIL_R = 15.9, 1.65
CORNER, BREAK, LEAD = 4.0, 0.8, 0.5
BRIDGE_X, BRIDGE_Y = p.SCREW_X + 9.6, 12.55
COLLAR_DEPTH = p.T8_COLLAR + p.FIT
SETTING_D = 5.6  # Ø5.2 setting tool plus radial fit allowance
ACCESS_R = p.HGH.recess / 2 + LEAD
RUNOUT_SLOPE, RUNOUT_R = 0.22, 2.0
# The actual 2020 castings have two 4 mm wide, 1 mm proud indexing feet.
FOOT_HALF = 2.0 + p.FIT
SPOT_R = 3.7
STUB = 120.0


def _near(a: float, b: float) -> bool:
    return isclose(a, b, abs_tol=1e-5)


def _blank() -> Solid:
    # The L-section leaves full stock under both elbow seats.
    section = [(BACK, BASE), (TIP, BASE), (TIP, DECK), (FRONT, DECK),
               (FRONT, HEAD + 2), (BACK, HEAD + 2)]
    face = Face(Wire.make_polygon([(x, -RIM, z) for x, z in section]))
    body = Solid.extrude(face, (0, 2 * RIM, 0))
    profile = [(-RIM, BASE), (RIM, BASE), (RIM, SHOULDER), (HEAD_R, HEAD),
               (0, HEAD + CAMBER), (-HEAD_R, HEAD), (-RIM, SHOULDER)]
    side = Face(Wire.make_polygon([(BACK, y, z) for y, z in profile]))
    mold = Solid.extrude(side, (TIP - BACK, 0, 0))
    mold = mold.fillet(10, [e for e in mold.edges().filter_by(Axis.X) if _near(e.center().Z, SHOULDER)])
    mold = mold.fillet(CAP_R, [e for e in mold.edges().filter_by(Axis.X) if e.center().Z > HEAD + 1])
    mold = mold.fillet(CORNER, [e for e in mold.edges().filter_by(Axis.X) if _near(e.center().Z, HEAD)])
    body, = body.intersect(mold).solids()
    body = body.fillet(CORNER, [e for e in body.edges().filter_by(Axis.Z) if _near(e.center().X, TIP)])
    # The rounded nose backs up the 45° crown of the transverse flange seat.
    nose = Solid.make_cylinder(NOSE_R, DECK - BASE, Plane(origin=(p.ELBOW_X, 0, BASE)))
    body, = body.fuse(nose).clean().solids()
    body = body.fillet(CORNER, [e for e in body.edges().filter_by(Axis.Z)
                                if _near(e.center().X, TIP) and abs(e.center().Y) < RIM / 2])
    body = body.fillet(RAIL_R, [e for e in body.edges().filter_by(Axis.X) if _near(e.center().Z, BASE)])
    # Clear the square heel of each casting while preserving a radiused return.
    relief_y = 12.8
    clear = [(FRONT, LAND), (FRONT + 0.9, LAND), (FRONT + 2.9, DECK + 1),
             (FRONT + 2.9, DECK + 2), (FRONT, DECK + 2)]
    tool = Solid.extrude(Face(Wire.make_polygon([(x, relief_y, z) for x, z in clear])), (0, RIM, 0))
    tool = tool.fillet(0.5, [e for e in tool.edges().filter_by(Axis.Y) if e.center().Z < DECK + 0.1])
    tool = tool.fillet(0.3, [e for e in tool.edges() if _near(e.center().Y, relief_y)
                            and _near(e.center().X, FRONT)])
    body, = body.cut(tool, tool.mirror(Plane.XZ)).clean().solids()
    # The two seating tabs register against opposed ledges; the flare at the
    # bolt keeps the entire M5 grip on the original, lower plane.
    for sign in p.SIGNS:
        y = sign * p.ELBOW_Y
        slot = Solid.make_box(TIP - FRONT + 1, 2 * FOOT_HALF, DECK - LAND + 1,
                              Plane(origin=(FRONT, y - FOOT_HALF, LAND)))
        relief = Solid.make_cylinder(SPOT_R, DECK - LAND + 1, Plane(origin=(p.ELBOW_X, y, LAND)))
        groove = slot.fuse(relief).clean()
        groove = groove.fillet(2, [e for e in groove.edges().filter_by(Axis.Z)
                                    if FRONT < e.center().X < TIP])
        edges = [e for e in groove.edges().filter_by(Axis.X) if _near(e.center().Z, LAND)]
        groove = groove.fillet(p.FIT - 0.01, edges)
        body, = body.cut(groove).solids()
    body = body.clean()
    body = body.chamfer(BREAK, None, body.faces().filter_by(Axis.X).sort_by(Axis.X)[0].edges())
    body = body.chamfer(BREAK, None, [e for e in body.edges().filter_by(Axis.X)
                                       if _near(e.center().Z, DECK) and _near(abs(e.center().Y), RIM)])
    body = body.chamfer(BREAK, None, [e for e in body.edges() if e.center().Z > HEAD + 0.8
                                       and _near(e.center().X, FRONT) and abs(e.center().Y) < 1])
    body = body.chamfer(BREAK, None, [e for e in body.edges().filter_by(Axis.Y)
                                       if _near(e.center().Z, DECK) and _near(e.center().X, TIP)])
    finished, = body.solids()
    return finished


def _bridge(body: Solid) -> Solid:
    """Tie both elbow lands to the backing plate around the raised T8 seat."""
    bridge = Solid.make_box(BRIDGE_X - FRONT, 2 * BRIDGE_Y, p.T8_TOP - DECK,
                            Plane(origin=(FRONT, -BRIDGE_Y, DECK)))
    bridge = bridge.fillet(2.0, [e for e in bridge.edges().filter_by(Axis.Z)
                                 if _near(e.center().X, BRIDGE_X)])
    body, = body.fuse(bridge).clean().solids()
    return body


def _drill(x: float, y: float, z: float, d: float, length: float, *, axial: bool = False,
           entrance: float = LEAD) -> Solid:
    """Cylindrical gauge, plus a 45 degree lead at the inserting face."""
    direction = (1, 0, 0) if axial else (0, 0, 1)
    plane = Plane(origin=(x, y, z), z_dir=direction)
    bore = Solid.make_cylinder(d / 2, length, plane)
    if entrance:
        bore, = bore.fuse(Solid.make_cone(d / 2 + entrance, d / 2, entrance, plane)).solids()
    return bore


def _roof(x: float, y: float, z: float, d: float, length: float) -> Solid:
    """Tangential 45-degree crown on a transverse hole; no undersize chords."""
    t = d / (2 * sqrt(2))
    face = Face(Wire.make_polygon([(x + t, y - t, z), (x + 2*t, y, z), (x + t, y + t, z)]))
    return Solid.extrude(face, (0, 0, length))


def _front_lead(y: float, z: float, diameter: float) -> Solid:
    plane = Plane(origin=(FRONT - LEAD, y, z), z_dir=(1, 0, 0))
    return Solid.make_cone(diameter / 2, diameter / 2 + LEAD, LEAD, plane)


def _passage(y: float, z: float, diameter: float, depth: float) -> Solid:
    bore = _drill(p.SCREW_X, y, z, diameter, depth, entrance=0)
    tool, = bore.fuse(_roof(p.SCREW_X, y, z, diameter, depth)).clean().solids()
    return tool


def _insert_pilot(y: float) -> Solid:
    # Tangent relief opposite the roof: the first step from the shank grows
    # from 0.35 to 0.55 mm. The apex stays inside the 4.5 mm knurl envelope.
    radius = p.NUT.recess / 2
    reach = radius + p.LAYER
    tangent = radius * radius / reach
    half = sqrt(radius**2 - tangent**2)
    x, z = p.SCREW_X, p.T8_INSERT
    profile = Face(Wire.make_polygon([(x - tangent, y - half, z), (x - reach, y, z),
                                      (x - tangent, y + half, z)]))
    pilot = _passage(y, z, p.NUT.recess, p.NUT.depth)
    # Recess only the insert seats, leaving the bridge and both side ribs full height.
    setting = _passage(y, p.T8_INSERT_FACE, SETTING_D, p.T8_TOP - p.T8_INSERT_FACE)
    tool, = pilot.fuse(Solid.extrude(profile, (0, 0, p.NUT.depth)), setting).clean().solids()
    return tool


def _tool_access() -> Solid:
    # A straight Ø9 cut grazes the Ø22.2 flange cavity, leaving knife edges.
    # Widen its inner flank toward the plate so the two passages break through
    # at a blunt angle. Keep the counterbore and its mouth on the plate intact.
    y, z = min((y, z) for y, z in p.HGH_HOLES if y > 0)
    inner, outer = y - ACCESS_R, y + ACCESS_R
    low, high = z - ACCESS_R, z + ACCESS_R
    section = Face(Wire.make_polygon([(BRIDGE_X, inner, low), (BRIDGE_X, outer, low),
                                      (BRIDGE_X, outer, high), (BRIDGE_X, inner, high)]))
    section = section.fillet_2d(RUNOUT_R, [v for v in section.vertices() if _near(v.Y, inner)])
    length = BRIDGE_X - FRONT
    return Solid.extrude(section, (-length, -RUNOUT_SLOPE * length, 0))


def gantry() -> Solid:
    body = _bridge(_blank())
    access = _tool_access()
    collar_end = p.T8_FACE + COLLAR_DEPTH
    tools = [access, access.mirror(Plane.XZ),
             _passage(0, BASE, p.T8_FLANGE, p.T8_FACE - BASE),
             _passage(0, p.T8_FACE, p.T8_SHAFT, COLLAR_DEPTH),
             _passage(0, collar_end, p.T8_BORE, p.T8_TOP - collar_end)]
    for sign in p.SIGNS:
        tools += [_passage(sign*p.T8_Y, p.T8_FACE, p.NUT.diameter, p.NUT.grip),
                  _insert_pilot(sign*p.T8_Y),
                  _drill(p.ELBOW_X, sign*p.ELBOW_Y, BASE, p.ELBOW.diameter, p.ELBOW.grip, entrance=0),
                  _roof(p.ELBOW_X, sign*p.ELBOW_Y, BASE, p.ELBOW.diameter, p.ELBOW.grip)]
    for z in p.TIE_Z:
        tools += [_drill(BACK, p.TIE_Y, z, p.TIE.diameter, p.TIE.grip, axial=True),
                  _front_lead(p.TIE_Y, z, p.TIE.diameter)]
    for y, z in p.HGH_HOLES:
        tools += [_drill(BACK, y, z, p.HGH.diameter, p.HGH.grip, axial=True),
                  _drill(BACK + p.HGH.grip, y, z, p.HGH.recess, p.HGH.depth, axial=True, entrance=0),
                  _front_lead(y, z, p.HGH.recess)]
    result = body.cut(*tools).clean()
    if not result.is_valid or len(result.solids()) != 1:
        raise ValueError(f'Invalid gantry: {len(result.solids())} solids')
    part, = result.solids()
    # Chamfer the complete tangent perimeter including the roof, not just
    # the circular portion. Keep the full shoulder beneath both inserts.
    seats = [e for e in part.edges().filter_by(GeomType.CIRCLE) if _near(e.center().Z, BASE)
             and (_near(e.radius, p.T8_FLANGE / 2) or _near(e.radius, p.ELBOW.diameter / 2))]
    part, = part.chamfer(LEAD, None, seats).solids()
    seat = p.T8_FACE - p.T8_THICKNESS
    grip = p.T8_INSERT - seat
    assert p.NUT.grip >= max(p.WALL, COLLAR_DEPTH)
    assert BRIDGE_Y - p.T8_Y - SETTING_D / 2 >= p.WALL
    assert min(p.NUT.depth, p.M3X8_MIN - grip) >= 2.5 - 1e-5
    assert seat + p.M3X10_MAX + 0.5 < HEAD
    for sign in p.SIGNS:
        y = sign*p.T8_Y
        # The setting tool and longer screw both exit through the open pocket.
        gauge = _drill(p.SCREW_X, y, p.T8_INSERT_FACE, SETTING_D - 2 * p.FIT,
                       HEAD - p.T8_INSERT_FACE, entrance=0)
        assert not part.intersect(gauge).solids()
        # Both diameters must pass their entire design depth, with solid
        # shoulder stock between the shank and the nominal pilot diameter.
        shank = _passage(y, p.T8_FACE, p.NUT.diameter, p.NUT.grip)
        pilot = _drill(p.SCREW_X, y, p.T8_INSERT, p.NUT.recess, p.NUT.depth, entrance=0)
        assert not part.intersect(shank).solids() and not part.intersect(pilot).solids()
        ring = _drill(p.SCREW_X, y, p.T8_FACE, p.NUT.recess, p.NUT.grip, entrance=0)
        assert not ring.cut(shank, part).solids()
    for y, z in p.HGH_HOLES:
        gauge = _drill(FRONT, y, z, 2 * ACCESS_R, BRIDGE_X - FRONT, axial=True, entrance=0)
        assert not part.intersect(gauge).solids()
    part.label = 'ZGantry'
    part.color = Color(0.13, 0.51, 0.62)
    return part


def _mates() -> list[Shape]:
    from Hardware.CAD.Archive.Redesign_Legacy.build_redesign import place_stock

    colors = {'6709K12': (0.39, 0.46, 0.54), 'Angle Bracket': (0.77, 0.80, 0.84),
              'T8 Screw nut': (0.84, 0.57, 0.22), '20x20_': (0.50, 0.56, 0.64)}
    mates: list[Shape] = []
    raw: dict[str, Shape] = {}
    for item in json.loads(p.AUDIT.read_text(encoding='utf-8'))['parts']:
        file = item['file']
        if not file.startswith(tuple(colors)):
            continue
        key = next(k for k in colors if file.startswith(k))
        if file not in raw:
            raw[file] = import_step(p.source_step(file))
        mate = place_stock(raw[file], file, np.array(item['matrix']))
        if key == '20x20_':
            end = min(mate.faces().filter_by(Axis.Y), key=lambda face: face.center().Y)
            mate = Solid.extrude(end, (0, STUB, 0))
        mate.color = Color(*colors[key])
        mate.label = f"{key} {item['idx']}"
        mates.append(mate)
    assert len(mates) == 5
    return mates


def main() -> None:
    from Hardware.CAD.Archive.Redesign_Legacy.build_redesign import export_part

    part = gantry()
    mates = _mates()
    screw = Solid.make_cylinder(p.SCREW_R, HEAD - BASE + 2, Plane(origin=(p.SCREW_X, 0, BASE - 1)))
    screw.label = 'Leadscrew OD'
    for mate in [*mates, screw]:
        overlap = part.intersect(mate)
        volume = sum(s.volume for s in overlap.solids()) if overlap else 0.0
        print(f'{mate.label}: {volume:.9f} mm³')
        assert volume <= p.INTERFERENCE_MM3
    export_part('ZGantry', part)
    preview = Compound(children=[part, *mates], label='Z saddle and mating hardware')
    if not export_step(preview, p.ROOT / 'zgantry_v2_mated.step'):
        raise OSError('Mated STEP export failed')


if __name__ == '__main__':
    main()
