"""Register the conveyor, manipulator and pneumatic sorters in FrameASm mm.

Run with the build123d interpreter; pass --render for the four f3d views.
FrameASm is the SolidWorks parent of both ConvAsm and CamAsm. Keep all of
Hardware/conv-step together. The empty Assem1^ConvAsm placeholder can trigger
an OCCT syntax diagnostic; the occurrence and solid counts below are mandatory.
Nominal SIL fit only, not a fabrication design or a machine calibration.
"""

from __future__ import annotations

import argparse
import math
import shutil
import subprocess
from collections.abc import Iterable
from pathlib import Path
from typing import TYPE_CHECKING

import numpy as np
import trimesh
from bd_warehouse.fastener import SocketHeadCapScrew
from build123d import (
    Axis,
    BoundBox,
    Color,
    Compound,
    Face,
    Plane,
    Pos,
    Rot,
    Solid,
    Wire,
    export_gltf,
    export_step,
    import_step,
)
from build123d.topology.shape_core import Shape
from trimesh.visual.material import MultiMaterial
from trimesh.visual.texture import TextureVisuals

if TYPE_CHECKING or __package__:
    from . import pneumatic_cylinders as pneumatics
    from . import sorting_bins
else:
    import pneumatic_cylinders as pneumatics
    import sorting_bins

OUT = Path(__file__).resolve().parent
FRAME = OUT.parents[1] / 'conv-step' / 'FrameASm.STEP'
ARM = OUT.parent / 'Wiring_Parts' / 'xz_manipulator_full_optimal.step'
STEP = OUT / 'full_hardware_assembly.step'
GLB = STEP.with_suffix('.glb')

# Review datums, not firmware defaults. FrameASm +Z up, feed toward -X.
# Pick one profile width downstream of the monitor post; seat the base on the rail.
# PLC sensor 2 is near the fixture; its exact station is not in the STEP.
PICK_FROM_FIXTURE = 40.0
# Chosen fit, not surveyed values: move just far enough outboard to pass the
# motor mount's 25.6 mm half-width under the pan edge at Y=20. The 40 mm
# post still bears on 34 mm of rail. Keep the upper bearing and cap fixed.
OUTBOARD = 6.0
DRIVE_DROP = 57.0
DRIVE_PREFIXES = ('Z-StepperMount', 'Encoder-Housing-z', '00-', '02-', '18-', '20-', '21-')
# Camera looks down -Z. Image down is belt flow (-X); therefore image
# right = down cross optical axis = (-X) cross (-Z) = -Y in FrameASm.
CAMERA_GRID_OFFSET = 8.02
CAMERA_OFFSET = -CAMERA_GRID_OFFSET
# Generic cast 4040 L bracket and slide-in slot-8 nut envelopes, not a print design.
LEG, WIDTH, WALL, RIB = 38.0, 35.0, 6.0, 3.5
BOLT_OFFSET, HOLE = 22.0, 9.0
NUT_LENGTH, NUT_WIDTH, NUT_DEPTH = 16.0, 13.0, 5.0
RAIL_LIP_DEPTH = 4.31833102  # measured bearing line of the 13 mm nut
POST_LIP_DEPTH = 5.6
X_MIN, X_MAX = 10.0, 213.5
SAFE, PLACE, PICK = 104.6, 138.6, 139.6
# Reference command registration for fit review only; actual zeros require RTT.
# Leave 1.07 mm of full block support beyond the proposed maximum command.
MAX_SADDLE_SHIFT = 149.5
X_REF = X_MAX - MAX_SADDLE_SHIFT
EPS = 1e-5


def occurrences(parent: Shape) -> tuple[Shape, ...]:
    return parent.children


def child(parent: Shape, prefix: str) -> Shape:
    (part,) = (s for s in occurrences(parent) if s.label.startswith(prefix))
    return part


def xyz(point: Iterable[float]) -> tuple[float, ...]:
    return tuple(round(x, 6) for x in point)


def describe(part: Shape) -> None:
    b = part.bounding_box()
    print(part.label, xyz(b.min), '..', xyz(b.max), 'size', xyz(b.size),
          'solids', len(part.solids()))


