"""Build the full assembly in FullAsm coordinates; STLs are bed-down.

Run theta_head_v2 first to supply the seven installed head STEPs. Use
--assembly-only to reuse all locked exports without regenerating any part.
"""

from __future__ import annotations

import argparse
import json
from copy import deepcopy
from itertools import combinations, product
from math import isclose
from pathlib import Path

import numpy as np
import trimesh
from build123d import (
    Axis,
    Compound,
    Face,
    Plane,
    Shape,
    Solid,
    Wire,
    export_step,
    export_stl,
    import_step,
)

from Hardware.CAD.Production.Frame import assembly_params as p
from Hardware.CAD.Production.Frame.audit_baseline import transform_shape


# Solid tools use absolute extents. Corresponding holes on opposite parts always
# use the same coordinates, rather than a chain of translated local sketches.
def box(x0: float, x1: float, y0: float, y1: float, z0: float, z1: float) -> Solid:
    return Solid.make_box(x1-x0, y1-y0, z1-z0, Plane(origin=(x0, y0, z0)))


def zhole(x: float, y: float, z0: float, z1: float, d: float) -> Solid:
    return Solid.make_cylinder(d/2, z1-z0, Plane(origin=(x, y, z0)))


def xhole(x0: float, x1: float, y: float, z: float, d: float) -> Solid:
    return Solid.make_cylinder(d/2, x1-x0, Plane(origin=(x0, y, z), z_dir=(1, 0, 0)))


def xz(y0: float, y1: float, *points: tuple[float, float]) -> Solid:
    face = Face(Wire.make_polygon([(x, y0, z) for x, z in points]))
    return Solid.extrude(face, (0, y1-y0, 0))


def xy(z0: float, z1: float, *points: tuple[float, float]) -> Solid:
    face = Face(Wire.make_polygon([(x, y, z0) for x, y in points]))
    return Solid.extrude(face, (0, 0, z1-z0))


def reflected(half: Solid) -> tuple[Solid, Solid]:
    return half, half.mirror(Plane.XZ)


def finish(base: Solid | Compound, additions: list[Solid], cuts: list[Solid]) -> Solid:
    blank = base.fuse(*additions) if additions else base
    result = blank.cut(*cuts).clean()
    solids = result.solids()
    if len(solids) != 1 or not result.is_valid:
        raise ValueError(f'Invalid part: {len(solids)} solids, volumes {[s.volume for s in solids]}')
    return solids[0]


def slot_key(z0: float, z1: float) -> Solid:
    return box(-p.SLOT_R, p.SLOT_R, p.SLOT_TIP, p.POST_R+p.FIT+0.5, z0, z1)


def z_stepper() -> Solid:
    r, bore = p.COLLAR_R, p.POST_R+p.FIT
    lo, hi = p.COLLAR_LOW, p.COLLAR_HIGH
    z, x = p.Z_FLANGE, p.SCREW_X
    deck = z + p.Z_MOTOR.grip
    # The fourth side doglegs around the rail. A straight front wall through
    # the 4040 slot would intersect the guide for the entire collar height.
    front = 39.25
    blank = box(-r, r, -r, r, lo, hi)
    # Cut the bore first so it cannot erase the inward-facing slot tongues.
    shell = blank.fuse(box(r, front, -r, r, lo, hi)).cut(
        box(-bore, bore, -bore, bore, lo-1, hi+1),
        box(p.POST_R, p.RAIL_X[1]+p.FIT, -p.RAIL_RELIEF, p.RAIL_RELIEF, lo-1, hi+1),
    )
    additions = [
        *reflected(slot_key(lo, p.CLAMP_Z-6)),
        *reflected(slot_key(p.CLAMP_Z+6, hi)),
        box(front, x+23, -r, r, z, deck),
        *reflected(xz(21.6, r, (front, lo), (front+2, lo), (x+23, z-0.5),
                      (x+23, hi), (front, hi))),
        # Perimeter and spokes support the inverted print; no extra grip at pads.
        box(x+21.6, x+23.4, -r, r, deck, hi),
        *reflected(box(front, x+22, 9, 11, deck, hi)),
        # Continuous reinforcing hoop instead of ribs tangent to the pilot.
        # Its inner radius is one full four-line wall outside the pilot.
        zhole(x, 0, deck, hi, p.Z_PILOT+4*p.WALL),
    ]
    cuts = [
        zhole(x, 0, z-1, deck, p.Z_PILOT),
        zhole(x, 0, deck, hi+1, p.Z_PILOT+2*p.WALL),
    ]

    def radial(side: int, start: float, end: float, diameter: float) -> Solid:
        return Solid.make_cylinder(diameter/2, end-start, Plane(
            origin=(0, side*start, p.CLAMP_Z), z_dir=(0, side, 0)))

    for side in p.SIGNS:
        cuts.extend([radial(side, bore-1, bore+p.CLAMP.grip, p.CLAMP.diameter),
                     radial(side, bore+p.CLAMP.grip, r+1, p.CLAMP.recess)])
        for dx in (-4, 4):
            y = side*18.8
            cuts.append(box(x+dx-2, x+dx+2, y-2, y+2, z-1, hi+1))
    cuts.extend(zhole(x+u, v, z-1, hi+1, p.Z_MOTOR.diameter) for u,v in p.MOTOR_HOLES)
    return finish(shell, additions, cuts)


