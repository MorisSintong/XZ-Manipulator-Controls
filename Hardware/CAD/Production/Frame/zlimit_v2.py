"""Open-truss LJ12A3 lower limit. Run with python -m Hardware.CAD.Production.Frame.zlimit_v2."""

from __future__ import annotations

import json
import subprocess
from itertools import combinations
from math import isclose
from pathlib import Path
from shutil import which
from tempfile import TemporaryDirectory
from typing import TypedDict

import numpy as np
import trimesh
from bd_warehouse.fastener import PlainWasher, SocketHeadCapScrew
from build123d import (
    Axis,
    Color,
    Compound,
    Plane,
    Pos,
    RegularPolygon,
    Solid,
    export_step,
    export_stl,
    import_step,
)
from build123d.topology.shape_core import Shape

from Hardware.CAD.Archive.Redesign_Legacy.build_redesign import (
    bed_down,
    box,
    checked_step,
    finish,
    place_stock,
    xz,
)
from Hardware.CAD.Production.Frame import assembly_params as p

# FullAsm coordinates, mm. The index is an installation reference, not a trip setting.
AXIS_X, AXIS_Z = 33.5, -35.0
SLOT_RANGE = (-62.0, 119.0)
LAND_Y, GAP, GAP_RANGE = 16.59, 2.0, (1.5, 2.5)
POST_Y, GRIP = p.POST_R, 23.4
FACE = POST_Y + GRIP
PITCH, BOLT_D, LENGTH, WASHER = 32.0, 5.6, 35, 1.0
NUT_SEAT, NUT_DEPTH, SLOT_FLOOR = 14.4, 5.0, 7.5
FOOT_R, SPINE_R = 8.5, 6.8
KEY_WIDTH, KEY_DEPTH, KEY_LEAD = 7.6, 3.0, 0.6
RELIEF_R, RELIEF_DEPTH, KEY_SETBACK = 5.2, 1.0, 5.5
BED_BREAK, INDEX_DEPTH = 0.5, 1.4
EYE_R, BORE, EYE_T = 13.5, 12.6, 7.0
SEAT = FACE - EYE_T
ROOT_X, ROOT_IN, ROOT_OUT = 2.0, 5.0, 7.5
TIP_IN, TIP_OUT = 4.5, 13.3
JAM_AF, JAM_T, RING_R = 19.0, 4.0, 10.5
INNER_NUT = SEAT - WASHER - JAM_T
SENSOR_R, BARREL, LEAD = 6.0, 60.0, 32.0
CAP_LEN, BOOT_LEN = 8.0, 6.0


def _round(x: float, y: float, z: float, radius: float, depth: float) -> Solid:
    return Solid.make_cylinder(radius, depth, Plane(origin=(x, y, z), z_dir=(0, 1, 0)))


def z_limit() -> Solid:
    """Build about the index at local Z=0, then place the finished part in FullAsm."""
    half = PITCH / 2
    end = half - KEY_SETBACK
    key = box(-KEY_WIDTH / 2, KEY_WIDTH / 2, POST_Y - KEY_DEPTH, POST_Y, -end, end)
    key, = key.chamfer(KEY_LEAD, None, key.faces().sort_by(Axis.Y)[0].edges()).solids()
    spine = box(-SPINE_R, SPINE_R, POST_Y, FACE, -half, half)
    stock = [key, _round(AXIS_X, SEAT, 0, EYE_R, EYE_T)]
    # A 90-degree side notch transfers the sensor centreline to the post.
    apex, mouth = INDEX_DEPTH - SPINE_R, INDEX_DEPTH + 1
    cuts = [xz(POST_Y - 1, FACE + 1, (apex - mouth, -mouth), (apex, 0), (apex - mouth, mouth)),
            _round(AXIS_X, SEAT - 1, 0, BORE / 2, EYE_T + 2)]
    for sign in p.SIGNS:
        z = sign * half
        stock.append(_round(0, POST_Y, z, FOOT_R, GRIP))
        stock.append(xz(SEAT, FACE, (ROOT_X, z - sign * ROOT_IN), (ROOT_X, z + sign * ROOT_OUT),
                        (AXIS_X, sign * TIP_OUT), (AXIS_X, sign * TIP_IN)))
        cuts.append(_round(0, POST_Y - 1, z, BOLT_D / 2, GRIP + 2))
        cuts.append(_round(0, POST_Y - 1, z, RELIEF_R, RELIEF_DEPTH + 1))
    body = finish(spine, stock, cuts)
    bed = body.faces().sort_by(Axis.Y)[-1]
    part, = body.chamfer(BED_BREAK, None, bed.edges()).clean().solids()
    part = part.translate((0, 0, AXIS_Z))
    part.label, part.color = 'Z-Limit', Color('#008D89')
    return part