def validate(part: Compound | Solid, count: int) -> float:
    describe(part)
    volume = part.volume
    if len(part.solids()) != count or not part.is_valid or volume <= 0:
        raise ValueError(f'Invalid or incomplete {part.label}, expected {count} solids')
    print(f'  valid, volume {volume:.6f} mm^3')
    return volume


def load_conveyor() -> tuple[Compound, Shape, Shape]:
    frame = import_step(FRAME)
    conveyor = child(frame, 'ConvAsm')
    camera = child(frame, 'CamAsm')
    # Retain the native nested placements, including both rollers and bearings.
    parts = tuple(c for c in occurrences(conveyor) if c.label != 'Assem1^ConvAsm')
    conveyor.children = parts
    if (len(occurrences(frame)), len(parts), len(occurrences(camera))) != (27, 10, 3):
        raise ValueError('Missing SolidWorks references')
    local = Compound(parts, label='ConvAsm (local)')
    _ = validate(local, 58)
    print('ConvAsm to FrameASm:', conveyor.location)
    describe(conveyor)
    (belt_part,) = (c for c in parts if c.label == 'ConvBelt')
    belt = belt_part.moved(conveyor.location)
    before = child(camera, 'camera').moved(camera.location).bounding_box().center()
    belt_y = belt.bounding_box().center().Y
    dy = belt_y + CAMERA_OFFSET - before.Y
    shifted = camera.moved(Pos(0, dy, 0))
    frame.children = tuple(shifted if s is camera else s for s in occurrences(frame))
    camera = child(frame, 'CamAsm')
    describe(camera)
    print(f'Camera Y shift {dy:.9f} mm')
    obstacles = [s for s in occurrences(frame) if s is not camera]
    for member in camera.solids():
        for obstacle in obstacles:
            check_pair(member, obstacle)
    lens = child(camera, 'LMC-').moved(camera.location)
    body = child(camera, 'camera').moved(camera.location)
    describe(belt)
    describe(lens)
    surface = max(belt.faces().filter_by(Axis.Z), key=lambda face: face.center().Z)
    top = surface.bounding_box()
    if not math.isclose(surface.area, top.size.X * top.size.Y, abs_tol=EPS):
        raise ValueError('Expected rectangular upper belt run')
    print('Flat run', xyz(top.min), '..', xyz(top.max), 'feed -X')
    axis = body.bounding_box().center()
    if not math.isclose(axis.Y - belt_y, CAMERA_OFFSET, abs_tol=EPS) or abs(axis.Z - before.Z) > EPS:
        raise ValueError('Camera registration changed')
    print(f'Camera offset {axis.Y - belt_y:+.6f} mm; no new frame interference')
    rim = lens.bounding_box().min.Z
    print('Lens axis/rim', xyz((axis.X, axis.Y, rim)), 'looks down, height',
          round(rim - top.max.Z, 6), 'mm above belt')
    return frame, belt, surface


def motion(label: str) -> tuple[bool, bool]:
    """Moving groups in build_full_manipulator_optimal.py (X saddle, Z boom)."""
    saddle = label.startswith('Optimal ')
    boom = saddle or label.startswith((
        'ZGantry', 'X-', 'Encoder-Housing-x', 'Idler ', 'GT2 ',
        '03-', '08-', '11-', '14-', '15-', '16-', '17-', '19-', '23-',
    ))
    return saddle, boom


def check_pair(left: Shape, right: Shape, bounds: BoundBox | None = None) -> None:
    a, b = bounds if bounds is not None else left.bounding_box(), right.bounding_box()
    if any(x >= w - EPS or z >= y - EPS for x, y, z, w in zip(a.min, a.max, b.min, b.max)):
        return
    common = left.intersect(right)
    volume = sum(s.volume for s in common.solids()) if common else 0.0
    if volume > 1e-3:
        raise ValueError(f'{left.label} vs {right.label}: {volume:.6f} mm^3')