def top_cap() -> Solid:
    z, top, x = p.POST_TOP, p.CAP_TOP, p.SCREW_X
    outside = p.POST_R+p.FIT
    lid = xy(z, top, (-20,-20), (-16,-24), (x+8,-24), (x+14,-18),
             (x+14,18), (x+8,24), (-16,24), (-20,20))
    additions = [
        *reflected(box(-6, outside+3.8, outside, 24, z-17, z)),
        *reflected(slot_key(z-17, z)),
        *reflected(box(outside, 24, p.RAIL_RELIEF, 21, z-17, z)),
        # The moving HGH body reaches z=144.26; only outboard fins descend below it.
        *reflected(xz(p.HGH_HALF+0.6, 24, (23, z-17), (27,z-17), (48,z), (23,z))),
    ]
    cuts = [box(p.RAIL_X[0], p.RAIL_X[1]+1, -p.RAIL_RELIEF, p.RAIL_RELIEF, z-1, p.RAIL_TOP+1),
            zhole(x,0,z-1,top+1,22)]
    cuts.extend(zhole(u,v,z-1,top+1,p.COLUMN.diameter) for u,v in p.POST_TAPS)
    for y in p.BEARING_Y:
        cuts.extend([zhole(x,y,z-1,top+1,p.BEARING_BASE.diameter),
                     zhole(x,y,z-1,top-p.BEARING_BASE.grip,8.8)])
    return finish(lid, additions, cuts)


def bearing_holder() -> Solid:
    z, x = p.CAP_TOP, p.SCREW_X
    ledge = z+p.BEARING.grip
    top = ledge+p.SEAT_H
    rim = p.SEAT_D/2+2.25
    flange = xy(z, ledge, (x-13.3,-11),(x-6,-23.5),(x+6,-23.5),(x+13.3,-11),
                (x+13.3,11),(x+6,23.5),(x-6,23.5),(x-13.3,11))
    cuts = [zhole(x,0,z-1,top+1,p.BEARING_BORE), zhole(x,0,ledge,top+1,p.SEAT_D),
            # Open the hoop but keep the shoulder continuous; opposite slit is
            # shorter so both arms remain rooted in the bolting flange.
            box(x+8,x+rim+1,-0.55,0.55,ledge,top+1),
            box(x-rim-1,x-8,-0.55,0.55,ledge+2,top+1)]
    cuts.extend(zhole(x,y,z-1,ledge+1,p.BEARING.diameter) for y in p.BEARING_Y)
    return finish(flange, [zhole(x,0,ledge,top,2*rim)], cuts)