def _hardware() -> dict[str, Shape]:
    """Model the purchased stack; clip the ISO washer's max thickness to its measured 1 mm."""
    bolt = SocketHeadCapScrew('M5-0.8', LENGTH).rotate(Axis.X, -90)
    disc, = PlainWasher('M5', 'iso7089').intersect(box(-6, 6, -6, 6, 0, WASHER)).solids()
    disc = disc.rotate(Axis.X, -90)
    parts: dict[str, Shape] = {}
    for sign in p.SIGNS:
        z = AXIS_Z + sign * PITCH / 2
        nut = box(-6.5, 6.5, NUT_SEAT - NUT_DEPTH, NUT_SEAT, z - 7.5, z + 7.5)
        parts[f'T-nut {sign}'], = nut.cut(_round(0, NUT_SEAT - NUT_DEPTH - 1, z, 2.55, NUT_DEPTH + 2)).solids()
        parts[f'Washer {sign}'] = disc.moved(Pos(0, FACE, z))
        parts[f'M5 {sign}'] = bolt.moved(Pos(0, FACE + WASHER, z))

    # Thin AF19 sensor nuts and rings are non-ISO. Represent their clearance envelopes.
    core = _round(AXIS_X, INNER_NUT - 1, AXIS_Z, SENSOR_R + 0.15, EYE_T + 2 * (JAM_T + WASHER + 1))
    profile = RegularPolygon(JAM_AF / 2, 6, major_radius=False).face()
    jam = Solid.extrude(profile, (0, 0, JAM_T)).rotate(Axis.X, -90)
    for side, y, seat in [('inner', INNER_NUT, SEAT - WASHER), ('outer', FACE + WASHER, FACE)]:
        parts[f'{side} AF19'], = jam.translate((AXIS_X, y, AXIS_Z)).cut(core).solids()
        parts[f'{side} ring'], = _round(AXIS_X, seat, AXIS_Z, RING_R, WASHER).cut(core).solids()
    return parts


def _sensor() -> dict[str, Shape]:
    y = LAND_Y + GAP
    return {
        'Target face': _round(AXIS_X, y, AXIS_Z, SENSOR_R, CAP_LEN),
        'LJ12A3': _round(AXIS_X, y + CAP_LEN, AXIS_Z, SENSOR_R, BARREL - CAP_LEN - BOOT_LEN),
        'Boot': _round(AXIS_X, y + BARREL - BOOT_LEN, AXIS_Z, 5.5, BOOT_LEN),
        'Cable': _round(AXIS_X, y + BARREL, AXIS_Z, 2.5, LEAD),
    }


def _fixtures() -> dict[str, Shape]:
    class Occurrence(TypedDict):
        file: str
        matrix: list[list[float]]

    fixtures: dict[str, Shape] = {}
    rows: list[Occurrence] = json.loads(p.AUDIT.read_text(encoding='utf-8'))['parts']
    for row in rows:
        file = row['file']
        if not file.startswith(('4040 ', '6709K302_', '6709K12_')):
            continue
        shape = place_stock(import_step(p.source_step(file)), file, np.array(row['matrix']))
        if file.startswith('4040 '):
            end = max(shape.faces().filter_by(Axis.Z), key=lambda f: f.center().Z)
            shape = Solid.extrude(end, (0, 0, p.POST_BOTTOM - p.POST_TOP))
        fixtures[file.split('_')[0].split(' ')[0]] = shape
    for name in ('Z-StepperMount', 'ZaxisTopMount', 'ZGantry'):
        fixtures[name] = import_step(p.PARTS / f'{name}.step')
    return fixtures