def mounting_angle(rail: Shape, post: Shape) -> Compound:
    """Generic 4040 gusset, local +X along rail, +Z along post, origin at seat."""
    half = WIDTH / 2
    profile = [(0, 0), (LEG, 0), (LEG, WALL), (WALL, WALL), (WALL, LEG), (0, LEG)]
    section = Face(Wire.make_polygon([(x, -half, z) for x, z in profile]))
    angle = Solid.extrude(section, (0, WIDTH, 0))
    ribs = []
    for y in (-half, half - RIB):
        gusset = Face(Wire.make_polygon([(WALL, y, WALL), (LEG, y, WALL), (WALL, y, LEG)]))
        ribs.append(Solid.extrude(gusset, (0, RIB, 0)))
    (casting,) = angle.fuse(*ribs).solids()
    root = [e for e in casting.edges().filter_by(Axis.Y)
            if abs(e.center().X - WALL) < EPS and abs(e.center().Z - WALL) < EPS]
    casting = casting.fillet(2.0, root)
    # Split the mismatch between rail and post centre slots equally. Local Y
    # points outboard after the 180 degree rotation; both screws stay centred.
    offset = OUTBOARD / 2
    base = Pos(BOLT_OFFSET, -offset, 0)
    upright = Pos(0, offset, BOLT_OFFSET) * Rot(Y=90)
    bore = Solid.make_cylinder(HOLE / 2, WALL + 2, Plane(origin=(0, 0, -1)))
    (bracket,) = casting.cut(bore.moved(base), bore.moved(upright)).solids()
    bracket.label = '4040 ribbed aluminium corner'
    bracket.color = Color('#91a1ac')
    blank = Solid.make_box(NUT_LENGTH, NUT_WIDTH, NUT_DEPTH,
                           Plane(origin=(-NUT_LENGTH / 2, -NUT_WIDTH / 2, -NUT_DEPTH)))
    # Nominal major diameter represents the threaded engagement without teeth.
    (nut,) = blank.cut(Solid.make_cylinder(4, NUT_DEPTH + 2,
                                           Plane(origin=(0, 0, -NUT_DEPTH - 1)))).solids()
    bolt = SocketHeadCapScrew('M8-1.25', 16)
    pieces: list[Shape] = [bracket]
    for seat, depth, name in ((base, RAIL_LIP_DEPTH, 'rail'), (upright, POST_LIP_DEPTH, 'post')):
        insert = nut.moved(seat * Pos(0, 0, -depth))
        screw = bolt.moved(seat * Pos(0, 0, WALL))
        insert.label = f'{name} M8 slide nut'
        screw.label = f'{name} ISO 4762 M8x16'
        insert.color = screw.color = Color('#546671')
        if screw.distance_to(bracket) > EPS:
            raise ValueError('Unseated cap screw')
        pieces.extend((insert, screw))
    for i, part in enumerate(pieces):
        for other in pieces[:i]:
            check_pair(part, other)
    local = Compound(children=pieces, label='4040 top rail mount')
    rb, pb = rail.bounding_box(), post.bounding_box()
    corner = Pos(pb.min.X, rb.center().Y - offset, rb.max.Z) * Rot(Z=180)
    print('Corner placement', corner)
    for part, support in ((bracket, post), (bracket, rail), (child(local, 'rail M8'), rail),
                          (child(local, 'post M8'), post)):
        if part.moved(corner).distance_to(support) > EPS:
            raise ValueError(f'Unseated {part.label} on {support.label}')
    return local.moved(corner)


def lower_drive(arm: Compound) -> None:
    """Move the shaft, coupling and screw as one group; never the upper support."""
    components = occurrences(arm)
    moved = [i for i, part in enumerate(components, 1) if part.label.startswith(DRIVE_PREFIXES)]
    if len(moved) != 53:
        raise ValueError(f'Unexpected Z drive inventory: {moved}')
    print('Lower Z drive occurrences (one based):', moved)
    delta = Pos(0, 0, -DRIVE_DROP)
    # The imported KFL bore centre is X60.95; screw axis X61.00. Centre the
    # bearing on its shaft without moving the cap or changing bearing height.
    shaft_x = child(arm, '21-').bounding_box().center().X
    housing = child(arm, '24-')
    align = Pos(shaft_x - housing.bounding_box().center().X, 0, 0)
    arm.children = tuple(c.moved(delta) if c.label.startswith(DRIVE_PREFIXES)
                         else c.moved(align) if c is housing else c for c in components)
    screw = child(arm, '21-')
    bearing = child(arm, '24-')
    check_pair(screw, bearing)
    check_pair(bearing, child(arm, 'ZaxisTopMount'))
    engagement = screw.bounding_box().max.Z - bearing.bounding_box().max.Z
    if engagement < 0:
        raise ValueError('Screw no longer spans the top bearing')
    print(f'Drive drop {DRIVE_DROP} mm; T8 beyond top bearing {engagement:.6f} mm')