def x_stepper() -> Solid:
    x, y, z = p.X_FLANGE, p.X_AXIS_Y, p.X_AXIS_Z
    end = x+p.X_MOTOR.grip
    rear = p.HGH_X-p.FIT-p.FORK
    joint = -p.SADDLE_R
    plate = box(x, end, y-23, joint, z-24, z+24)
    additions = [
        # 2 mm bridge in the gap between the motor and the saddle.
        box(rear, x, joint-2, joint, z-24, z+24),
        xy(z-24,z-21.5,(rear,joint),(x,joint-25),(x,joint)),
        xy(z+22.3,z+24,(rear,joint),(x,joint-25),(x,joint)),
    ]
    for start in (rear, p.SADDLE_X+p.FIT):
        additions.append(box(start, start+p.FORK, joint, p.TIE_Y+4.5, p.TIE_Z[0]-5, p.TIE_Z[1]+5))
    cuts = [xhole(x-1,end+1,y,z,p.X_PILOT)]
    cuts.extend(xhole(x-1,end+1,y+u,z+v,p.X_MOTOR.diameter) for u,v in p.MOTOR_HOLES)
    cuts.extend(xhole(rear-1,p.SADDLE_X+p.FIT+p.FORK+1,p.TIE_Y,h,p.TIE.diameter) for h in p.TIE_Z)
    for sign in p.SIGNS:
        for v in (-4,4):
            mid = y+sign*17
            cuts.append(box(x-1,end+1,mid-3,mid+3,z+v-2,z+v+2))
    return finish(plate, additions, cuts)


def carriage() -> Solid:
    a, z, deck = p.X_BLOCK_FACE, p.PAYLOAD_Z, p.DECK_TOP
    wall = a+p.MGN.grip+p.MGN.depth
    y0, y1 = p.TAB_Y[0]-5.5, p.TAB_Y[1]+5.5
    floor, seat = p.BELT_FLOOR, p.BELT_SEAT
    bridge = p.X_BLOCK_TOP+p.FIT
    # Continuous side-print silhouette: bridge clears both MGN block and rail,
    # then steps DOWN over the 2020 rather than cutting into the extrusion.
    heel = p.BELT_X+9+p.FIT
    ramp_end = p.X_BLOCK_MIN-p.FIT
    shelf = xz(y0,y1,(p.BELT_X-9,floor),(heel+1,floor),(ramp_end,bridge),
               (a,bridge),(a,deck),(wall,deck),(wall,bridge+3),(ramp_end-1,bridge+3),
               (heel,seat),(p.BELT_X-9,seat))
    base = xy(z,deck,(a,y0),(152,y0),(164,88.23),(164,105.23),(150,119.23),
              (150,137),(a,137))
    # Grow the second rib diagonally from the wall at 45° in the print
    # direction. A constant-Y fin here would start as a horizontal shelf.
    rib = xz(90.8,104,(wall,deck),(wall+10,deck),(wall,33))
    mask = xy(deck,33,(wall,90.8),(wall+10,100.8),(wall+10,104),(wall,94))
    diagonal, = rib.intersect(mask).solids()
    additions = [shelf, box(a,wall,y1,137,deck,23),
                 # Keep the entire toe on the deck, inside the corner chamfer.
                 xz(y0,y0+4,(wall,deck),(150,deck),(150,deck+p.WALL),(wall,40)), diagonal]
    cuts = [
        zhole(*p.NEMA11,z-1,deck+1,p.NEMA11_BORE),
        zhole(*p.NEMA11,z+2,deck+1,p.NEMA11_D),
        zhole(*p.SPINDLE,z-1,deck+1,p.SPINDLE_BORE),
        zhole(*p.SPINDLE,z+p.CUP.grip,deck+1,p.SPINDLE_D),
    ]
    for y,h in product(p.X_BLOCK_Y,p.X_BLOCK_Z):
        cuts.extend([xhole(a-1,a+p.MGN.grip,y,h,p.MGN.diameter),
                     xhole(a+p.MGN.grip,wall+1,y,h,p.MGN.recess)])
    for u,v in product(p.SIGNS,repeat=2):
        x, y = p.NEMA11[0]+p.NEMA11_R*u,p.NEMA11[1]+p.NEMA11_R*v
        cuts.extend([zhole(x,y,z-1,deck+1,p.PAYLOAD.diameter),
                     zhole(x,y,z-1,deck-p.PAYLOAD.grip,p.PAYLOAD.recess)])
    cuts.extend(zhole(x,y,z-1,deck+1,p.CUP.diameter) for x,y in p.CUP_HOLES)
    cuts.extend(zhole(x,y,floor-1,seat+1,p.BELT.diameter) for x,y in product(p.TAB_X,p.TAB_Y))
    return finish(base, additions, cuts)


