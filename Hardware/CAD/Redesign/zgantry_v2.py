"""Sculpted Z saddle. Run with the build123d interpreter as a module from repo root."""

from __future__ import annotations

import json
from math import isclose, sqrt

import numpy as np
from build123d import (
    Axis,
    Color,
    Compound,
    Edge,
    Face,
    GeomType,
    Plane,
    Shape,
    Solid,
    Wire,
    export_step,
    import_step,
)

from Hardware.CAD.Redesign import assembly_params as p
from Hardware.CAD.Redesign.audit_baseline import transform_shape

BACK, FRONT = p.HGH_X, p.SADDLE_X
BASE, LAND = p.SHELF, p.ELBOW_Z
DECK = p.T8_FACE + p.NUT.grip
RIM, TIP = p.SADDLE_R, p.BOOM_X[0] - p.FIT
HEAD = max(z for _, z in p.HGH_HOLES) + 6.0
SHOULDER = max(p.TIE_Z) + 2.0
HEAD_R, CAMBER, CAP_R = 19.5, 1.15, 95.0
NOSE_R, RAIL_R = 15.9, 1.65
CORNER, ROOT, BREAK, LEAD = 4.0, 3.8, 0.8, 0.5
RIB, TOE, CROWN = 8.4, TIP - 3.6, HEAD - 16.0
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
    relief_y = RIB + ROOT + 0.6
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


def _arch(body: Solid) -> Solid:
    # One curved bridge, blended at both roots, then opened into two webs.
    def at(x: float, z: float) -> tuple[float, float, float]:
        return (x, -RIB - ROOT, z)

    base, start = at(FRONT, DECK), at(FRONT, CROWN)
    shoulder, toe = at(FRONT + 3.0, CROWN), at(TOE, DECK + 3.2)
    foot = at(TOE, DECK)
    outline = Wire([Edge.make_line(base, start), Edge.make_line(start, shoulder),
                    Edge.make_bezier(shoulder, at(FRONT + 4, CROWN - 18), at(TOE - 8, DECK + 8), toe),
                    Edge.make_line(toe, foot), Edge.make_line(foot, base)])
    rib = Solid.extrude(Face(outline), (0, 2 * (RIB + ROOT), 0))
    rib = rib.fillet(1.5, [e for e in rib.edges().filter_by(Axis.Y)
                           if e.center().X > FRONT and e.center().Z > DECK])
    body, = body.fuse(rib).clean().solids()
    ends = [e for e in body.edges().filter_by(Axis.Y)
            if (_near(e.center().X, FRONT) and _near(e.center().Z, CROWN))
            or (_near(e.center().X, TOE) and _near(e.center().Z, DECK))]
    body, = body.fillet(1.2, ends).solids()
    # Mill the two concave blends as a single negative; their run-outs are
    # clipped by the curved web rather than by an arbitrary flat termination.
    tool = Solid.make_box(TIP - FRONT + 1, RIM - RIB + 1, HEAD - DECK + 1,
                          Plane(origin=(FRONT, RIB, DECK)))
    edges = [e for e in tool.edges() if _near(e.center().Y, RIB)
             and (_near(e.center().X, FRONT) or _near(e.center().Z, DECK))]
    tool = tool.fillet(ROOT, edges)
    body, = body.cut(tool, tool.mirror(Plane.XZ)).clean().solids()
    r = p.T8_SHAFT / 2
    opening = Solid.make_box(TIP - p.SCREW_X + 1, 2 * r, HEAD - DECK,
                             Plane(origin=(p.SCREW_X, -r, DECK)))
    barrel = Solid.make_cylinder(r, HEAD - DECK, Plane(origin=(p.SCREW_X, 0, DECK)))
    body, = body.cut(opening.fuse(barrel).clean()).clean().solids()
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


def gantry() -> Solid:
    body = _arch(_blank())
    flange_depth = p.T8_FACE - BASE
    tools = [_drill(p.SCREW_X, 0, BASE, p.T8_FLANGE, flange_depth, entrance=0),
             _drill(p.SCREW_X, 0, p.T8_FACE, p.T8_SHAFT, p.NUT.grip, entrance=0),
             _roof(p.SCREW_X, 0, p.T8_FACE, p.T8_SHAFT, p.NUT.grip),
             _roof(p.SCREW_X, 0, BASE, p.T8_FLANGE, flange_depth)]
    for sign in p.SIGNS:
        tools += [_roof(p.SCREW_X, sign*p.T8_Y, p.T8_FACE, p.NUT.diameter, p.NUT.grip),
                  _drill(p.SCREW_X, sign*p.T8_Y, p.T8_FACE, p.NUT.diameter, p.NUT.grip),
                  _drill(p.ELBOW_X, sign*p.ELBOW_Y, BASE, p.ELBOW.diameter, p.ELBOW.grip, entrance=0),
                  _roof(p.ELBOW_X, sign*p.ELBOW_Y, BASE, p.ELBOW.diameter, p.ELBOW.grip)]
    for z in p.TIE_Z:
        tools += [_drill(BACK, p.TIE_Y, z, p.TIE.diameter, p.TIE.grip, axial=True),
                  _front_lead(p.TIE_Y, z, p.TIE.diameter)]
    for y, z in p.HGH_HOLES:
        tools += [_drill(BACK, y, z, p.HGH.diameter, p.HGH.grip, axial=True),
                  _drill(BACK + p.HGH.grip, y, z, p.HGH.recess, p.HGH.depth, axial=True, entrance=0),
                  _drill(FRONT, y, z, p.HGH.recess + 2*LEAD, ROOT + 1, axial=True, entrance=0),
                  _front_lead(y, z, p.HGH.recess)]
    result = body.cut(*tools).clean()
    if not result.is_valid or len(result.solids()) != 1:
        raise ValueError(f'Invalid gantry: {len(result.solids())} solids')
    part, = result.solids()
    # Chamfer the complete tangent perimeter including the roof, not just
    # the circular portion. The blind nut pilots retain their nominal depth.
    seats = [e for e in part.edges().filter_by(GeomType.CIRCLE) if _near(e.center().Z, BASE)
             and (_near(e.radius, p.T8_FLANGE / 2) or _near(e.radius, p.ELBOW.diameter / 2))]
    part, = part.chamfer(LEAD, None, seats).solids()
    part.label = 'ZGantry'
    part.color = Color(0.13, 0.51, 0.62)
    return part


def _mates() -> list[Shape]:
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
            raw[file] = import_step(p.CAD / file)
        mate = transform_shape(raw[file], np.array(item['matrix']))
        if key == '20x20_':
            end = min(mate.faces().filter_by(Axis.Y), key=lambda face: face.center().Y)
            mate = Solid.extrude(end, (0, STUB, 0))
        mate.color = Color(*colors[key])
        mate.label = f"{key} {item['idx']}"
        mates.append(mate)
    assert len(mates) == 5
    return mates


def main() -> None:
    from Hardware.CAD.Redesign.build_redesign import export_part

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