def check_clearance(frame: Shape, arm: Shape, shift: Pos, belt: Shape, pick_dz: float) -> None:
    """Cull with swept solid boxes, then measure actual B-rep distances.

    Only the cup may touch the belt. A drive / pan clash invalidates the fit.
    """
    stock: list[tuple[str, Shape]] = []
    for item in occurrences(frame):
        if item.label == 'ConvAsm':
            for member in occurrences(item):
                kind = {'ConvBeltPlate': 'pan', 'ConvBelt': 'belt'}.get(member.label, 'rollers')
                stock.extend((kind, s) for s in member.moved(item.location).solids())
        else:
            kind = 'posts' if item.label.startswith(('86cm-', '89cm-')) else 'frame'
            stock.extend((kind, s) for s in item.solids())
    if len(stock) != 190:
        raise ValueError('Incomplete interference inventory')
    boxes = [(kind, s, s.bounding_box()) for kind, s in stock]
    pairs: dict[str, list[tuple[float, Shape, Shape]]] = {}
    moving_gap = math.inf
    interference = 0.0
    column = child(arm, '27-')
    for source in occurrences(arm):
        part = source.moved(shift)
        q = part.bounding_box()
        saddle, boom = motion(source.label)
        low = (q.min.X, q.min.Y + (X_MIN - X_REF if saddle else 0),
               q.min.Z + (pick_dz if boom else 0))
        high = (q.max.X, q.max.Y + (X_MAX - X_REF if saddle else 0), q.max.Z)
        for kind, solid, bounds in boxes:
            gap = math.sqrt(sum(max(0.0, a - d, c - e) ** 2
                                for a, e, c, d in zip(low, high, bounds.min, bounds.max)))
            pairs.setdefault(kind, []).append((gap, part, solid))
            if gap <= EPS and part.label != 'Optimal Bellows':
                if boom:
                    raise ValueError(f'{part.label}: unresolved moving envelope')
                common = part.intersect(solid)
                volume = sum(s.volume for s in common.solids()) if common else 0.0
                print(f'{part.label} vs {kind}: common volume {volume:.9f} mm^3')
                if volume > 1e-3:
                    if part.label == column.label:
                        raise ValueError('Column interference')
                    interference += volume
            if boom:
                if part.label != 'Optimal Bellows':
                    moving_gap = min(moving_gap, gap)

    def closest(pairs: Iterable[tuple[float, Shape, Shape]]) -> tuple[float, str]:
        best, label = math.inf, ''
        for lower, part, solid in sorted(pairs, key=lambda pair: pair[0]):
            if lower >= best:
                break
            distance = part.distance_to(solid)
            if distance < best:
                best, label = distance, part.label
        return best, label

    for kind, group in pairs.items():
        gap, name = closest(group)
        print(f'Reference to {kind}: {gap:.6f} mm at {name}')
    if interference > 1e-3:
        raise ValueError(f'Static cross-machine pair sum {interference:.6f} mm^3')
    print(f'Non-lip moving lower bound {moving_gap:.6f} mm')
    lip = child(arm, 'Optimal Bellows').moved(shift)
    z_ref = PICK + pick_dz
    for z in (z_ref, SAFE, PLACE, PICK):
        tool = lip.moved(Pos(0, 0, z_ref - z))
        gap = tool.distance_to(belt)
        if not math.isclose(gap, PICK - z, abs_tol=EPS):
            raise ValueError(f'Unexpected lip gap {gap} at Z={z}')
        print(f'Z={z:.3f}: lip to belt {gap:.6f} mm')
    top = belt.bounding_box()
    for y in (top.min.Y, top.center().Y, top.max.Y):
        tool = lip.moved(Pos(0, y - lip.bounding_box().center().Y, pick_dz))
        if tool.distance_to(belt) > EPS or sum(s.volume for s in tool.intersect(belt).solids()) > 1e-3:
            raise ValueError(f'Invalid contact at Y={y}')
    print('Cross-machine overlap 0 mm^3; lip touches at near, middle and far edge')