def tab() -> Solid:
    y, z, x = p.TAB_Y[0], p.BELT_SEAT, p.BELT_X
    roof = z+p.BELT_DEPTH
    # Open the groove into the inner sector of each screw hole, rather than
    # leaving a 0.3 mm lip. The outer arcs bear over the full 3 mm grip.
    half = p.TAB.diameter/2+p.WALL
    relief = p.TAB_PITCH/2-p.TAB.diameter/4
    plate = box(x-9,x+9,y-half,y+half,z,z+p.TAB.grip).cut(
        box(x-relief,x+relief,y-half-1,y+half+1,z-1,roof))
    teeth = []
    for offset in (-p.BELT_PITCH,0,p.BELT_PITCH):
        mid = y+offset
        span = p.BELT_WIDTH-2*p.FIT
        profile = [(x-span/2,mid+d,roof+h) for d,h in ((-0.5,0),(-0.15,-0.35),(0.15,-0.35),(0.5,0))]
        teeth.append(Solid.extrude(Face(Wire.make_polygon(profile)),(span,0,0)))
    return finish(plate, teeth, [zhole(u,y,z-1,z+p.TAB.grip+1,p.TAB.diameter) for u in p.TAB_X])


def encoder(cfg: p.Encoder) -> Solid:
    # Design in board coordinates. Local Z is absolute axial position on either
    # motor, so the specified magnet gap does not depend on enclosure thickness.
    rear = cfg.rear
    intermediate = p.Z_REAR_STEP[1] if cfg is p.ENC_Z else 0.0
    shoulder = cfg.end-rear.grip-intermediate
    rear_bottom = shoulder-rear.depth
    board_bottom = cfg.seat-cfg.board.grip
    bottom = min(rear_bottom,board_bottom)
    web = bottom+3.4
    plate = xy(bottom,web,(-20.5,-16),(-16,-20.5),(16,-20.5),(20.5,-16),
               (20.5,16),(16,20.5),(-16,20.5),(-20.5,16))
    additions = []
    # Routed connector opening clears the solder pads and exits the perimeter.
    cuts = [box(-21,4,-4.8,4.8,bottom-1,web+1)]
    for u,v in p.MOTOR_HOLES:
        additions.append(zhole(u,v,web,cfg.end,9.6))
        cuts.extend([zhole(u,v,bottom-1,cfg.end+1,rear.diameter),
                     zhole(u,v,bottom-1,shoulder,rear.recess)])
        if intermediate:
            cuts.append(zhole(u,v,shoulder,cfg.end-rear.grip,p.Z_REAR_STEP[0]))
        if rear_bottom > bottom:
            cuts.append(zhole(u,v,bottom-1,rear_bottom,8.0))
    for u,v in p.PCB_PADS:
        additions.append(zhole(u,v,web,cfg.seat,6.8))
        cuts.append(zhole(u,v,bottom-1,cfg.seat+1,cfg.board.diameter))
        if board_bottom > bottom:
            cuts.append(zhole(u,v,bottom-1,board_bottom,6.8))
    body = finish(plate, additions, cuts)
    if cfg is p.ENC_Z:
        return body.translate((p.SCREW_X,0,0))
    return body.rotate(Axis.Z,-90).rotate(Axis.Y,90).translate((0,p.X_AXIS_Y,p.X_AXIS_Z))


def designs() -> dict[str, Solid]:
    from Hardware.CAD.Archive.Redesign_Legacy import xcarriage_v2
    from Hardware.CAD.Production.Frame import (
        encoders_v2,
        xidler_v2,
        xstepper_v2,
        zgantry_v2,
        zstepper_v2,
        ztop_v2,
    )

    return {
        'ZGantry': zgantry_v2.gantry(),
        'Z-StepperMount': zstepper_v2.z_stepper(),
        'ZaxisTopMount': ztop_v2.top_cap(),
        'X-StepperMount': xstepper_v2.x_stepper(),
        'X-Carriage': xcarriage_v2.carriage(),
        'tabs': xcarriage_v2.tab(),
        'Encoder-Housing-z': encoders_v2.encoder_z(),
        'Encoder-Housing-x': encoders_v2.encoder_x(),
        'X-Idler-Housing': xidler_v2.idler_housing(),
        'X-Idler-Slider': xidler_v2.idler_slider(),
    }