def _clear(a: Shape, b: Shape, label: str) -> float:
    common = a.intersect(b)
    overlap = sum(s.volume for s in common.solids()) if common else 0.0
    if overlap > 1e-7:
        raise ValueError(f'{label}: overlap {overlap:.9f} mm³')
    return overlap


def _verify(parts: dict[str, Shape], sensor: dict[str, Shape], fixtures: dict[str, Shape]) -> None:
    tip = parts['M5 1'].bounding_box().min.Y
    assert isclose(NUT_SEAT - tip, NUT_DEPTH) and isclose(tip - SLOT_FLOOR, 1.9)
    wrench = _round(AXIS_X, INNER_NUT, AXIS_Z, 19, JAM_T)
    _ = _clear(parts['Z-Limit'], wrench, 'Ø38 inner wrench head')
    carriage = fixtures['6709K12'].translate((0, 0, p.Z_TRAVEL[0]))
    assert isclose(carriage.distance_to(sensor['Target face']), GAP, abs_tol=1e-4)
    print(f'M5 engagement={NUT_SEAT-tip:.2f}, floor clearance={tip-SLOT_FLOOR:.2f}, sensing gap={GAP:.2f} mm')

    # Enclose the whole sensor, including its straight cable, at every allowed gap.
    start = LAND_Y + min(GAP_RANGE)
    probe = _round(AXIS_X, start, AXIS_Z, SENSOR_R, BARREL + LEAD + max(GAP_RANGE) - min(GAP_RANGE))
    station = Compound(children=[*parts.values(), probe])
    for (a, left), (b, right) in combinations({**parts, 'sensor sweep': probe}.items(), 2):
        _ = _clear(left, right, f'{a} vs {b}')

    # The post is prismatic. Both moving bodies are enclosed over the full relative
    # translation dZ - (index - AXIS_Z); no step size or pose sampling is involved.
    low, high = SLOT_RANGE
    assert p.POST_BOTTOM < low - PITCH / 2 - FOOT_R < high + PITCH / 2 + FOOT_R < p.POST_TOP
    for name in ('4040', '6709K302', '6709K12', 'ZGantry'):
        obstacle = fixtures[name]
        if name != '4040':
            dz_min, dz_max = p.Z_TRAVEL if name != '6709K302' else (0, 0)
            bb = obstacle.bounding_box()
            obstacle = box(bb.min.X, bb.max.X, bb.min.Y, bb.max.Y,
                           bb.min.Z + dz_min - high + AXIS_Z, bb.max.Z + dz_max - low + AXIS_Z)
        print(f'{name} swept: {_clear(station, obstacle, name):.6f} mm³')

    # The top return rib descends beside the feet. Separate the station into
    # post-side, outboard, and probe zones for conservative full-stroke prisms.
    bb = station.bounding_box()
    below, above = bb.min.Z - AXIS_Z + low, bb.max.Z - AXIS_Z + high
    zones = Compound(children=[
        box(bb.min.X, FOOT_R, bb.min.Y, bb.max.Y, below, above),
        box(FOOT_R, bb.max.X, INNER_NUT, bb.max.Y, below, above),
        box(AXIS_X - SENSOR_R, AXIS_X + SENSOR_R, start, INNER_NUT, low - SENSOR_R, high + SENSOR_R),
    ])
    for name in ('Z-StepperMount', 'ZaxisTopMount'):
        print(f'{name} swept: {_clear(zones, fixtures[name], name):.6f} mm³')