def check_stops(arm: Shape, contact_stroke: float, far_edge: float) -> None:
    """Distinguish hardware contact and rail engagement from proposed command zeros."""
    block = child(arm, 'Optimal MGN12H')
    rail = child(arm, '11-').bounding_box()
    carriage = block.bounding_box()
    low = rail.min.Y - carriage.min.Y
    high = rail.max.Y - carriage.max.Y
    idler = child(arm, 'X-Idler-Housing')
    rack = next(c for c in occurrences(arm) if c.label == 'Optimal Rack')
    spindle = child(arm, 'Optimal Bellows').bounding_box().center().Y
    print('Full MGN12H engagement, relative Y:', xyz((low, high)))
    for dy in (far_edge - spindle, high):
        offset = Pos(0, dy, 0)
        print(f'Y shift {dy:.6f}: block/idler {block.moved(offset).distance_to(idler):.6f} mm,',
              f'rack/idler {rack.moved(offset).distance_to(idler):.6f} mm')

    def stop(mover: Shape, fixed: Shape, travel: float, axis: tuple[int, int, int]) -> None:
        def at(t: float) -> Shape:
            return mover.moved(Pos(*(t * k for k in axis)))

        if at(travel).distance_to(fixed) > EPS:
            raise ValueError(f'Contact not found for {mover.label} at {travel}')
        overlap = sum(s.volume for s in at(travel + 0.01).intersect(fixed).solids())
        if overlap <= 1e-3:
            raise ValueError(f'No interference beyond {mover.label} contact')
        print(f'{mover.label} vs {fixed.label}: contact {travel:.6f} mm,',
              f'overlap 0.01 mm beyond contact {overlap:.6f} mm^3')
        if axis[2]:
            print(f'  remaining nozzle gap {contact_stroke - travel:.6f} mm')

    # The imported nut and coupling have small STEP bounding tolerances.
    # Refine their separation from the actual faces at the box limit.
    nut = child(arm, '19-')
    coupling = max((c for c in occurrences(arm) if c.label.startswith('18-')),
                   key=lambda c: c.bounding_box().max.Z)
    descent = nut.bounding_box().min.Z - coupling.bounding_box().max.Z
    descent += nut.moved(Pos(0, 0, -descent)).distance_to(coupling)
    stop(nut, coupling, descent, (0, 0, -1))
    gantry, motor = child(arm, 'ZGantry'), child(arm, 'Z-StepperMount')
    stop(gantry, motor, gantry.bounding_box().min.Z - motor.bounding_box().max.Z, (0, 0, -1))
    stop(block, idler, high + block.moved(Pos(0, high, 0)).distance_to(idler), (0, 1, 0))


def check_bins(bins: list[Solid], pan: Shape, obstacles: list[Solid]) -> float:
    """Require both pairs of tabs to bear on the folded +Y return."""
    volume = 0.0
    for i, (part, station) in enumerate(zip(bins, sorting_bins.STATIONS, strict=True)):
        volume += validate(part, 1)
        bounds = part.bounding_box()
        if abs(bounds.center().X - station[2]) > EPS:
            raise ValueError(f'{part.label} not aligned with cylinder')
        for z in (sorting_bins.FLANGE_TOP, sorting_bins.FLANGE_BOTTOM):
            seats = [f for f in part.faces().filter_by(Axis.Z) if abs(f.center().Z - z) < EPS]
            if len(seats) != 2 or any(f.distance_to(pan) > EPS for f in seats):
                raise ValueError(f'Unseated {part.label} tabs at Z={z}')
        for obstacle in obstacles:
            check_pair(part, obstacle, bounds)
        for other in bins[:i]:
            check_pair(part, other, bounds)
        print(f'{part.label}: four flange seats; frame, arm, mount and bin overlap 0 mm^3')
    return volume