def instances(parts: dict[str, Solid]) -> dict[str, Solid]:
    """Use fresh designs where supplied, otherwise the locked world-coordinate STEP."""
    installed: dict[str, Solid] = {}
    for name in p.BED_FACE:
        if name in parts:
            installed[name] = parts[name]
        else:
            (installed[name],) = import_step(p.part_root(name) / 'parts' / f'{name}.step').solids()
    # XCAF coalesces shared geometry into one product, losing one keeper's label.
    installed['tabs-2'] = deepcopy(installed['tabs']).translate((0, p.TAB_Y[1] - p.TAB_Y[0], 0))
    return installed


def place_stock(raw: Shape, name: str, matrix: np.ndarray) -> Shape:
    """Apply the redesign's nut flip to the original FullAsm occurrence once."""
    shape = transform_shape(raw, matrix)
    if name == 'T8 Screw nut.stp':
        # The original lower flange face at SHELF becomes the new upper face.
        hinge = Axis((p.SCREW_X, 0, p.SHELF), (1, 0, 0))
        shape = shape.rotate(hinge, 180).translate((0, 0, p.T8_FACE - p.SHELF))
    return shape


def purchased(*, screw_envelope: bool = False) -> dict[str, Shape]:
    """Repeat the audited occurrence transforms, not stale custom geometry."""
    result: dict[str, Shape] = {}
    raw: dict[str, Shape] = {}
    for item in json.loads(p.AUDIT.read_text(encoding='utf-8'))['parts']:
        if (item['is_custom'] and item['file'] != 'Z-Rod-Bearing.stp') or not item['solids']:
            continue
        name = item['file']
        key = f"{item['idx']:02}-{Path(name).stem}"
        if screw_envelope and name.startswith('97783A180'):
            result[key] = zhole(p.SCREW_X, 0, item['bbox_min'][2], item['bbox_max'][2], 2*p.SCREW_R)
            continue
        if name not in raw:
            raw[name] = import_step(p.source_step(name))
        matrix = np.array(item['matrix'])
        if name.startswith('AS5600'):
            if matrix[2,2] > 0.99:
                matrix[:3,3] = (p.SCREW_X,0,p.ENC_Z.pcb_face)
            else:
                matrix[:3,3] = (p.ENC_X.pcb_face,p.X_AXIS_Y,p.X_AXIS_Z)
        shape = place_stock(raw[name], name, matrix)
        if name.startswith('4040 '):
            # Sweep the actual end section with its four corner holes, slot
            # lips and core. No seam or superimposed second extrusion.
            end = max(shape.faces().filter_by(Axis.Z), key=lambda f: f.center().Z)
            shape = Solid.extrude(end,(0,0,p.POST_BOTTOM-p.POST_TOP))
            expected = item['volume_mm3']*(p.POST_TOP-p.POST_BOTTOM)/item['size'][2]
            if not shape.is_valid or not isclose(shape.volume,expected,rel_tol=1e-6):
                raise ValueError('Extrusion profile does not match the audited 4040')
        result[key] = shape
    return result


def bed_down(part: Solid, face: str) -> Solid:
    rotations = {'-X': (Axis.Y,-90), '+X': (Axis.Y,90), '-Y': (Axis.X,90),
                 '+Y': (Axis.X,-90), '+Z': (Axis.X,180)}
    oriented = part.rotate(*rotations[face]) if face != '-Z' else part
    return oriented.translate(-oriented.bounding_box().min)