def _export(part: Solid) -> None:
    bb = part.bounding_box()
    assert part.is_valid and len(part.solids()) == 1
    assert np.allclose(tuple(bb.min), (-FOOT_R, POST_Y - KEY_DEPTH, AXIS_Z - PITCH / 2 - FOOT_R))
    assert np.allclose(tuple(bb.max), (AXIS_X + EYE_R, FACE, AXIS_Z + PITCH / 2 + FOOT_R))
    assert isclose(part.volume * p.PLA_G_CM3 / 1000, 26.1, abs_tol=0.1)
    flat = bed_down(part, '+Y')
    checked_step(part, p.PARTS / 'Z-Limit.step')
    checked_step(flat, p.PRINT_PARTS / 'Z-Limit_print.step')
    path = p.PARTS / 'Z-Limit.stl'
    if not export_stl(flat, path, tolerance=0.05, angular_tolerance=0.1):
        raise OSError(path)
    mesh = trimesh.load_mesh(path)
    assert mesh.is_watertight and mesh.is_winding_consistent and mesh.is_volume
    assert isclose(mesh.volume, part.volume, rel_tol=0.002)
    assert np.allclose(mesh.bounds, [tuple(flat.bounding_box().min), tuple(flat.bounding_box().max)], atol=0.01)
    print(f'valid={part.is_valid}, solids={len(part.solids())}, {bb}, V={part.volume:.6f} mm³,',
          f'PLA+={part.volume * p.PLA_G_CM3 / 1000:.6f} g, STL={mesh.volume:.3f} mm³')


def _render(parts: dict[str, Shape], fixtures: dict[str, Shape]) -> None:
    colors = {'Z-Limit': '#008D89', '4040': '#B3BDCA', '6709K302': '#596B7B', '6709K12': '#788DA0',
              'Z-StepperMount': '#39546E', 'Target face': '#188CF6', 'LJ12A3': '#D2A85C',
              'Boot': '#283139', 'Cable': '#353D47'}
    # Only crop the long stock for the illustration, never for clearance checks.
    clip = box(-25, 90, -40, 90, -134, 18)
    for name in ('4040', '6709K302'):
        parts[name], = fixtures[name].intersect(clip).solids()
    parts['Z-StepperMount'] = fixtures['Z-StepperMount']
    parts['6709K12'] = fixtures['6709K12'].translate((0, 0, p.Z_TRAVEL[0]))
    for name, shape in parts.items():
        metal = '#354255' if name.startswith('M5') else '#BC965A' if 'AF19' in name else '#CDD3D9'
        shape.label, shape.color = name, Color(colors.get(name, metal))
    renderer = which('f3d')
    if renderer is None:
        raise FileNotFoundError('f3d is not on PATH')
    with TemporaryDirectory() as tmp:
        scene = Path(tmp) / 'station.step'
        if not export_step(Compound(children=list(parts.values())), scene):
            raise OSError(scene)
        for view, model, direction, focus, zoom in [
            ('iso', p.PARTS / 'Z-Limit.step', '-0.52,1,-0.36', f'19.25,30.2,{AXIS_Z + 3}', 0.98),
            ('mated', scene, '-1.15,-1,-0.14', '46,28,-53', 0.96),
        ]:
            output = p.ROOT / f'zlimit_v2_{view}.png'
            _ = subprocess.run([
                renderer, '--rendering-backend=osmesa', '--up=+Z', '--resolution=1280,960',
                '--grid=false', '--axis=false', '--filename=false', '--camera-orthographic',
                '--camera-view-up=0,0,1', f'--camera-direction={direction}',
                f'--camera-zoom-factor={zoom}', f'--camera-focal-point={focus}',
                '--anti-aliasing=fxaa', '--ambient-occlusion', '--light-intensity=1.35',
                '--background-color=#F3F6F9', f'--output={output.as_posix()}', model.as_posix(),
            ], check=True)


def main() -> None:
    part = z_limit()
    _export(part)
    parts = {'Z-Limit': part, **_hardware()}
    sensor, fixtures = _sensor(), _fixtures()
    _verify(parts, sensor, fixtures)
    _render({**parts, **sensor}, fixtures)


if __name__ == '__main__':
    main()