def check_sorters(sorters: list[Compound], pan: Shape, belt: Shape,
                  obstacles: list[Solid]) -> float:
    """Check retracted hardware, both clamp seats and the entire moving envelope."""
    volume = 0.0
    for station, (letter, _, x, _) in zip(sorters, pneumatics.STATIONS, strict=True):
        volume += validate(station, 24)
        prefix = f'Cyl{letter} '
        parts = occurrences(station)
        for i, part in enumerate(parts):
            for other in parts[:i]:
                check_pair(part, other)
        for name in ('Bracket nose support', 'Bracket lower jaw'):
            if child(station, prefix + name).distance_to(pan) > EPS:
                raise ValueError(f'Unseated {prefix}{name}')
        paddle = child(station, prefix + 'Piston paddle').bounding_box()
        if paddle.max.Y >= belt.bounding_box().min.Y or paddle.min.Z <= belt.bounding_box().max.Z:
            raise ValueError(f'{prefix}paddle does not clear the belt')
        moving = Compound([p for p in parts if p.label.startswith(prefix + 'Piston ')])
        b = moving.bounding_box()
        sweep = Solid.make_box(b.size.X, b.size.Y + pneumatics.STROKE, b.size.Z, Plane(origin=b.min))
        bounds, swept_bounds = station.bounding_box(), sweep.bounding_box()
        for obstacle in obstacles:
            check_pair(station, obstacle, bounds)
            check_pair(sweep, obstacle, swept_bounds)
        # Forward-moving clevis and paddle are already clear of the bracket;
        # check the piston head's far stop inside the bore as well.
        fixed = [p for p in parts if not p.label.startswith(prefix + 'Piston ')]
        for part in moving.solids():
            extended = part.moved(Pos(0, pneumatics.STROKE, 0))
            for other in fixed:
                check_pair(extended, other)
        print(f'{prefix}X={x}: clamp seated; full sweep vs frame, arm, mount and bins 0 mm^3; '
              f'paddle clearance {paddle.min.Z - belt.bounding_box().max.Z:.3f} mm')
    return volume


def compact_preview() -> None:
    """Group OCCT face primitives into one draw per component without decimation."""
    scene = trimesh.load_scene(GLB, merge_primitives=True, process=False)
    for mesh in scene.geometry.values():
        if not isinstance(mesh, trimesh.Trimesh):
            continue
        visual = mesh.visual
        if isinstance(visual, TextureVisuals) and isinstance(visual.material, MultiMaterial):
            materials = visual.material.materials
            if len({mat.name for mat in materials}) != 1:
                raise ValueError('Cannot collapse a multi-finish component')
            visual.material = materials[0]
    _ = scene.export(GLB, include_normals=True)