def checked_step(solid: Solid, step: Path) -> None:
    if not export_step(solid, step):
        raise OSError(step)
    loaded = import_step(step)
    bb = solid.bounding_box()
    if (not loaded.is_valid or len(loaded.solids()) != 1
            or not isclose(loaded.volume,solid.volume,rel_tol=1e-6)
            or not np.allclose(tuple(loaded.bounding_box().size),tuple(bb.size),atol=1e-5)):
        raise ValueError(f'{step}: STEP round-trip mismatch')


def export_part(name: str, solid: Solid) -> None:
    root = p.part_root(name)
    orientation = p.BED_FACE[name]
    oriented = bed_down(solid,orientation)
    checked_step(solid,root/'parts'/f'{name}.step')
    checked_step(oriented,root/'parts_print'/f'{name}_print.step')
    bb = solid.bounding_box()
    stl = root/'parts'/f'{name}.stl'
    if not export_stl(oriented,stl,tolerance=0.05,angular_tolerance=0.1):
        raise OSError(stl)
    mesh = trimesh.load_mesh(stl)
    if (not mesh.is_watertight or not mesh.is_winding_consistent or mesh.volume <= 0
            or not isclose(mesh.volume,solid.volume,rel_tol=0.002)):
        raise ValueError(f'{name}: STL volume {mesh.volume}, watertight={mesh.is_watertight}, '
                         f'winding={mesh.is_winding_consistent}')
    print(f'{name}: valid={solid.is_valid} solids={len(solid.solids())} '
          f'V={solid.volume:.3f} mm³ mass={solid.volume*p.PLA_G_CM3/1000:.3f} g '
          f'box={bb.min}..{bb.max} bed={orientation}',flush=True)


def check_interference(printed: dict[str, Solid], stock: dict[str, Shape]) -> None:
    """At the original pose. The screw OD envelope bounds all thread crests."""
    candidates = {**printed, **stock}
    for key, shape in stock.items():
        if '97783A180' in key:
            bounds = shape.bounding_box()
            candidates[key] = zhole(p.SCREW_X,0,bounds.min.Z,bounds.max.Z,2*p.SCREW_R)
    limits = {name: obj.bounding_box() for name,obj in candidates.items()}
    errors = []
    for a,b in combinations(candidates,2):
        if a not in printed and b not in printed:
            continue
        left,right = limits[a],limits[b]
        if any(hi <= lo+1e-6 for hi,lo in zip(left.max,right.min)) or any(
                hi <= lo+1e-6 for hi,lo in zip(right.max,left.min)):
            continue
        common = candidates[a].intersect(candidates[b])
        volume = sum(s.volume for s in common.solids()) if common else 0
        if volume > p.INTERFERENCE_MM3:
            errors.append((a,b,volume))
    if errors:
        raise ValueError(f'Nominal interference (mm³): {errors}')


def export_assembly(parts: dict[str, Solid]) -> None:
    printed, stock = instances(parts), purchased()
    check_interference(printed,stock)
    assembly = {**printed,**stock}
    for name, shape in assembly.items():
        shape.label = name
    target = p.ROOT/'redesign_full_asm.step'
    model = Compound(children=list(assembly.values()))
    if not export_step(model, target):
        raise OSError(target)
    loaded = import_step(target)
    solids = len(loaded.solids())
    if (not loaded.is_valid or len(loaded.children) != len(assembly)
            or {child.label for child in loaded.children} != assembly.keys()
            or solids != len(model.solids())
            or not np.allclose(tuple(loaded.bounding_box().size), tuple(model.bounding_box().size), atol=1e-5)
            or not isclose(loaded.volume, model.volume, rel_tol=1e-6)):
        raise ValueError(f'{target}: STEP round-trip mismatch')
    print(f'Wrote {target}: {len(printed)} printed + {len(stock)} COTS, '
          f'{len(loaded.children)} components, {solids} solids, valid, '
          f'box={loaded.bounding_box().size}, volume={loaded.volume:.3f} mm³')


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--assembly-only', action='store_true')
    if parser.parse_args().assembly_only:
        export_assembly({})
        return
    p.PARTS.mkdir(exist_ok=True)
    p.PRINT_PARTS.mkdir(exist_ok=True)
    parts = designs()
    for name, solid in parts.items():
        solid.label = name
        export_part(name,solid)
    export_assembly(parts)


if __name__ == '__main__':
    main()