def render() -> None:
    # GLB and f3d: (X, Z, -Y), Y-up. Front looks from +Y in CAD.
    views = {
        'iso': ('0.65,-0.48,1', '0,1,0', '1400,1300', 0.97),
        'front': ('0,0,1', '0,1,0', '1400,1300', 0.94),
        'side': ('1,0,0', '0,1,0', '700,1400', 0.94),
        'top': ('0,-1,0', '0,0,1', '1600,720', 2.05),
    }
    renderer = shutil.which('f3d')
    if not renderer:
        raise RuntimeError('f3d not found on PATH')
    folder = OUT / 'renders'
    folder.mkdir(exist_ok=True)
    for name, (direction, up, size, zoom) in views.items():
        _ = subprocess.run([
            renderer, '--no-config', '--rendering-backend=osmesa', '--camera-orthographic',
            '--light-intensity=2', '--metallic=0.05', '--roughness=0.6', '--ambient-occlusion',
            f'--camera-direction={direction}', f'--camera-view-up={up}',
            f'--resolution={size}', f'--camera-zoom-factor={zoom}',
            '--background-color=#e6ecf1', '--anti-aliasing=fxaa',
            f'--output={(folder / (name + ".png")).as_posix()}', GLB.as_posix(),
        ], check=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--render', action='store_true')
    args = parser.parse_args()
    frame, belt, surface = load_conveyor()
    frame_volume = validate(frame, 190)
    arm = import_step(ARM)
    lower_drive(arm)
    arm_volume = validate(arm, 206)
    for prefix in ('27-', '15-', '11-', 'Optimal Bellows'):
        describe(child(arm, prefix))
    lip = child(arm, 'Optimal Bellows').bounding_box()
    top = surface.bounding_box()
    fixture = child(frame, '86cm-').bounding_box()
    rail = min((s for s in occurrences(frame) if s.label.startswith('98cm-')),
               key=lambda s: s.bounding_box().min.Y)
    column = child(arm, '27-')
    tx = round(fixture.min.X - PICK_FROM_FIXTURE - lip.center().X, 6)
    ty = round(rail.bounding_box().center().Y - column.bounding_box().center().Y - OUTBOARD, 6)
    tz = round(rail.bounding_box().max.Z - column.bounding_box().min.Z, 6)
    shift = Pos(tx, ty, tz)
    x0, y0 = tx + lip.center().X, ty + lip.center().Y
    post = column.moved(shift)
    if post.distance_to(rail) > EPS:
        raise ValueError('Column not seated on rail')
    mount = mounting_angle(rail, post)
    mount_volume = validate(mount, 5)
    placed = arm.moved(shift)
    bounds = mount.bounding_box()
    for obstacle in (*frame.solids(), *placed.solids()):
        check_pair(mount, obstacle, bounds)
    print(f'Bracket overlap 0 mm^3; post-to-rail gap {post.distance_to(rail):.6f} mm')
    describe(rail)
    describe(post)
    conveyor = child(frame, 'ConvAsm')
    pan = child(conveyor, 'ConvBeltPlate').moved(conveyor.location)
    plate = pan.bounding_box()
    backing = min(x0 - max(top.min.X, plate.min.X), min(top.max.X, plate.max.X) - x0) - lip.size.X / 2
    if backing <= 0:
        raise ValueError('Lip outside the backed flat run')
    print(f'Backing beyond cup {backing:.6f} mm along feed')
    pick_dz = top.max.Z - (tz + lip.min.Z)
    print('NX to FrameASm: identity +', (tx, ty, tz), 'reference X/Z', X_REF, PICK + pick_dz)
    print('Lip datum', xyz((x0, y0, tz + lip.min.Z)))
    lo, hi = y0 + X_MIN - X_REF, y0 + X_MAX - X_REF
    if lo > top.min.Y or hi < top.max.Y:
        raise ValueError('Insufficient X stroke')
    print('Proposed X limits in world Y', xyz((lo, hi)), 'axis margins',
          xyz((top.min.Y - lo, hi - top.max.Y)), 'belt interval', xyz((0, top.size.Y)))
    check_clearance(frame, arm, shift, belt, pick_dz)
    check_stops(arm, -pick_dz, top.max.Y - ty)
    obstacles = [*frame.solids(), *placed.solids(), *mount.solids()]
    bins = sorting_bins.stations()
    bin_volume = check_bins(bins, pan, obstacles)
    obstacles.extend(bins)
    sorters = pneumatics.stations()
    sorter_volume = check_sorters(sorters, pan, belt, obstacles)
    sorting_count = len(bins) + sum(len(station.children) for station in sorters)
    system = Compound(children=[frame, placed, mount, *sorters, *bins], label=STEP.stem)
    if not export_step(system, STEP):
        raise RuntimeError('STEP write failed')
    loaded = import_step(STEP)
    volume = validate(loaded, 401 + sorting_count)
    expected_volume = frame_volume + arm_volume + mount_volume + sorter_volume + bin_volume
    if not math.isclose(volume, expected_volume, rel_tol=1e-7):
        raise ValueError('STEP volume changed')
    expected = system.bounding_box()
    actual = loaded.bounding_box()
    np.testing.assert_allclose([xyz(actual.min), xyz(actual.max)],
                               [xyz(expected.min), xyz(expected.max)], atol=EPS, rtol=0)
    if not export_gltf(system, GLB, binary=True, linear_deflection=0.08, angular_deflection=0.22):
        raise RuntimeError('GLB write failed')
    compact_preview()
    scene = trimesh.load_scene(GLB, process=False)
    mesh_count = sum(isinstance(mesh, trimesh.Trimesh) for mesh in scene.geometry.values())
    if mesh_count != 253 + sorting_count:
        raise ValueError('Incomplete GLB occurrence inventory')
    print('GLB mesh count', mesh_count, 'total geometries', len(scene.geometry), 'bounds (m)', scene.bounds)
    lo, hi = expected.min, expected.max
    np.testing.assert_allclose(scene.bounds * 1000, [[lo.X, lo.Z, -hi.Y], [hi.X, hi.Z, -lo.Y]],
                               atol=0.1, rtol=0)
    if args.render:
        render()


if __name__ == '__main__':
    main()
